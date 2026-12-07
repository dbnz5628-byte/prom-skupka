from __future__ import annotations
import concurrent.futures, json, os, re, sys, urllib.request, urllib.error, xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

BASE="https://prom-skupka.ru"
UA="PromSkupka-SEO-Verification/1.0"
class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title=[]; self.h1=[]; self.current=None; self.meta={}; self.links=[]
        self.canonicals=[]; self.jsonld=[]; self.json_buffer=None; self.images_missing_alt=0
        self.favicons=[]; self.sitemaps=[]; self.scripts=[]; self.img_count=0
    def handle_starttag(self,tag,attrs):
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
            if "sitemap" in rel: self.sitemaps.append(a.get("href",""))
        if tag=="script":
            src=a.get("src")
            if src: self.scripts.append(src)
            if "ld+json" in (a.get("type") or "").lower(): self.json_buffer=[]
        if tag=="a" and a.get("href"): self.links.append(a["href"])
        if tag=="img":
            self.img_count+=1
            if "alt" not in a: self.images_missing_alt+=1
    def handle_endtag(self,tag):
        if tag=="title" and self.current=="title": self.current=None
        if tag=="h1" and self.current=="h1": self.current=None
        if tag=="script" and self.json_buffer is not None:
            self.jsonld.append("".join(self.json_buffer)); self.json_buffer=None
    def handle_data(self,data):
        if self.current=="title": self.title.append(data)
        elif self.current=="h1" and self.h1: self.h1[-1]+=data
        if self.json_buffer is not None: self.json_buffer.append(data)

def get(url,timeout=25,cap=2500000):
    req=urllib.request.Request(url,headers={"User-Agent":UA})
    try:
        with urllib.request.urlopen(req,timeout=timeout) as r:
            return {"status":r.status,"final_url":r.geturl(),"content_type":r.headers.get("Content-Type",""),
                    "body":r.read(cap),"cache_control":r.headers.get("Cache-Control")}
    except urllib.error.HTTPError as e:
        return {"status":e.code,"final_url":e.geturl(),"content_type":e.headers.get("Content-Type",""),"body":e.read(50000)}
    except Exception as e: return {"error":type(e).__name__+": "+str(e)[:250],"body":b""}

def parse_html(raw):
    p=Parser(); p.feed(raw.decode("utf-8-sig",errors="replace")); return p

robots=get(BASE+"/robots.txt")
sm=get(BASE+"/sitemap.xml")
xml_root=ET.fromstring(sm["body"])
urls=[n.text.strip() for n in xml_root.iter() if n.tag.split("}")[-1]=="loc" and n.text]
if len(urls)!=95 or len(urls)!=len(set(urls)): raise RuntimeError("The live XML sitemap URL inventory changed unexpectedly.")

page_results={}
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
    futures={ex.submit(get,u):u for u in urls}
    for future in concurrent.futures.as_completed(futures):
        u=futures[future]; r=future.result()
        if r.get("status")==200 and "html" in r.get("content_type","").lower():
            p=parse_html(r["body"])
            title=" ".join("".join(p.title).split())
            h1=[" ".join(x.split()) for x in p.h1 if x.strip()]
            ld_types=[]; ld_errors=[]
            for raw in p.jsonld:
                try:
                    obj=json.loads(raw)
                    for item in (obj if isinstance(obj,list) else [obj]):
                        if isinstance(item,dict):
                            typ=item.get("@type")
                            if isinstance(typ,list): ld_types += [str(t) for t in typ]
                            elif typ: ld_types.append(str(typ))
                except Exception as e: ld_errors.append(type(e).__name__+":"+str(e)[:120])
            page_results[u]={
              "status":r["status"],"final_url":r.get("final_url"),"content_type":r.get("content_type"),
              "title":title,"description":p.meta.get("description",""),
              "robots":p.meta.get("robots",""),"canonical":p.canonicals,
              "og_title":p.meta.get("og:title",""),"og_image":p.meta.get("og:image",""),
              "twitter_card":p.meta.get("twitter:card",""),"h1":h1,
              "jsonld_count":len(p.jsonld),"jsonld_types":sorted(set(ld_types)),"jsonld_errors":ld_errors,
              "favicon_links":p.favicons,"sitemap_links":p.sitemaps,
              "metrika_init_count":r["body"].count(b"ym(114928292, 'init'"),
              "metrika_noscript_count":r["body"].count(b"https://mc.yandex.ru/watch/114928292"),
              "footer_sitemap_link":"/sitemap.html" in p.links,
              "images_missing_alt":p.images_missing_alt
            }
        else:
            page_results[u]={"status":r.get("status"),"content_type":r.get("content_type"),"error":r.get("error")}

html_map=get(BASE+"/sitemap.html")
if html_map.get("status")==200:
    mp=parse_html(html_map["body"])
    map_page_urls=[href for href in mp.links if href in set(urls)]
    map_json_errors=[]
    for raw in mp.jsonld:
        try: json.loads(raw)
        except Exception as e: map_json_errors.append(str(e)[:200])
    map_info={
      "status":html_map["status"],"content_type":html_map.get("content_type"),
      "title":" ".join("".join(mp.title).split()),"h1":mp.h1,
      "canonical":mp.canonicals,"robots":mp.meta.get("robots",""),
      "page_link_count":len(map_page_urls),"unique_page_link_count":len(set(map_page_urls)),
      "missing_page_links":sorted(set(urls)-set(map_page_urls)),
      "extra_page_links":sorted(set(map_page_urls)-set(urls)),
      "xml_map_link":"/sitemap.xml" in mp.links,
      "metrika_init_count":html_map["body"].count(b"ym(114928292, 'init'"),
      "metrika_noscript_count":html_map["body"].count(b"https://mc.yandex.ru/watch/114928292"),
      "jsonld_errors":map_json_errors,
      "body_bytes":len(html_map["body"])
    }
else:
    map_info={"status":html_map.get("status"),"error":html_map.get("error")}

# Verify the social image and icon links resolve.
asset_paths=[
 "/assets/equipment-gallery/equipment-01-full.jpg",
 "/favicon.ico","/assets/favicon.svg","/assets/apple-touch-icon-47707262061.png",
 "/assets/favicon-32-47707262061.png"
]
assets={}
for path in asset_paths:
    r=get(BASE+path,cap=64)
    assets[path]={"status":r.get("status"),"content_type":r.get("content_type"),"error":r.get("error")}

# Live browser responsive checks; block Yandex network endpoints to avoid artificial page-view collection.
browser_checks={}
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    for path in ["/","/services/","/elektrostal/","/sitemap.html"]:
        page=browser.new_page(viewport={"width":390,"height":844})
        page.route("https://mc.yandex.ru/**",lambda route: route.abort())
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)[:200]))
        response=page.goto(BASE+path,wait_until="domcontentloaded",timeout=45000)
        page.wait_for_timeout(250)
        mobile=page.evaluate("({innerWidth:window.innerWidth,scrollWidth:document.documentElement.scrollWidth,bodyScrollWidth:document.body.scrollWidth})")
        page.set_viewport_size({"width":1440,"height":900})
        page.wait_for_timeout(100)
        desktop=page.evaluate("({innerWidth:window.innerWidth,scrollWidth:document.documentElement.scrollWidth,bodyScrollWidth:document.body.scrollWidth})")
        browser_checks[path]={
          "status":response.status if response else None,
          "mobile":mobile,"desktop":desktop,
          "mobile_no_overflow":mobile["scrollWidth"]<=mobile["innerWidth"] and mobile["bodyScrollWidth"]<=mobile["innerWidth"],
          "desktop_no_overflow":desktop["scrollWidth"]<=desktop["innerWidth"] and desktop["bodyScrollWidth"]<=desktop["innerWidth"],
          "page_errors":errors
        }
        page.close()
    browser.close()

issues={
 "non_200_pages":[{"url":u,"status":v.get("status"),"error":v.get("error")} for u,v in page_results.items() if v.get("status")!=200],
 "missing_titles":[u for u,v in page_results.items() if not v.get("title")],
 "missing_descriptions":[u for u,v in page_results.items() if not v.get("description")],
 "duplicate_titles":{},
 "missing_canonical":[u for u,v in page_results.items() if len(v.get("canonical",[]))!=1],
 "canonical_mismatch":[{"url":u,"canonical":v.get("canonical")} for u,v in page_results.items() if len(v.get("canonical",[]))==1 and v["canonical"][0].rstrip("/")!=u.rstrip("/")],
 "missing_og":[u for u,v in page_results.items() if not v.get("og_title") or not v.get("og_image")],
 "missing_jsonld":[u for u,v in page_results.items() if v.get("jsonld_count",0)<1],
 "jsonld_errors":[{"url":u,"errors":v.get("jsonld_errors")} for u,v in page_results.items() if v.get("jsonld_errors")],
 "noindex_pages":[{"url":u,"robots":v.get("robots")} for u,v in page_results.items() if "noindex" in v.get("robots","").lower()],
 "missing_h1":[u for u,v in page_results.items() if not v.get("h1")],
 "multiple_h1":[{"url":u,"h1":v.get("h1")} for u,v in page_results.items() if len(v.get("h1",[]))>1],
 "metrika_not_once":[{"url":u,"init":v.get("metrika_init_count"),"noscript":v.get("metrika_noscript_count")} for u,v in page_results.items() if v.get("metrika_init_count")!=1 or v.get("metrika_noscript_count")!=1],
 "missing_favicon_links":[u for u,v in page_results.items() if not v.get("favicon_links")],
 "missing_sitemap_footer_link":[u for u,v in page_results.items() if not v.get("footer_sitemap_link")],
 "images_missing_alt_total":sum(v.get("images_missing_alt",0) for v in page_results.values())
}
title_map={}
for u,v in page_results.items():
 t=v.get("title")
 if t: title_map.setdefault(t,[]).append(u)
issues["duplicate_titles"]={k:v for k,v in title_map.items() if len(v)>1}

summary={
 "robots":{"status":robots.get("status"),"content_type":robots.get("content_type"),
           "references_xml_sitemap":b"https://prom-skupka.ru/sitemap.xml" in robots.get("body",b"")},
 "xml_sitemap":{"status":sm.get("status"),"content_type":sm.get("content_type"),"url_count":len(urls),
                "unique_count":len(set(urls))},
 "html_sitemap":map_info,
 "pages_checked":len(page_results),
 "issue_counts":{k:len(v) if isinstance(v,(list,dict)) else v for k,v in issues.items()},
 "assets":assets,
 "browser_checks":browser_checks,
 "php_site_pages_footer_linked":sum(1 for v in page_results.values() if v.get("footer_sitemap_link")),
 "database_modified":False
}
report={"summary":summary,"issues":issues,"pages":page_results}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
(art/"seo-postdeployment-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
(art/"seo-postdeployment-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
