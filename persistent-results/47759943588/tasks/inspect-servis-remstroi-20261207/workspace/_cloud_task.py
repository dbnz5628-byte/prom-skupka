from __future__ import annotations
import json, re, time
from collections import deque
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, urldefrag
import requests
from pathlib import Path
import os

BASE = "https://servis-remstroi.ru/"
HOST = urlparse(BASE).netloc.lower()
ARTIFACTS = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
ARTIFACTS.mkdir(parents=True, exist_ok=True)
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (compatible; PublicStructureResearch/1.0)"})

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = []
        self.in_title = False
        self.headings = []
        self.links = []
        self.metas = []
        self.current_heading = None
        self.in_nav = 0
        self.nav_links = []
        self.in_script = False
        self.script_type = ""
        self.jsonld = []
        self.meta_by_name = {}
        self.forms = []
        self.in_form = False
        self.form_attrs = {}
        self.inputs = []
        self.in_footer = 0
        self.footer_text = []
        self.in_header = 0
        self.header_links = []
        self.in_main = 0
        self.main_heading = []
        self.in_h = None
        self._text_target = None
        self._script_buf = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title": self.in_title = True
        if tag == "meta":
            key = (a.get("name") or a.get("property") or "").lower()
            if key: self.meta_by_name[key] = a.get("content", "")
        if tag in ("h1","h2","h3"):
            self.in_h = tag
            self._text_target = []
        if tag == "a" and a.get("href"):
            self.links.append({"href":a["href"],"text":""})
            if self.in_nav: self.nav_links.append({"href":a["href"],"text":""})
            if self.in_header: self.header_links.append({"href":a["href"],"text":""})
        if tag == "nav": self.in_nav += 1
        if tag == "header": self.in_header += 1
        if tag == "footer": self.in_footer += 1
        if tag == "main": self.in_main += 1
        if tag == "form":
            self.in_form = True
            self.form_attrs = {k:a.get(k) for k in ("id","class","action","method","name")}
            self.inputs = []
        if self.in_form and tag in ("input","textarea","select","button"):
            self.inputs.append({"tag":tag,"type":a.get("type"),"name":a.get("name"),"placeholder":a.get("placeholder"),"required":"required" in a})
        if tag == "script" and a.get("type") == "application/ld+json":
            self.in_script=True; self._script_buf=[]
        if tag == "script" and a.get("type") == "application/ld+json":
            self.script_type=a.get("type")

    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False
        if tag in ("h1","h2","h3") and self.in_h == tag:
            text=" ".join("".join(self._text_target or []).split())
            self.headings.append({"level":tag,"text":text})
            self.in_h=None; self._text_target=None
        if tag == "nav" and self.in_nav: self.in_nav -= 1
        if tag == "header" and self.in_header: self.in_header -= 1
        if tag == "footer" and self.in_footer: self.in_footer -= 1
        if tag == "main" and self.in_main: self.in_main -= 1
        if tag == "form" and self.in_form:
            self.forms.append({"attrs":self.form_attrs,"fields":self.inputs})
            self.in_form=False
        if tag == "script" and self.in_script:
            raw="".join(self._script_buf).strip()
            if raw:
                try: self.jsonld.append(json.loads(raw))
                except Exception: self.jsonld.append({"unparsed":raw[:500]})
            self.in_script=False; self._script_buf=[]

    def handle_data(self, data):
        if self.in_title: self.title.append(data)
        if self.in_h and self._text_target is not None: self._text_target.append(data)
        if self.in_script: self._script_buf.append(data)
        if self.links: self.links[-1]["text"] += data
        if self.nav_links: self.nav_links[-1]["text"] += data
        if self.header_links: self.header_links[-1]["text"] += data

def normalize(u):
    absolute=urljoin(BASE,u)
    absolute=urldefrag(absolute)[0]
    p=urlparse(absolute)
    if p.scheme not in ("http","https") or p.netloc.lower()!=HOST: return None
    if p.path.lower().endswith((".jpg",".jpeg",".png",".gif",".webp",".svg",".pdf",".zip",".mp4",".css",".js",".xml")): return None
    return absolute

def inspect(url):
    response=SESSION.get(url,timeout=18,allow_redirects=True)
    ct=response.headers.get("content-type","")
    item={"requested_url":url,"final_url":response.url,"status":response.status_code,"content_type":ct}
    if response.status_code!=200 or "html" not in ct.lower():
        return item, []
    parser=PageParser()
    parser.feed(response.text[:2_000_000])
    item.update({
        "title":" ".join(parser.title).strip(),
        "meta_description":parser.meta_by_name.get("description",""),
        "canonical":next((urljoin(response.url,l["href"]) for l in parser.links if l["href"].startswith("http")), ""),
        "headings":parser.headings[:60],
        "nav_links":parser.nav_links[:100],
        "header_links":parser.header_links[:80],
        "forms":parser.forms[:20],
        "jsonld_types":[x.get("@type") if isinstance(x,dict) else type(x).__name__ for x in parser.jsonld],
        "meta_generator":parser.meta_by_name.get("generator",""),
        "internal_links":[u for a in parser.links if (u:=normalize(a["href"]))],
    })
    return item,item["internal_links"]

report={"target":BASE,"robots":None,"sitemaps":[],"pages":[],"errors":[]}
for path in ("robots.txt","sitemap.xml","sitemap_index.xml","wp-sitemap.xml"):
    url=urljoin(BASE,path)
    try:
        r=SESSION.get(url,timeout=12)
        if path=="robots.txt":
            report["robots"]={"status":r.status_code,"text":r.text[:12000]}
            for line in r.text.splitlines():
                if line.strip().lower().startswith("sitemap:"):
                    sm=line.split(":",1)[1].strip()
                    if sm: report["sitemaps"].append(sm)
        elif r.status_code==200 and ("xml" in r.headers.get("content-type","").lower() or r.text.lstrip().startswith("<?xml") or "<urlset" in r.text[:2000] or "<sitemapindex" in r.text[:2000]):
            report["sitemaps"].append(url)
    except Exception as e:
        report["errors"].append({"url":url,"error":type(e).__name__})

for sm in dict.fromkeys(report["sitemaps"]):
    try:
        r=SESSION.get(sm,timeout=15)
        urls=re.findall(r"<loc>\s*(.*?)\s*</loc>",r.text,re.I|re.S)
        report.setdefault("sitemap_details",[]).append({"url":sm,"status":r.status_code,"content_type":r.headers.get("content-type"),"loc_count":len(urls),"sample":urls[:80]})
    except Exception as e:
        report["errors"].append({"url":sm,"error":type(e).__name__})

queue=deque([(BASE,0)])
seen=set()
while queue and len(seen)<45:
    url,depth=queue.popleft()
    if url in seen: continue
    seen.add(url)
    try:
        item,links=inspect(url)
        report["pages"].append(item)
        if depth<2 and item.get("status")==200:
            for link in links:
                if link not in seen and len(seen)+len(queue)<100:
                    queue.append((link,depth+1))
        time.sleep(0.15)
    except Exception as e:
        report["errors"].append({"url":url,"error":type(e).__name__})

report["pages_crawled"]=len(report["pages"])
report["status"]="success" if report["pages"] else "unavailable"
(ARTIFACTS/"reference-site-structure.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
summary=["# Public structure inspection: servis-remstroi.ru","",f"- Status: {report['status']}",f"- Pages checked: {report['pages_crawled']}",f"- Sitemaps found: {len(report.get('sitemap_details',[]))}",""]
for p in report["pages"]:
    summary.append(f"## {p.get('status')} {p.get('final_url')}")
    summary.append(f"**{p.get('title','')}**")
    for h in p.get("headings",[]):
        summary.append(f"- {h['level']}: {h['text']}")
    if p.get("nav_links"):
        summary.append("- Navigation: " + "; ".join((a.get("text","").strip() or a.get("href","")) for a in p["nav_links"][:25]))
    if p.get("forms"):
        summary.append(f"- Forms: {len(p['forms'])}")
summary.extend(["","Errors:",json.dumps(report["errors"],ensure_ascii=False,indent=2)])
(ARTIFACTS/"reference-site-structure.md").write_text("\\n".join(summary),encoding="utf-8")
print("REFERENCE_SITE_INSPECTION="+report["status"].upper())
print(json.dumps({"pages":report["pages_crawled"],"sitemaps":report.get("sitemap_details",[]),"errors":report["errors"]},ensure_ascii=False,indent=2))
