from __future__ import annotations
import hashlib,json,os,re,sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)

handler=api.handler_capabilities()
ping=api.ping()
caps=api.capabilities(refresh=True)
features=caps.get("features",{}) if isinstance(caps,dict) else {}
database={"configured":features.get("database") is True,"checked":False,"connected":None,"driver":None}
if database["configured"]:
 d=api.db_ping()
 database.update({"checked":True,"connected":d.get("connected") is True,"driver":d.get("driver")})

def listing(path):
 result=api.list_dir(path,limit=1000)
 return result.get("items",[])
def read(path):
 try:
  b=api.read_bytes(path)
  return {"path":path,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"text":b.decode("utf-8-sig","replace")}
 except Exception as e:
  return {"path":path,"error":type(e).__name__+": "+str(e)}
def file_items(path):
 return [{"name":str(x.get("name") or x.get("path") or ""),"type":x.get("type"),"size":x.get("size")} for x in listing(path) if isinstance(x,dict)]

root=file_items("")
dirs=[x["name"] for x in root if x.get("type") in ("dir","directory")]
root_summary=[{k:v for k,v in x.items() if k in ("name","type","size")} for x in root]
paths=[
 "index.php","index.html",".htaccess",
 "app/bootstrap.php","app/config/site.php","app/config/pages.php",
 "app/views/header.php","app/views/footer.php",
 "app/views/homepage-legacy-content.php","app/views/homepage-legacy-scripts.php",
 "app/views/service-area.php","app/views/city-page.php",
 "assets/css/site.css","assets/css/components.css","assets/css/responsive.css","assets/css/homepage-legacy.css",
 "assets/js/site.js",
 "services/index.php","about/index.php","equipment/index.php","prices/index.php",
 "gallery/index.php","geography/index.php","contacts/index.php"
]
sources={}
for path in paths:
 x=read(path)
 if "text" in x:
  text=x.pop("text")
  (out/(path.replace("/","__")+".txt")).write_text(text,encoding="utf-8")
  x["artifact"]=path.replace("/","__")+".txt"
  x["excerpt"]=text[:12000]
 sources[path]=x

# Inventory all first-level city/page directories with nested index.php candidates.
nested={}
for dirname in dirs:
 if dirname in ("assets","cloud-agent","config","php-site-preview","storage","vendor","node_modules"):
  continue
 nested[dirname]=file_items(dirname)

browser={}
routes=["/","/services/","/about/","/equipment/","/prices/","/gallery/","/geography/","/contacts/"]
with sync_playwright() as p:
 chrome=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
 if not chrome.is_file(): chrome=Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
 b=p.chromium.launch(executable_path=str(chrome),headless=True)
 for route in routes:
  page=b.new_page(viewport={"width":1440,"height":1000})
  bad=[]; errors=[]
  page.on("response",lambda r:bad.append({"status":r.status,"url":r.url}) if r.status>=400 else None)
  page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
  response=page.goto("https://prom-skupka.ru"+route,wait_until="networkidle",timeout=60000)
  if response is None:
   browser[route]={"http":None,"error":"no response"};page.close();continue
  state=page.evaluate("""() => {
   const clean=(x)=>String(x||"").replace(/\\s+/g," ").trim();
   const info=(el)=>{const cs=getComputedStyle(el);return {
    tag:el.tagName.toLowerCase(),id:el.id,classes:typeof el.className==="string"?el.className:"",
    text:clean(el.innerText).slice(0,500),
    width:Math.round(el.getBoundingClientRect().width),height:Math.round(el.getBoundingClientRect().height),
    backgroundImage:cs.backgroundImage,backgroundColor:cs.backgroundColor,backgroundPosition:cs.backgroundPosition,
    backgroundSize:cs.backgroundSize,backgroundRepeat:cs.backgroundRepeat,position:cs.position,
    before:clean(getComputedStyle(el,"::before").content),
    after:clean(getComputedStyle(el,"::after").content)
   }};
   return {
    title:document.title,h1:[...document.querySelectorAll("h1")].map(x=>clean(x.innerText)),
    h2:[...document.querySelectorAll("main h2")].map(x=>clean(x.innerText)).slice(0,40),
    pageHero:[...document.querySelectorAll(".page-hero")].map(info),
    hero:[...document.querySelectorAll("main .hero,main .hero-grid,main .hero-copy")].slice(0,5).map(info),
    serviceArea:[...document.querySelectorAll(".service-area")].map(info),
    geographyLinks:[...document.querySelectorAll(".service-area a,.area-city-link")].map(a=>({text:clean(a.innerText),href:a.getAttribute("href"),className:a.className})).slice(0,120),
    mainChildren:[...document.querySelectorAll("main > *")].slice(0,20).map(info),
    header:!!document.querySelector("header.site-header"),footer:!!document.querySelector("footer.site-footer"),
    stylesheetLinks:[...document.querySelectorAll('link[rel="stylesheet"]')].map(x=>x.href),
    bodyScrollWidth:document.documentElement.scrollWidth,viewportWidth:innerWidth
   };
  }""")
  browser[route]={"http":response.status,"state":state,"bad_responses":bad,"console_errors":errors[:20]}
  page.close()
 b.close()

# Get exact city list and current link destinations from homepage.
home_html=sources["app/views/homepage-legacy-content.php"].get("excerpt","")
city_names=re.findall(r'<a[^>]*class="[^"]*area-city-link[^"]*"[^>]*>(.*?)</a>',home_html,re.I|re.S)
city_hrefs=re.findall(r'<a[^>]*class="[^"]*area-city-link[^"]*"[^>]*href="([^"]*)"[^>]*>(.*?)</a>',home_html,re.I|re.S)
report={
 "status":"read_only_audit_complete",
 "handler_version":(handler.get("capabilities",{}).get("handler",{}) or {}).get("version"),
 "site_files_api_reachable":bool(ping),
 "available_features":sorted(k for k,v in (features or {}).items() if v is True),
 "database":database,
 "root_entries":root_summary,
 "root_directories":nested,
 "sources":sources,
 "browser":browser,
 "home_city_link_count_in_excerpt":len(city_hrefs),
 "home_city_link_samples":[{"href":h,"text":re.sub(r"<[^>]+>","",t).strip()} for h,t in city_hrefs[:20]],
 "credentials_emitted":False,"site_files_modified":False,"database_modified":False
}
(out/"city-pages-and-page-hero-readonly-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CITY_PAGE_PAGE_HERO_AUDIT=SUCCESS")
compact={k:v for k,v in report.items() if k not in ("sources","root_directories")}
compact["source_metadata"]=[{k:v for k,v in x.items() if k not in ("excerpt",)} for x in sources.values()]
compact["top_level_dirs"]=[x["name"] for x in root if x.get("type") in ("dir","directory")]
print(json.dumps(compact,ensure_ascii=False,indent=2))
