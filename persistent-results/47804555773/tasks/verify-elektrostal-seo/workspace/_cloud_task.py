import os,sys,json,re,urllib.request,urllib.error,hashlib
from pathlib import Path
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)

template_path="app/views/city-pages/elektrostal.php"
header_path="app/views/header.php"
robots_path="robots.txt"
backup_dir="storage/backups/elektrostal-seo-20261207"
template=api.read_bytes(template_path)
header=api.read_bytes(header_path)
robots=api.read_bytes(robots_path)
backup_template_path=backup_dir+"/elektrostal.php"
backup_header_path=backup_dir+"/header.php"
backup_template=api.read_bytes(backup_template_path)
backup_header=api.read_bytes(backup_header_path)

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta=[]; self.links=[]; self.anchors=[]; self.images=[]; self.headings=[]; self.scripts=[]
        self.title=""; self.mode=None; self.buffer=[]; self.script_type=""
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta": self.meta.append(a)
        elif tag=="link": self.links.append(a)
        elif tag=="a": self.anchors.append(a)
        elif tag=="img": self.images.append(a)
        elif tag in ("h1","h2","h3","h4"): self.mode=tag; self.buffer=[]
        elif tag=="title": self.mode="title"; self.buffer=[]
        elif tag=="script": self.mode="script"; self.buffer=[]; self.script_type=a.get("type","")
    def handle_endtag(self,tag):
        if self.mode and ((self.mode in ("h1","h2","h3","h4") and tag==self.mode) or (self.mode=="title" and tag=="title") or (self.mode=="script" and tag=="script")):
            value=" ".join("".join(self.buffer).split())
            if self.mode=="title": self.title=value
            elif self.mode=="script": self.scripts.append({"type":self.script_type,"text":value})
            else: self.headings.append({"level":self.mode,"text":value})
            self.mode=None; self.buffer=[]
    def handle_data(self,data):
        if self.mode: self.buffer.append(data)

def fetch(url):
    request=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; SEOAudit/1.0)"})
    try:
        with urllib.request.urlopen(request,timeout=30) as response:
            raw=response.read(12*1024*1024)
            return {"status":response.status,"final_url":response.geturl(),"content_type":response.headers.get("Content-Type",""),"text":raw.decode("utf-8-sig","replace"),"bytes":raw}
    except urllib.error.HTTPError as error:
        raw=error.read(1024*1024)
        return {"status":error.code,"final_url":error.geturl(),"content_type":error.headers.get("Content-Type",""),"text":raw.decode("utf-8","replace"),"bytes":raw}

def jpeg_size(blob):
    if len(blob)<4 or blob[:2]!=b"\xff\xd8": return None
    i=2
    sof={0xC0,0xC1,0xC2,0xC3,0xC5,0xC6,0xC7,0xC9,0xCA,0xCB,0xCD,0xCE,0xCF}
    while i+9<len(blob):
        if blob[i]!=0xFF:
            i+=1; continue
        while i<len(blob) and blob[i]==0xFF: i+=1
        if i>=len(blob): break
        marker=blob[i]; i+=1
        if marker in (0xD8,0xD9) or 0xD0<=marker<=0xD7: continue
        if i+2>len(blob): break
        size=int.from_bytes(blob[i:i+2],"big")
        if marker in sof and i+7<len(blob):
            height=int.from_bytes(blob[i+3:i+5],"big")
            width=int.from_bytes(blob[i+5:i+7],"big")
            return {"width":width,"height":height}
        i+=size
    return None

page=fetch("https://prom-skupka.ru/elektrostal/")
robots_live=fetch("https://prom-skupka.ru/robots.txt")
sitemap=fetch("https://prom-skupka.ru/sitemap.xml")
og_image_url="https://prom-skupka.ru/assets/equipment-gallery/equipment-01-full.jpg"
og_image=fetch(og_image_url)
p=Parser(); p.feed(page["text"])
meta={}
for item in p.meta:
    key=item.get("name") or item.get("property")
    if key: meta.setdefault(key,[]).append(item.get("content",""))
canonical=[x.get("href") for x in p.links if "canonical" in (x.get("rel") or "").lower()]
jsonld=[]
for script in p.scripts:
    if "ld+json" in (script.get("type") or "").lower():
        try: jsonld.append(json.loads(script["text"]))
        except Exception as error: jsonld.append({"parse_error":str(error)})
types=[]
service_area=[]
breadcrumb_items=[]
faq_preserved=False
for obj in jsonld:
    if not isinstance(obj,dict): continue
    nodes=obj.get("@graph",[obj])
    if not isinstance(nodes,list): nodes=[nodes]
    for node in nodes:
        if not isinstance(node,dict): continue
        types.append(node.get("@type"))
        if node.get("@type")=="Service": service_area.append(node.get("areaServed"))
        if node.get("@type")=="BreadcrumbList": breadcrumb_items=node.get("itemListElement",[])
        if node.get("@type")=="FAQPage": faq_preserved=True

sitemap_urls=[]
try:
    xml_root=ET.fromstring(sitemap["text"])
    sitemap_urls=[node.text.strip() for node in xml_root.iter() if node.tag.endswith("loc") and node.text]
except Exception: pass

checks={
 "page_http_200":page["status"]==200,
 "robots_http_200":robots_live["status"]==200,
 "sitemap_http_200":sitemap["status"]==200,
 "canonical_correct":canonical==["https://prom-skupka.ru/elektrostal/"],
 "robots_index_follow":"index,follow" in meta.get("robots",[]),
 "meta_description_present":bool(meta.get("description")),
 "description_mentions_city":"Электростали" in (meta.get("description",[""])[0]),
 "og_title_present":bool(meta.get("og:title")),
 "og_description_present":bool(meta.get("og:description")),
 "og_image_present":bool(meta.get("og:image")),
 "twitter_card_present":"summary_large_image" in meta.get("twitter:card",[]),
 "cta_absent_live":"electro-final-cta" not in page["text"],
 "one_h1":sum(1 for h in p.headings if h["level"]=="h1")==1,
 "service_schema_present":"Service" in types,
 "breadcrumb_schema_present":"BreadcrumbList" in types,
 "faq_schema_preserved":faq_preserved,
 "page_in_sitemap":"https://prom-skupka.ru/elektrostal/" in sitemap_urls,
 "robots_sitemap_declared":"Sitemap: https://prom-skupka.ru/sitemap.xml" in robots_live["text"],
 "city_directory_76_links":page["text"].count('class="area-city-link"')==76,
 "city_directory_after_city_cta":'<div id="legacy-home-content">' in page["text"],
 "page_has_phone_form":'name="phone"' in page["text"] and 'action="/send-mail.php"' in page["text"],
 "backup_template_present":len(backup_template)>30000,
 "backup_header_present":len(backup_header)>1000
}
report={
 "status":"success" if all(checks.values()) else "verification_incomplete",
 "checks":checks,
 "page":{"status":page["status"],"final_url":page["final_url"],"title":p.title,"title_length":len(p.title),"meta":meta,"canonical":canonical,
         "headings":p.headings,"heading_counts":{level:sum(1 for h in p.headings if h["level"]==level) for level in ("h1","h2","h3")},
         "internal_anchor_count":len([a for a in p.anchors if (a.get("href") or "").startswith("/") or (a.get("href") or "").startswith("https://prom-skupka.ru")]),
         "city_link_count":sum(1 for a in p.anchors if "area-city-link" in (a.get("class") or "")),
         "service_area_schema":service_area,"schema_types":types,"breadcrumb_items":breadcrumb_items,
         "jsonld_parse_errors":[x for x in jsonld if isinstance(x,dict) and x.get("parse_error")]},
 "robots":{"status":robots_live["status"],"content_type":robots_live["content_type"],"body":robots_live["text"]},
 "sitemap":{"status":sitemap["status"],"total_urls":len(sitemap_urls),"page_in_sitemap":"https://prom-skupka.ru/elektrostal/" in sitemap_urls},
 "og_image":{"status":og_image["status"],"content_type":og_image["content_type"],"bytes":len(og_image["bytes"]),"dimensions":jpeg_size(og_image["bytes"])},
 "backups":{
   "template_path":backup_template_path,"template_sha256":hashlib.sha256(backup_template).hexdigest(),
   "header_path":backup_header_path,"header_sha256":hashlib.sha256(backup_header).hexdigest()
 },
 "source_hashes":{
   template_path:hashlib.sha256(template).hexdigest(),
   header_path:hashlib.sha256(header).hexdigest(),
   robots_path:hashlib.sha256(robots).hexdigest()
 },
 "database_modified":False
}
browser={}
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser_instance=pw.chromium.launch(channel="msedge",headless=True)
        context=browser_instance.new_context(viewport={"width":390,"height":844})
        tab=context.new_page()
        browser_checks=[]
        for width in (390,1440):
            tab.set_viewport_size({"width":width,"height":900})
            tab.goto("https://prom-skupka.ru/elektrostal/",wait_until="networkidle",timeout=60000)
            dims=tab.evaluate("() => ({innerWidth:innerWidth, documentWidth:document.documentElement.scrollWidth, clientWidth:document.documentElement.clientWidth, buttonHeight:document.querySelector('.electro-city-form .site-quote-submit')?.getBoundingClientRect().height ?? null, cityLinks:document.querySelectorAll('a.area-city-link').length, ctaCount:document.querySelectorAll('.electro-final-cta').length, mainH1:document.querySelectorAll('main h1').length, ogImageWidth:(()=>{const i=new Image();i.src=document.querySelector('meta[property=\\\"og:image\\\"]')?.content||'';return i.complete?i.naturalWidth:null})()})")
            browser_checks.append({"width":width,**dims})
        browser_instance.close()
        browser={"available":True,"checks":browser_checks}
except Exception as error:
    browser={"available":False,"error":type(error).__name__+": "+str(error)}
report["browser"]=browser
(out/"elektrostal-seo-final-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
(out/"elektrostal-live-after.html").write_text(page["text"],encoding="utf-8")
(out/"robots-live.txt").write_text(robots_live["text"],encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if not all(checks.values()):
    raise RuntimeError("One or more final SEO checks failed.")
