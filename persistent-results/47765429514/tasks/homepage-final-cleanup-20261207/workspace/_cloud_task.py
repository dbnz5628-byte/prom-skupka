from __future__ import annotations
import hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient,SiteFileNotFoundError
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True,exist_ok=True)
expected_root={
 "index.html":"95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1",
 "index.php":"54fa20d0c803995e6e9bb7d930d3be5c0be88b8416b9a7e1f76b8bffbef4f276",
 ".htaccess":"83182e2c69d8e9c8cb6fad08be5890461d894a4b16fd25c597f5f4adde38a8c1",
 "app/views/header.php":"374b421658c0e19e6f695684bd968332aa0f22e9dbee8e8c146d61558a09d633",
 "app/views/footer.php":"bcd02707e19e5afac8278596d004b19de36efc8b738f309c558072514e21e271",
 "app/views/homepage-legacy-content.php":"dd09e0d371437d5e4fdf1d3f069f781749e25e8d0e3feb349c660783ef9b4676",
 "app/views/homepage-legacy-scripts.php":"36a103c84d000b2a2a05853eb69db9dc7d424398663a973a7d63f63b62e39bda",
 "assets/css/homepage-legacy.css":"470e6e94754b2defbb03161148a75d41f93073c343c9ac20bcf1c2a73150cf9d",
 "cloud-agent/updater.php":"d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b"
}
for path,digest in expected_root.items():
 if api.hash(path).get("sha256")!=digest:
  raise RuntimeError("Root integrity check failed; preview cleanup cancelled: "+path)

temporary={
 "php-site-preview/app/views/header-home-test.php":"06c1982ffbfce21eb95e56328a7597cfffca7e088c3b3af4b811b004f0e5d163",
 "php-site-preview/app/views/homepage-legacy-content.php":"dd09e0d371437d5e4fdf1d3f069f781749e25e8d0e3feb349c660783ef9b4676",
 "php-site-preview/app/views/homepage-legacy-scripts.php":"36a103c84d000b2a2a05853eb69db9dc7d424398663a973a7d63f63b62e39bda",
 "php-site-preview/assets/css/homepage-legacy.css":"470e6e94754b2defbb03161148a75d41f93073c343c9ac20bcf1c2a73150cf9d",
 "php-site-preview/homepage-integration-test.php":"2b1aa8ef3efbab4a8927012529e72322121874b1b3388784a583a36a755345b1"
}
for path,digest in temporary.items():
 if api.hash(path).get("sha256")!=digest:
  raise RuntimeError("A temporary preview file differs from its test checksum; cleanup cancelled: "+path)

# Delete only the five test-only files created in the successful staging task.
removed=[]
for path,digest in temporary.items():
 current=api.hash(path).get("sha256")
 if current!=digest:
  raise RuntimeError("Refusing to delete a file whose checksum changed: "+path)
 result=api.delete(path)
 removed.append({"path":path,"sha256":digest,"deleted":result.get("deleted",True)})

for path in temporary:
 try:
  api.hash(path)
 except SiteFileNotFoundError:
  continue
 raise RuntimeError("Temporary test file remains after cleanup: "+path)

# Recheck the live site after cleanup; keep both PHP root and legacy preview reachable.
browser_qa={}
with sync_playwright() as p:
 chrome=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
 if not chrome.is_file(): chrome=Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
 browser=p.chromium.launch(executable_path=str(chrome),headless=True)
 for label,viewport in [("desktop",{"width":1440,"height":1000}),("mobile",{"width":390,"height":844})]:
  page=browser.new_page(viewport=viewport)
  bad=[];errors=[]
  page.on("response",lambda r:bad.append({"status":r.status,"url":r.url}) if r.status>=400 else None)
  page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
  page.on("pageerror",lambda e:errors.append(str(e)))
  response=page.goto("https://prom-skupka.ru/",wait_until="networkidle",timeout=60000)
  if response is None or response.status!=200: raise RuntimeError("Root homepage failed final "+label+" request.")
  state=page.evaluate("""() => ({
    title:document.title,
    h1:[...document.querySelectorAll("#legacy-home-main h1")].map(x=>x.innerText.trim()),
    sections:document.querySelectorAll("#legacy-home-main section").length,
    header:document.querySelectorAll("body > header.site-header").length,
    footer:document.querySelectorAll("body > footer.site-footer").length,
    mainTextLength:document.querySelector("#legacy-home-main")?.innerText.length||0,
    width:innerWidth,scrollWidth:document.documentElement.scrollWidth
  })""")
  if state["sections"]!=10 or state["header"]!=1 or state["footer"]!=1 or state["mainTextLength"]<8000:
   raise RuntimeError("Root homepage final structure/content check failed on "+label+".")
  if state["scrollWidth"]>state["width"] or bad or errors:
   raise RuntimeError("Root homepage final browser errors or overflow on "+label+".")
  browser_qa[label]={"http":response.status,"state":state,"bad_responses":bad,"console_errors":errors}
  page.close()
 preview=browser.new_page()
 preview_response=preview.goto("https://prom-skupka.ru/php-site-preview/",wait_until="domcontentloaded",timeout=30000)
 if preview_response is None or preview_response.status!=200:
  raise RuntimeError("Original PHP preview route was affected by temporary file cleanup.")
 preview.close()
 about=browser.new_page()
 about_response=about.goto("https://prom-skupka.ru/about/",wait_until="domcontentloaded",timeout=30000)
 if about_response is None or about_response.status!=200:
  raise RuntimeError("Existing /about/ route failed final check.")
 about.close()
 browser.close()

for path,digest in expected_root.items():
 if api.hash(path).get("sha256")!=digest:
  raise RuntimeError("Root integrity changed during preview cleanup: "+path)

report={
 "status":"cleanup_complete_root_still_verified",
 "temporary_test_files_removed":removed,
 "original_php_preview_http":preview_response.status,
 "about_route_http":about_response.status,
 "final_root_browser_qa":browser_qa,
 "root_file_hashes":{p:api.hash(p).get("sha256") for p in expected_root},
 "database_modified":False,
 "config_directory_modified":False,
 "protected_updater_unchanged":True
}
(artifacts/"homepage-final-cleanup-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("HOMEPAGE_TEMP_CLEANUP=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2))
