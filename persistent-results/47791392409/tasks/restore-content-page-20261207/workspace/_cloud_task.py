import os,sys,json,hashlib,subprocess,tempfile,shutil,time
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright
api=SiteFilesApiClient.from_environment()
backup="storage/backups/site-expansion-20261207-r3/app-views-content-page.php.bak"
target="app/views/content-page.php"
raw=api.read_bytes(backup)
expected_previous_sha="4d1e712c1297e2baefe06de51bddb215dcf3b09fdb7f3cd10ee15cef3fdcc4ee"
sha=hashlib.sha256(raw).hexdigest()
if sha!=expected_previous_sha:
    raise RuntimeError("Backup file checksum did not match the pre-expansion production content-page.php; refusing to restore an unexpected source: "+sha)
if api.exists(target):
    raise RuntimeError("Target content-page.php unexpectedly exists; refusing to overwrite it.")
api.write_bytes(target,raw,create_parents=False)
restored=api.read_bytes(target)
if hashlib.sha256(restored).hexdigest()!=sha:
    raise RuntimeError("Restored file SHA-256 mismatch.")
php=shutil.which("php")
lint={"available":bool(php)}
if php:
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/"content-page.php";p.write_bytes(restored)
        cp=subprocess.run([php,"-l",str(p)],capture_output=True,text=True,timeout=30)
        lint.update({"returncode":cp.returncode,"stdout":cp.stdout,"stderr":cp.stderr})
        if cp.returncode: raise RuntimeError("Restored PHP template has a syntax error.")
checks={}
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    page=browser.new_page(viewport={"width":1365,"height":900})
    for route in ["/","/about/","/contacts/","/geography/","/services/","/equipment/","/gallery/","/prices/","/balashiha/"]:
        resp=page.goto("https://prom-skupka.ru"+route+"?restore_check="+str(int(time.time()*1000)),wait_until="domcontentloaded",timeout=60000)
        status=resp.status if resp else None
        h1=page.locator("h1").first.inner_text() if page.locator("h1").count() else None
        checks[route]={"http":status,"h1":h1}
        if status!=200: raise RuntimeError("Page route did not recover: "+route+" -> "+str(status))
    browser.close()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
report={"status":"success","restored_file":target,"backup_source":backup,"sha256":sha,"php_lint":lint,"browser_checks":checks,"database_modified":False}
(out/"content-page-recovery-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("CONTENT_PAGE_RECOVERY=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2))
