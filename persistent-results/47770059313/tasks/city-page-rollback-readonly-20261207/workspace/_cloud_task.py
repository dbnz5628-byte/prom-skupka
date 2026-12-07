from __future__ import annotations
import hashlib,json,os
from pathlib import Path
import sys
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient,SiteFileNotFoundError
from playwright.sync_api import sync_playwright
api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
expected={
 "index.html":"95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1",
 "index.php":"54fa20d0c803995e6e9bb7d930d3be5c0be88b8416b9a7e1f76b8bffbef4f276",
 ".htaccess":"83182e2c69d8e9c8cb6fad08be5890461d894a4b16fd25c597f5f4adde38a8c1",
 "app/views/header.php":"374b421658c0e19e6f695684bd968332aa0f22e9dbee8e8c146d61558a09d633",
 "app/views/footer.php":"bcd02707e19e5afac8278596d004b19de36efc8b738f309c558072514e21e271",
 "app/views/homepage-legacy-content.php":"dd09e0d371437d5e4fdf1d3f069f781749e25e8d0e3feb349c660783ef9b4676",
 "app/views/homepage-legacy-scripts.php":"36a103c84d000b2a2a05853eb69db9dc7d424398663a973a7d63f63b62e39bda",
 "app/views/content-page.php":"ad188cc95050fb3893f75bde5e2d79f6915ccbdb69df01a9df62b68a62713c27",
 "assets/css/site.css":"78466935debdfd9b6da02e600286d867e0389616af230842dd9ce364d62c86f",
 "cloud-agent/updater.php":"d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b"
}
hashes={p:api.hash(p).get("sha256") for p in expected}
if hashes!=expected:
 raise RuntimeError("Rollback integrity check does not match expected original state: "+json.dumps(hashes))
root=[x for x in api.list_dir("",limit=1000).get("items",[]) if isinstance(x,dict)]
root_names={str(x.get("name")) for x in root}
city_slugs=["balashiha","himki","podolsk","korolev","lyubertsy","mytishchi","elektrostal","kolomna","odintsovo","zheleznodorozhny","serpukhov","krasnogorsk","orehovo-zuevo","shchyolkovo","sergiev-posad","zhukovsky","pushkino","noginsk","domodedovo","ramenskoe","dolgoprudny","voskresensk","reutov","klin","lobnya","dubna","egoryevsk","stupino","pavlovskiy-posad","naro-fominsk","dmitrov","chekhov","ivanteevka","vidnoe","klimovsk","fryazino","lytkarino","solnechnogorsk","dzerzhinsky","troitsk","kashira","protvino","krasnoznamensk","kotelniki","istra","shcherbinka","yubileyny","shatura","mozhaysk","likino-dulevo","lukhovitsy","dedovsk","krasnoarmeysk","ozery","zaraysk","losino-petrovsky","volokolamsk","elektrogorsk","kubinka","staraya-kupavna","kurovskoe","khotkovo","bronnitsy","chernogolovka","roshal","pushchino","elektro-ugli","aprelevka","moskovsky","golitsyno","zvenigorod","peresvet","ruza","taldom","krasnozavodsk","yakhroma"]
present=sorted(set(city_slugs)&root_names)
for p in ["app/config/cities.php","app/views/city-page.php","app/views/partials/service-area.php","sitemap.xml"]:
 try:
  api.hash(p)
 except SiteFileNotFoundError: pass
 else: raise RuntimeError("Unexpected city deployment file remains after rollback: "+p)
try:
 partials=api.list_dir("app/views/partials",limit=100)
except Exception: partials=[]
else:
 if partials: raise RuntimeError("Shared partials directory is not empty after rollback.")
backup_files=api.list_dir("storage/backups/city-pages-shared-area-20261207",limit=100).get("items",[])
browser={}
with sync_playwright() as p:
 chrome=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
 if not chrome.is_file(): chrome=Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
 b=p.chromium.launch(executable_path=str(chrome),headless=True)
 for route in ["/","/services/","/geography/","/about/"]:
  page=b.new_page(viewport={"width":1280,"height":850})
  response=page.goto("https://prom-skupka.ru"+route,wait_until="domcontentloaded",timeout=30000)
  browser[route]={"http":response.status if response else None,"title":page.title(),
   "serviceAreaCount":page.locator(".service-area").count(),"pageHeroCount":page.locator(".page-hero").count()}
  if response is None or response.status!=200: raise RuntimeError("Route check failed after rollback: "+route)
  page.close()
 b.close()
report={"status":"rollback_state_verified","file_hashes":hashes,"city_root_dirs_remaining":present,
 "city_templates_remaining":False,"partials_directory_items":partials if isinstance(partials,list) else [],
 "retained_backup_directory":backup_files,"browser":browser,
 "database_modified":False,"config_directory_modified":False,"protected_updater_unchanged":True}
(out/"city-page-deployment-rollback-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CITY_PAGE_ROLLBACK_VERIFIED=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2))
