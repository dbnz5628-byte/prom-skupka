from __future__ import annotations
import hashlib,json,os
from pathlib import Path
import sys
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright
api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
paths=[
 "assets/css/site.css","app/views/content-page.php","app/views/header.php",
 "app/views/homepage-legacy-content.php","app/views/homepage-legacy-scripts.php",
 "app/config/pages.php","app/config/site.php","index.php",".htaccess",
 "assets/event-6-hero-4k.png","cloud-agent/updater.php"
]
files={}
for p in paths:
 b=api.read_bytes(p)
 files[p]={"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b)}
 if p in ("assets/css/site.css","app/views/content-page.php","app/views/header.php","app/views/homepage-legacy-content.php","app/views/homepage-legacy-scripts.php"):
  name=p.replace("/","__")+".txt"
  (out/name).write_bytes(b)
  files[p]["artifact"]=name
root=api.list_dir("",limit=1000).get("items",[])
cities=[]
for item in root:
 if isinstance(item,dict) and item.get("type") in ("dir","directory"):
  name=str(item.get("name") or "")
  if name in {"balashiha","himki","podolsk","korolyov","lyubertsy","mytishchi","elektrostal","kolomna","odintsovo","zheleznodorozhny","serpukhov","krasnogorsk","orekhovo-zuevo","shchyolkovo","sergiev-posad","zhukovsky","pushkino","noginsk","domodedovo","ramenskoe","dolgoprudny","voskresensk","reutov","klin","lobnya","dubna","egoryevsk","stupino","pavlovsky-posad","naro-fominsk","dmitrov","chekhov","ivanteevka","vidnoe","klimovsk","fryazino","lytkarino","solnechnogorsk","dzerzhinsky","troitsk","kashira","protvino","krasnoznamensk","kotelniki","istra","shcherbinka","yubileyny","shatura","mozhaysk","likino-dulevo","lukhovitsy","dedovsk","krasnoarmeysk","ozyory","zaraysk","losino-petrovsky","volokolamsk","elektrogorsk","kubinka","staraya-kupavna","kurovskoe","khotkovo","bronnitsy","chernogolovka","roshal","pushchino","elektroугли","aprelevka","moskovsky","golitsyno","zvenigorod","peresvet","ruza","taldom","krasnozavodsk","yakhroma"}:
   cities.append(name)
browser={}
with sync_playwright() as p:
 chrome=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
 if not chrome.is_file(): chrome=Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
 b=p.chromium.launch(executable_path=str(chrome),headless=True)
 for route in ["/","/services/","/about/","/equipment/","/prices/","/gallery/","/geography/","/contacts/"]:
  page=b.new_page(viewport={"width":1440,"height":900})
  response=page.goto("https://prom-skupka.ru"+route,wait_until="networkidle",timeout=60000)
  browser[route]={"http":response.status if response else None,"title":page.title(),
   "pageHero":page.locator(".page-hero").first.evaluate("(e)=>({bg:getComputedStyle(e).backgroundImage,h:Math.round(e.getBoundingClientRect().height)})") if page.locator(".page-hero").count() else None,
   "homeHero":page.locator("#legacy-home-main .hero").first.evaluate("(e)=>getComputedStyle(e).backgroundImage") if page.locator("#legacy-home-main .hero").count() else None,
   "serviceArea":page.locator(".service-area").count()}
  page.close()
 b.close()
report={"status":"read_only_css_rebaseline","files":files,"root_matching_city_dirs":cities,"browser":browser,"site_files_modified":False,"database_modified":False,"credentials_emitted":False}
(out/"css-rebaseline-after-checksum-drift.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CSS_REBASELINE=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2))
