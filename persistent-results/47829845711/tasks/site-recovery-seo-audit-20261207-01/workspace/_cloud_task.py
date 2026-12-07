from __future__ import annotations
import concurrent.futures, json, os, re, urllib.request, urllib.error, xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlparse

BASE = "https://prom-skupka.ru"
UA = "PromSkupka-Recovery-Audit/1.0"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

opener = urllib.request.build_opener(NoRedirect)

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts=[]; self.h1=[]; self.current=None; self.meta={}
        self.canonicals=[]; self.jsonld=[]; self.json_buffer=None
        self.links=[]; self.favicons=[]; self.images_without_alt=0
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="title": self.current="title"
        elif tag=="h1": self.current="h1"; self.h1.append("")
        if tag=="meta":
            key=(a.get("name") or a.get("property") or "").lower()
            if key: self.meta[key]=a.get("content","")
        if tag=="link":
            rel=(a.get("rel") or "").lower().split()
            if "canonical" in rel: self.canonicals.append(a.get("href",""))
            if "icon" in rel: self.favicons.append(a.get("href",""))
        if tag=="script" and "ld+json" in (a.get("type") or "").lower():
            self.json_buffer=[]
        if tag=="a" and a.get("href"): self.links.append(a["href"])
        if tag=="img" and "alt" not in a: self.images_without_alt += 1
    def handle_endtag(self, tag):
        if tag=="title" and self.current=="title": self.current=None
        if tag=="h1" and self.current=="h1": self.current=None
        if tag=="script" and self.json_buffer is not None:
            self.jsonld.append("".join(self.json_buffer)); self.json_buffer=None
    def handle_data(self, data):
        if self.current=="title": self.title_parts.append(data)
        elif self.current=="h1" and self.h1: self.h1[-1]+=data
        if self.json_buffer is not None: self.json_buffer.append(data)

def fetch(url, timeout=30, cap=3_000_000):
    req=urllib.request.Request(url, headers={"User-Agent":UA})
    try:
        with opener.open(req, timeout=timeout) as r:
            return {"status":r.status,"final_url":r.geturl(),"location":r.headers.get("Location"),
                    "content_type":r.headers.get("Content-Type",""),"body":r.read(cap),
                    "server":r.headers.get("Server")}
    except urllib.error.HTTPError as e:
        return {"status":e.code,"final_url":e.geturl(),"location":e.headers.get("Location"),
                "content_type":e.headers.get("Content-Type",""),"body":e.read(100_000),
                "server":e.headers.get("Server")}
    except Exception as e:
        return {"error":type(e).__name__+": "+str(e)[:250],"body":b""}

def parse_html(raw):
    p=PageParser(); p.feed(raw.decode("utf-8-sig",errors="replace")); return p

# Check redirect behavior without following redirects, so self-redirects are visible.
variants=[
 "https://prom-skupka.ru/","http://prom-skupka.ru/","https://www.prom-skupka.ru/","http://www.prom-skupka.ru/",
 "https://prom-skupka.ru/index.html","https://prom-skupka.ru/index.php"
]
redirects={u:{k:v for k,v in fetch(u).items() if k!="body"} for u in variants}

robots=fetch(BASE+"/robots.txt")
xml_map=fetch(BASE+"/sitemap.xml")
html_map=fetch(BASE+"/sitemap.html")
xml_urls=[]
xml_error=None
if xml_map.get("status")==200:
    try:
        root=ET.fromstring(xml_map["body"])
        xml_urls=[n.text.strip() for n in root.iter() if n.tag.split("}")[-1]=="loc" and n.text]
    except Exception as e: xml_error=type(e).__name__+": "+str(e)[:250]

pages={}
if xml_urls:
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futures={ex.submit(fetch,u):u for u in xml_urls}
        for fut in concurrent.futures.as_completed(futures):
            url=futures[fut]; r=fut.result()
            item={"status":r.get("status"),"content_type":r.get("content_type"),"final_url":r.get("final_url")}
            if r.get("status")==200 and "html" in r.get("content_type","").lower():
                p=parse_html(r["body"])
                title=" ".join("".join(p.title_parts).split())
                h1=[" ".join(x.split()) for x in p.h1 if x.strip()]
                ld_types=[]; ld_errors=[]
                for raw in p.jsonld:
                    try:
                        obj=json.loads(raw)
                        for node in (obj if isinstance(obj,list) else [obj]):
                            if isinstance(node,dict):
                                typ=node.get("@type")
                                if isinstance(typ,list): ld_types += [str(x) for x in typ]
                                elif typ: ld_types.append(str(typ))
                    except Exception as e: ld_errors.append(type(e).__name__+": "+str(e)[:160])
                item.update({
                    "title":title,"description":p.meta.get("description",""),
                    "robots":p.meta.get("robots",""),"canonical":p.canonicals,
                    "og_title":p.meta.get("og:title",""),"og_image":p.meta.get("og:image",""),
                    "h1":h1,"jsonld_count":len(p.jsonld),"jsonld_types":sorted(set(ld_types)),
                    "jsonld_errors":ld_errors,"favicon_links":p.favicons,
                    "metrika_init_count":r["body"].count(b"ym(114928292, 'init'"),
                    "metrika_noscript_count":r["body"].count(b"https://mc.yandex.ru/watch/114928292"),
                    "sitemap_html_link":"/sitemap.html" in p.links,
                    "images_without_alt":p.images_without_alt
                })
            pages[url]=item

html_info={}
if html_map.get("status")==200:
    mp=parse_html(html_map["body"])
    matched=[x for x in mp.links if x in set(xml_urls)]
    json_errors=[]
    for raw in mp.jsonld:
        try: json.loads(raw)
        except Exception as e: json_errors.append(str(e)[:160])
    html_info={
      "status":html_map["status"],"content_type":html_map.get("content_type"),
      "title":" ".join("".join(mp.title_parts).split()),"h1":mp.h1,
      "canonical":mp.canonicals,"robots":mp.meta.get("robots",""),
      "linked_xml_url_count":len(matched),"unique_linked_xml_url_count":len(set(matched)),
      "missing_xml_urls":sorted(set(xml_urls)-set(matched)),
      "jsonld_errors":json_errors,
      "metrika_init_count":html_map["body"].count(b"ym(114928292, 'init'"),
      "metrika_noscript_count":html_map["body"].count(b"https://mc.yandex.ru/watch/114928292")
    }

asset_paths=["/favicon.ico","/assets/favicon.svg","/assets/apple-touch-icon-47707262061.png",
             "/assets/favicon-32-47707262061.png","/assets/equipment-gallery/equipment-01-full.jpg"]
assets={p:{k:v for k,v in fetch(BASE+p,cap=128).items() if k!="body"} for p in asset_paths}

def count_items(name, predicate):
    return sum(1 for v in pages.values() if predicate(v))
title_groups={}
for url,v in pages.items():
    if v.get("title"): title_groups.setdefault(v["title"],[]).append(url)
issues={
 "non_200_pages":[{"url":u,"status":v.get("status")} for u,v in pages.items() if v.get("status")!=200],
 "missing_titles":[u for u,v in pages.items() if not v.get("title")],
 "duplicate_title_groups":{k:v for k,v in title_groups.items() if len(v)>1},
 "missing_descriptions":[u for u,v in pages.items() if not v.get("description")],
 "missing_or_multiple_canonical":[{"url":u,"canonical":v.get("canonical")} for u,v in pages.items() if len(v.get("canonical",[]))!=1],
 "canonical_mismatches":[{"url":u,"canonical":v.get("canonical")} for u,v in pages.items() if len(v.get("canonical",[]))==1 and v["canonical"][0].rstrip("/")!=u.rstrip("/")],
 "missing_og":[u for u,v in pages.items() if not v.get("og_title") or not v.get("og_image")],
 "missing_jsonld":[u for u,v in pages.items() if v.get("jsonld_count",0)<1],
 "invalid_jsonld":[{"url":u,"errors":v.get("jsonld_errors")} for u,v in pages.items() if v.get("jsonld_errors")],
 "noindex_pages":[{"url":u,"robots":v.get("robots")} for u,v in pages.items() if "noindex" in v.get("robots","").lower()],
 "missing_h1":[u for u,v in pages.items() if not v.get("h1")],
 "multiple_h1":[{"url":u,"h1":v.get("h1")} for u,v in pages.items() if len(v.get("h1",[]))>1],
 "metrika_count_not_one":[{"url":u,"init":v.get("metrika_init_count"),"noscript":v.get("metrika_noscript_count")} for u,v in pages.items() if v.get("metrika_init_count")!=1 or v.get("metrika_noscript_count")!=1],
 "missing_favicon_links":[u for u,v in pages.items() if not v.get("favicon_links")],
 "missing_sitemap_html_link":[u for u,v in pages.items() if not v.get("sitemap_html_link")],
 "images_without_alt_total":sum(v.get("images_without_alt",0) for v in pages.values())
}
summary={
 "redirects_without_following":redirects,
 "robots":{"status":robots.get("status"),"content_type":robots.get("content_type"),
           "references_sitemap":b"https://prom-skupka.ru/sitemap.xml" in robots.get("body",b"")},
 "xml_sitemap":{"status":xml_map.get("status"),"content_type":xml_map.get("content_type"),
                "url_count":len(xml_urls),"unique_url_count":len(set(xml_urls)),"parse_error":xml_error},
 "html_sitemap":html_info,
 "pages_checked":len(pages),
 "issue_counts":{k:(len(v) if isinstance(v,(list,dict)) else v) for k,v in issues.items()},
 "assets":assets,
 "database_modified":False
}
report={"summary":summary,"issues":issues,"pages":pages}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"site-recovery-seo-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
(out/"site-recovery-seo-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
if xml_map.get("status")!=200 or html_map.get("status")!=200 or not pages:
    raise RuntimeError("Core sitemap or published page audit could not be completed; inspect summary artifact.")
