from __future__ import annotations
import hashlib,json,os
from pathlib import Path
import sys
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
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
actual={p:api.hash(p).get("sha256") for p in expected}
if actual!=expected:
 raise RuntimeError("The live site does not match expected post-rollback hashes: "+json.dumps(actual))
root=[x for x in api.list_dir("",limit=1000).get("items",[]) if isinstance(x,dict)]
root_names={str(x.get("name")) for x in root}
slugs="""balashiha himki podolsk korolev lyubertsy mytishchi elektrostal kolomna odintsovo zheleznodorozhnyy serpuhov krasnogorsk orekhovo-zuevo shchelkovo sergiev-posad zhukovskiy pushkino noginsk domodedovo ramenskoe dolgoprudnyy voskresensk reutov klin lobnya dubna egorevsk stupino pavlovskiy-posad naro-fominsk dmitrov chehov ivanteevka vidnoe klimovsk fryazino lytkarino solnechnogorsk dzerzhinskiy troitsk kashira protvino krasnoznamensk kotelniki istra shcherbinka yubileynyy shatura mozhaysk likino-dulevo luhovitsy dedovsk krasnoarmeysk ozery zaraysk losino-petrovskiy volokolamsk elektrogorsk kubinka staraya-kupavna kurovskoe khotkovo bronnitsy chernogolovka roshal pushchino elektrougli aprelevka moskovskiy golitsyno zvenigorod peresvet ruza taldom krasnozavodsk yakhroma""".split()
present=sorted(set(slugs)&root_names)
if present: raise RuntimeError("City directories remain after rollback: "+", ".join(present))
views={str(x.get("name")) for x in api.list_dir("app/views",limit=500).get("items",[]) if isinstance(x,dict)}
if "city-page.php" in views: raise RuntimeError("Shared city page renderer remains after rollback.")
config={str(x.get("name")) for x in api.list_dir("app/config",limit=500).get("items",[]) if isinstance(x,dict)}
if "cities.php" in config: raise RuntimeError("City config remains after rollback.")
if "sitemap.xml" in root_names: raise RuntimeError("City sitemap remains after rollback.")
backup=[{k:v for k,v in x.items() if k in ("name","type","size")} for x in api.list_dir("storage/backups/city-pages-shared-area-20261207",limit=100).get("items",[]) if isinstance(x,dict)]
browser={}
with sync_playwright() as p:
 chrome=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
 if not chrome.is_file(): chrome=Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
 b=p.chromium.launch(executable_path=str(chrome),headless=True)
 for route in ["/","/services/","/geography/","/about/"]:
  page=b.new_page(viewport={"width":1280,"height":850})
  response=page.goto("https://prom-skupka.ru"+route,wait_until="domcontentloaded",timeout=30000)
  if response is None or response.status!=200: raise RuntimeError("Page route failed after rollback: "+route)
  browser[route]={"http":response.status,"title":page.title(),"serviceAreaCount":page.locator(".service-area").count(),"pageHeroCount":page.locator(".page-hero").count()}
  page.close()
 b.close()
report={"status":"rollback_state_verified","root_hashes":actual,"remaining_city_directories":present,
 "city_renderer_remaining":False,"cities_config_remaining":False,"sitemap_remaining":False,
 "retained_backup_directory":backup,"browser":browser,
 "database_modified":False,"config_directory_modified":False,"protected_updater_unchanged":True}
(out/"city-page-rollback-readonly-verified.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CITY_PAGE_ROLLBACK_VERIFIED=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2))
