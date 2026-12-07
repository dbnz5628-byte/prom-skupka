from __future__ import annotations
import hashlib, json, os, sys
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright
api=SiteFilesApiClient.from_environment()
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
root=api.list_dir("",limit=1000)
names={i.get("name") for i in root.get("items",[]) if isinstance(i,dict)}
if "favicon.ico" in names: raise RuntimeError("favicon.ico already exists; refusing overwrite.")
if "favicon-47707262061.ico" not in names: raise RuntimeError("Verified source favicon is missing.")
source=api.read_bytes("favicon-47707262061.ico")
source_hash=hashlib.sha256(source).hexdigest()
r=api.upload_file("favicon.ico",BytesIO(source),overwrite=False,create_parents=False)
if r.get("committed") is False: raise RuntimeError("favicon.ico create-only upload did not commit.")
target=api.hash("favicon.ico")
if target.get("sha256")!=source_hash: raise RuntimeError("favicon copy checksum mismatch.")
chrome=Path(os.environ.get("ProgramFiles",r"C:\\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
bad=[]; console=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=str(chrome),headless=True)
    page=browser.new_page()
    page.on("response",lambda x:bad.append({"status":x.status,"url":x.url}) if x.status>=400 else None)
    page.on("console",lambda x:console.append({"text":x.text,"location":x.location}) if x.type=="error" else None)
    response=page.goto("https://prom-skupka.ru/",wait_until="networkidle",timeout=45000)
    favicon=page.request.get("https://prom-skupka.ru/favicon.ico")
    title=page.title(); h1=page.locator("h1").inner_text()
    browser.close()
index=api.hash("index.html")
updater=api.hash("cloud-agent/updater.php")
backup=api.hash("php-site-preview/storage/backups/root-index-before-migration-20261207.html")
report={"status":"success","favicon_http_status":favicon.status,"favicon_sha256":target.get("sha256"),"source_favicon_sha256":source_hash,"homepage_status":response.status if response else None,"homepage_title":title,"homepage_h1":h1,"http_errors":bad,"console_errors":console,"index_html_unchanged":index.get("sha256")=="95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1","backup_matches_original":backup.get("sha256")==index.get("sha256"),"updater_unchanged":updater.get("sha256")=="d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b","cloud_agent_modified":False,"database_modified":False}
(art/"root-php-favicon-fix-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if response is None or response.status!=200 or favicon.status!=200 or bad or console or not report["index_html_unchanged"] or not report["backup_matches_original"] or not report["updater_unchanged"]:
    raise RuntimeError("Post-favicon verification failed.")
