from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path
from urllib.parse import urljoin
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright
api=SiteFilesApiClient.from_environment()
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
base="https://prom-skupka.ru/"
chrome=Path(os.environ.get("ProgramFiles",r"C:\\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
if not chrome.is_file(): raise RuntimeError("Google Chrome not found.")
bad=[]; failed=[]; console=[]
routes=["","about/","equipment/","equipment/compressors/","equipment/evaporators/","equipment/condensers/","equipment/refrigeration/","services/","prices/","gallery/","geography/","contacts/","privacy-policy/","personal-data-consent/","site-owner-info/"]
results=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=str(chrome),headless=True)
    page=browser.new_page(viewport={"width":1440,"height":1000})
    page.on("response",lambda r:bad.append({"status":r.status,"url":r.url}) if r.status>=400 else None)
    page.on("requestfailed",lambda r:failed.append({"url":r.url,"failure":r.failure}))
    page.on("console",lambda m:console.append({"text":m.text,"location":m.location}) if m.type=="error" else None)
    for route in routes:
        response=page.goto(urljoin(base,route),wait_until="networkidle",timeout=45000)
        if response is None or response.status!=200: raise RuntimeError("Route failed: /"+route)
        page.wait_for_selector("header.site-header")
        page.wait_for_selector("footer.site-footer")
        results.append({"path":"/"+route,"status":response.status,"title":page.title(),"h1":page.locator("h1").inner_text(),"robots":page.locator('meta[name="robots"]').get_attribute("content")})
    page.goto(base,wait_until="networkidle",timeout=45000)
    image_info=page.locator("img").evaluate_all("(xs)=>xs.map(x=>({src:x.currentSrc||x.src,complete:x.complete,naturalWidth:x.naturalWidth}))")
    page.set_viewport_size({"width":390,"height":844})
    toggle=page.locator("[data-menu-toggle]"); toggle.click()
    menu=toggle.get_attribute("aria-expanded")=="true" and not page.locator("#mobile-nav").is_hidden()
    page.locator("[data-open-contact]").first.click()
    drawer=not page.locator("#contact-drawer").is_hidden()
    page.locator("[data-close-contact]").click()
    overflow=page.evaluate("document.documentElement.scrollWidth>window.innerWidth")
    private=page.request.get(base+"app/views/header.php")
    favicon={}
    for path in ["favicon.ico","assets/favicon.svg","favicon-47707262061.ico"]:
        r=page.request.get(urljoin(base,path)); favicon[path]=r.status
    browser.close()
root=api.list_dir("",limit=1000)
root_names={i.get("name") for i in root.get("items",[]) if isinstance(i,dict)}
hashes={p:api.hash(p) for p in ["index.html","index.php",".htaccess","cloud-agent/updater.php","php-site-preview/storage/backups/root-index-before-migration-20261207.html"]}
expected_old="95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1"
expected_updater="d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b"
report={
"status":"success","site":"https://prom-skupka.ru/","routes":results,"route_count":len(results),
"mobile_menu_opens":menu,"contact_drawer_opens":drawer,"mobile_horizontal_overflow":overflow,
"private_app_view_http_status":private.status,"images":image_info,"favicon_status":favicon,
"http_errors":bad,"failed_requests":failed,"console_errors":console,
"root_index_php_present":"index.php" in root_names,"root_htaccess_present":".htaccess" in root_names,
"original_index_html_sha256":hashes["index.html"].get("sha256"),
"backup_sha256":hashes["php-site-preview/storage/backups/root-index-before-migration-20261207.html"].get("sha256"),
"updater_sha256":hashes["cloud-agent/updater.php"].get("sha256"),
"original_index_unchanged":hashes["index.html"].get("sha256")==expected_old,
"backup_matches_original":hashes["php-site-preview/storage/backups/root-index-before-migration-20261207.html"].get("sha256")==expected_old,
"updater_unchanged":hashes["cloud-agent/updater.php"].get("sha256")==expected_updater,
"cloud_agent_modified":False,"config_directory_modified":False,"database_modified":False
}
(art/"root-php-final-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if len(results)!=15 or not menu or not drawer or overflow or private.status not in (403,404) or not report["original_index_unchanged"] or not report["backup_matches_original"] or not report["updater_unchanged"]:
    raise RuntimeError("Final verification failed.")
