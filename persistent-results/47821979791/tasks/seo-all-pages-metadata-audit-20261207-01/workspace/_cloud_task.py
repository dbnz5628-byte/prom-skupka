from __future__ import annotations
import concurrent.futures, json, os, re, sys, urllib.request, urllib.error, urllib.parse, xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from collections import defaultdict

BASE="https://prom-skupka.ru"
UA="PromSkupka-SEO-Audit/1.0"
class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts=[]; self.h1_parts=[]; self.current=None
        self.meta={}; self.canonical=[]; self.jsonld=[]; self._json=None
        self.img_total=0; self.img_missing_alt=0; self.img_empty_alt=0
        self.links=[]; self.html_lang=None
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="html": self.html_lang=a.get("lang")
        if tag=="title": self.current="title"
        if tag=="h1": self.current="h1"; self.h1_parts.append("")
        if tag=="meta":
            key=(a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            if key: self.meta[key]=a.get("content","")
        if tag=="link" and "canonical" in (a.get("rel") or "").lower().split():
            self.canonical.append(a.get("href",""))
        if tag=="script" and "ld+json" in (a.get("type") or "").lower():
            self._json=[]
        if tag=="img":
            self.img_total+=1
            if "alt" not in a: self.img_missing_alt+=1
            elif a.get("alt","")== "": self.img_empty_alt+=1
        if tag=="a" and a.get("href"): self.links.append(a["href"])
    def handle_endtag(self, tag):
        if tag=="title" and self.current=="title": self.current=None
        if tag=="h1" and self.current=="h1": self.current=None
        if tag=="script" and self._json is not None:
            self.jsonld.append("".join(self._json)); self._json=None
    def handle_data(self, data):
        if self.current=="title": self.title_parts.append(data)
        elif self.current=="h1" and self.h1_parts: self.h1_parts[-1]+=data
        if self._json is not None: self._json.append(data)

def fetch(url,timeout=25,cap=2500000):
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"text/html,application/xml,*/*"})
    try:
        with urllib.request.urlopen(req,timeout=timeout) as r:
            b=r.read(cap)
            return {"status":r.status,"final_url":r.geturl(),"content_type":r.headers.get("Content-Type",""),"body":b}
    except urllib.error.HTTPError as e:
        return {"status":e.code,"final_url":e.geturl(),"content_type":e.headers.get("Content-Type",""),"body":e.read(100000)}
    except Exception as e:
        return {"error":type(e).__name__+": "+str(e)[:250],"body":b""}

sm=fetch(BASE+"/sitemap.xml")
xml_root=ET.fromstring(sm["body"])
urls=[n.text.strip() for n in xml_root.iter() if n.tag.split("}")[-1]=="loc" and n.text]
url_results={}
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    fut={ex.submit(fetch,u):u for u in urls}
    for f in concurrent.futures.as_completed(fut):
        u=fut[f]; r=f.result()
        if r.get("status")==200 and "html" in r.get("content_type","").lower():
            p=Parser()
            try: p.feed(r["body"].decode("utf-8-sig",errors="replace"))
            except Exception: pass
            title=" ".join("".join(p.title_parts).split())
            h1=[" ".join(x.split()) for x in p.h1_parts if x.strip()]
            ld_types=[]; ld_errors=[]
            for raw in p.jsonld:
                try:
                    obj=json.loads(raw)
                    stack=obj if isinstance(obj,list) else [obj]
                    for item in stack:
                        if isinstance(item,dict):
                            typ=item.get("@type")
                            if isinstance(typ,list): ld_types.extend(map(str,typ))
                            elif typ: ld_types.append(str(typ))
                except Exception as e: ld_errors.append(type(e).__name__)
            info={
             "status":r["status"],"final_url":r.get("final_url"),"content_type":r.get("content_type"),
             "title":title,"description":p.meta.get("description",""),
             "robots":p.meta.get("robots",""),"googlebot":p.meta.get("googlebot",""),
             "canonical":p.canonical,"lang":p.html_lang,"h1":h1,
             "og_title":p.meta.get("og:title",""),"og_description":p.meta.get("og:description",""),
             "og_image":p.meta.get("og:image",""),"twitter_card":p.meta.get("twitter:card",""),
             "jsonld_blocks":len(p.jsonld),"jsonld_types":sorted(set(ld_types)),"jsonld_parse_errors":ld_errors,
             "images":p.img_total,"images_missing_alt":p.img_missing_alt,"images_empty_alt":p.img_empty_alt,
             "links":p.links[:100]
            }
        else:
            info={"status":r.get("status"),"final_url":r.get("final_url"),"content_type":r.get("content_type"),"error":r.get("error")}
        url_results[u]=info

# Candidate routes that may reveal staging/duplicate pages or missing asset aliases.
special_paths=[
 "/index.html","/php-site-preview/","/php-site-preview/index.php",
 "/assets/favicon.svg","/favicon.ico","/favicon.svg","/site.webmanifest",
 "/sitemap.html","/sitemap/","/http://www.prom-skupka.ru/"
]
special={}
for path in special_paths:
    r=fetch(BASE+path)
    special[path]={k:v for k,v in r.items() if k!="body"}
    if path in ("/index.html","/php-site-preview/","/php-site-preview/index.php") and r.get("status")==200:
        try:
            p=Parser(); p.feed(r["body"].decode("utf-8-sig",errors="replace"))
            special[path]["title"]=" ".join("".join(p.title_parts).split())
            special[path]["canonical"]=p.canonical
            special[path]["robots"]=p.meta.get("robots","")
            special[path]["body_bytes"]=len(r["body"])
        except Exception as e: special[path]["parse_error"]=type(e).__name__

titles=defaultdict(list); descs=defaultdict(list); canonical_groups=defaultdict(list)
for u,v in url_results.items():
    if v.get("title"): titles[v["title"]].append(u)
    if v.get("description"): descs[v["description"]].append(u)
    for c in v.get("canonical",[]): canonical_groups[c].append(u)

def duplicates(d):
    return [{"value":k,"urls":v} for k,v in d.items() if len(v)>1]
issues={
 "non_200":[{"url":u,"status":v.get("status"),"error":v.get("error")} for u,v in url_results.items() if v.get("status")!=200],
 "missing_title":[u for u,v in url_results.items() if not v.get("title")],
 "duplicate_titles":duplicates(titles),
 "missing_description":[u for u,v in url_results.items() if not v.get("description")],
 "duplicate_descriptions":duplicates(descs),
 "missing_canonical":[u for u,v in url_results.items() if not v.get("canonical")],
 "multiple_canonical":[{"url":u,"canonical":v.get("canonical")} for u,v in url_results.items() if len(v.get("canonical",[]))!=1],
 "canonical_mismatch":[{"url":u,"canonical":v.get("canonical")} for u,v in url_results.items() if len(v.get("canonical",[]))==1 and v["canonical"][0].rstrip("/")!=u.rstrip("/")],
 "noindex":[{"url":u,"robots":v.get("robots"),"googlebot":v.get("googlebot")} for u,v in url_results.items() if "noindex" in (v.get("robots","")+v.get("googlebot","")).lower()],
 "missing_h1":[u for u,v in url_results.items() if not v.get("h1")],
 "multiple_h1":[{"url":u,"h1":v.get("h1")} for u,v in url_results.items() if len(v.get("h1",[]))>1],
 "jsonld_parse_errors":[{"url":u,"errors":v.get("jsonld_parse_errors")} for u,v in url_results.items() if v.get("jsonld_parse_errors")],
 "pages_without_jsonld":[u for u,v in url_results.items() if not v.get("jsonld_blocks")],
 "missing_og_image":[u for u,v in url_results.items() if not v.get("og_image")],
 "missing_og_title":[u for u,v in url_results.items() if not v.get("og_title")],
 "images_missing_alt_total":sum(v.get("images_missing_alt",0) for v in url_results.values()),
 "canonical_target_duplicates":duplicates(canonical_groups)
}
report={
 "sitemap_status":sm.get("status"),"sitemap_url_count":len(urls),
 "sitemap_duplicate_urls":len(urls)-len(set(urls)),
 "page_count_checked":len(url_results),"issues":issues,
 "special_paths":special,"pages":url_results,
 "note":"HTTP GET audit only; does not establish actual indexing state in Google or Yandex."
}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
(art/"seo-page-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
summary={
 "sitemap_status":report["sitemap_status"],"sitemap_url_count":len(urls),
 "page_count_checked":len(url_results),
 "non_200_count":len(issues["non_200"]),
 "missing_title_count":len(issues["missing_title"]),
 "duplicate_title_groups":len(issues["duplicate_titles"]),
 "missing_description_count":len(issues["missing_description"]),
 "duplicate_description_groups":len(issues["duplicate_descriptions"]),
 "missing_canonical_count":len(issues["missing_canonical"]),
 "canonical_mismatch_count":len(issues["canonical_mismatch"]),
 "noindex_count":len(issues["noindex"]),
 "missing_h1_count":len(issues["missing_h1"]),
 "multiple_h1_count":len(issues["multiple_h1"]),
 "jsonld_errors_count":len(issues["jsonld_parse_errors"]),
 "no_jsonld_pages":len(issues["pages_without_jsonld"]),
 "missing_og_image_count":len(issues["missing_og_image"]),
 "images_missing_alt_total":issues["images_missing_alt_total"],
 "special_paths":special
}
(art/"seo-page-audit-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
