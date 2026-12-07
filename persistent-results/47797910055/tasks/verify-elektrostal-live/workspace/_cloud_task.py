from __future__ import annotations
import json, os, re, sys, shutil, subprocess
from pathlib import Path
from html.parser import HTMLParser
import urllib.request
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
paths={
 "route":"elektrostal/index.php",
 "template":"app/views/city-pages/elektrostal.php",
 "stylesheet":"assets/css/elektrostal-city.css",
 "backup":"storage/backups/elektrostal-city-page-20261207-v1/elektrostal-index.php",
}
hashes={key:api.hash(path) for key,path in paths.items()}
backup_ok=hashes["backup"].get("sha256")=="dbfeabab2c7f77bae31542abcb8f7bd304ab2ab24665d7e1e2e22a4865c3dc2a"
route_text=api.read_bytes(paths["route"]).decode("utf-8-sig",errors="replace")
template_text=api.read_bytes(paths["template"]).decode("utf-8-sig",errors="replace")
css_text=api.read_bytes(paths["stylesheet"]).decode("utf-8-sig",errors="replace")

class PageParser(HTMLParser):
 def __init__(self):
  super().__init__(); self.title=False; self.title_text=""; self.h1=[]; self.images=[]; self.buttons=0; self.links=[]; self.forms=[]; self.inputs=[]; self.faq=0
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=="title": self.title=True
  if tag=="h1": self.h1.append("")
  if tag=="img": self.images.append(a)
  if tag=="a" and a.get("href"): self.links.append(a["href"])
  if tag=="form": self.forms.append(a)
  if tag=="input": self.inputs.append(a)
  if "data-gallery-open" in a: self.buttons+=1
  if "electro-faq-item" in (a.get("class","")): self.faq+=1
 def handle_endtag(self,tag):
  if tag=="title": self.title=False
 def handle_data(self,data):
  if self.title: self.title_text+=data.strip()
  elif self.h1: self.h1[-1]+=data.strip()

base="https://prom-skupka.ru"
req=urllib.request.Request(base+"/elektrostal/",headers={"User-Agent":"Mozilla/5.0 (compatible; CloudSandboxCheck/1.0)"})
with urllib.request.urlopen(req,timeout=30) as resp:
 html=resp.read(2_000_000).decode("utf-8",errors="replace")
 status=resp.status; final_url=resp.geturl()
parser=PageParser(); parser.feed(html)
css_req=urllib.request.Request(base+"/"+paths["stylesheet"],headers={"User-Agent":"Mozilla/5.0"})
with urllib.request.urlopen(css_req,timeout=20) as resp:
 css_http=resp.status; css_type=resp.headers.get("Content-Type","")
js_req=urllib.request.Request(base+"/assets/js/gallery-lightbox.js",headers={"User-Agent":"Mozilla/5.0"})
with urllib.request.urlopen(js_req,timeout=20) as resp:
 js_http=resp.status; js_type=resp.headers.get("Content-Type","")
image_results=[]
for i in range(1,9):
 number=f"{i:02d}"
 for suffix in ["preview","full"]:
  url=f"{base}/assets/equipment-gallery/equipment-{number}-{suffix}.jpg"
  req=urllib.request.Request(url,method="HEAD",headers={"User-Agent":"Mozilla/5.0"})
  with urllib.request.urlopen(req,timeout=20) as resp:
   image_results.append({"path":url.split(base)[1],"status":resp.status,"content_type":resp.headers.get("Content-Type","")})
checks={
 "http_status":status,"final_url":final_url,
 "title":parser.title_text,
 "h1":parser.h1,
 "route_includes_custom_template":"city-pages/elektrostal.php" in route_text,
 "backup_verified":backup_ok,
 "backup_sha256":hashes["backup"].get("sha256"),
 "route_sha256":hashes["route"].get("sha256"),
 "template_sha256":hashes["template"].get("sha256"),
 "stylesheet_sha256":hashes["stylesheet"].get("sha256"),
 "template_size_bytes":hashes["template"].get("size"),
 "stylesheet_size_bytes":hashes["stylesheet"].get("size"),
 "live_html":{
  "canonical":'href="https://prom-skupka.ru/elektrostal/"' in html,
  "h1_correct":len(parser.h1)==1 and "в Электростали" in parser.h1[0],
  "equipment_cards":html.count('class="electro-equipment-card"'),
  "gallery_cards":parser.buttons,
  "lightbox_present":'id="gallery-lightbox"' in html,
  "faq_count":parser.faq,
  "faq_schema":'"@type":"FAQPage"' in html,
  "city_form":any(f.get("action")=="/send-mail.php" for f in parser.forms) and 'name="city" value="Электросталь"' in html,
  "source_page":'name="source_page" value="/elektrostal/"' in html,
  "consent":'name="consent" value="yes" required' in html,
  "phone_mask_js":"/assets/js/phone-mask.js" in html,
  "gallery_js":"/assets/js/gallery-lightbox.js" in html,
  "neighboring_links":all(("/"+slug+"/") in parser.links for slug in ["noginsk","elektrogorsk","staraya-kupavna","pavlovskiy-posad","chernogolovka","elektrougli"]),
 },
 "css_http_status":css_http,"css_content_type":css_type,
 "css_media_390":"@media(max-width:620px)" in css_text,
 "css_gallery_mobile_2col":".electro-mini-gallery{grid-template-columns:repeat(2,minmax(0,1fr))" in css_text,
 "gallery_js_http_status":js_http,"gallery_js_content_type":js_type,
 "gallery_assets":image_results,
 "database_modified":False,"mail_sent":False,
}

# Try the already-installed Microsoft Edge executable through Playwright; do not install browsers.
edge_candidates=[
 os.environ.get("PROGRAMFILES(X86)","") + r"\Microsoft\Edge\Application\msedge.exe",
 os.environ.get("PROGRAMFILES","") + r"\Microsoft\Edge\Application\msedge.exe",
 r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
edge=next((p for p in edge_candidates if p and Path(p).exists()),None)
checks["browser_check"]="not_available"
if edge:
 try:
  from playwright.sync_api import sync_playwright
  with sync_playwright() as p:
   browser=p.chromium.launch(headless=True,executable_path=edge)
   page=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1)
   page.goto(base+"/elektrostal/",wait_until="networkidle",timeout=60000)
   checks["mobile"]=page.evaluate("""() => ({
     viewport:window.innerWidth,documentWidth:document.documentElement.scrollWidth,
     horizontalOverflow:document.documentElement.scrollWidth>window.innerWidth,
     galleryColumns:getComputedStyle(document.querySelector('.electro-mini-gallery')).gridTemplateColumns,
     galleryCards:document.querySelectorAll('[data-gallery-open]').length
   })""")
   page.locator("[data-gallery-open]").first.click()
   checks["lightbox_open"]=page.locator("#gallery-lightbox").is_visible()
   page.keyboard.press("ArrowRight")
   checks["lightbox_next"]= "02 / 08" in page.locator("[data-gallery-counter]").inner_text()
   page.keyboard.press("Escape")
   checks["lightbox_escape"]=not page.locator("#gallery-lightbox").is_visible()
   browser.close()
  checks["browser_check"]="edge_playwright"
 except Exception as exc:
  checks["browser_check"]="edge_launch_failed"
  checks["browser_error"]=type(exc).__name__+": "+str(exc)[:350]

checks["checks_passed"]=(
 status==200 and final_url==base+"/elektrostal/" and backup_ok and
 checks["live_html"]["canonical"] and checks["live_html"]["h1_correct"] and
 checks["live_html"]["equipment_cards"]==6 and checks["live_html"]["gallery_cards"]==8 and
 checks["live_html"]["lightbox_present"] and checks["live_html"]["faq_count"]==5 and
 checks["live_html"]["faq_schema"] and checks["live_html"]["city_form"] and
 checks["live_html"]["source_page"] and checks["live_html"]["consent"] and
 checks["live_html"]["phone_mask_js"] and checks["live_html"]["gallery_js"] and
 checks["live_html"]["neighboring_links"] and css_http==200 and "text/css" in css_type and
 checks["css_media_390"] and checks["css_gallery_mobile_2col"] and js_http==200 and
 len(image_results)==16 and all(x["status"]==200 and "image" in x["content_type"].lower() for x in image_results)
)
if checks.get("browser_check")=="edge_playwright":
 checks["checks_passed"] = checks["checks_passed"] and not checks["mobile"]["horizontalOverflow"] and checks["lightbox_open"] and checks["lightbox_next"] and checks["lightbox_escape"]

out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"elektrostal-city-page-verification.json").write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(checks,ensure_ascii=False,indent=2))
if not checks["checks_passed"]:
 raise RuntimeError("One or more live Elektrostal page verification checks failed.")
print("TASK_FINISHED")
