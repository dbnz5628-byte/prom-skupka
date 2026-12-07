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
BASE="https://prom-skupka.ru/"
OLD_INDEX="95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1"
UPDATER="d1243b87786200a56505055b53a7480fcca4033d8f1a7a73a87a8b929b"
# Correct the updater baseline below against the independently verified preflight value.
UPDATER="d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b"
BACKUP="php-site-preview/storage/backups/root-index-before-migration-20261207.html"
created_index=False; created_htaccess=False
activation_error=None; browser_report={}; bad=[]; failed=[]; console_errors=[]
root=api.list_dir("",limit=1000)
names={i.get("name") for i in root.get("items",[]) if isinstance(i,dict)}
if "index.php" in names or ".htaccess" in names:
    raise RuntimeError("Root activation targets are no longer absent; refusing overwrite.")
if api.hash("index.html").get("sha256")!=OLD_INDEX:
    raise RuntimeError("Original index.html checksum changed since backup; refusing activation.")
if api.hash("cloud-agent/updater.php").get("sha256")!=UPDATER:
    raise RuntimeError("Site Handler updater checksum changed; refusing activation.")
if api.hash(BACKUP).get("sha256")!=OLD_INDEX:
    raise RuntimeError("Verified server-side backup is missing or has changed; refusing activation.")

index_bytes=api.read_bytes("php-site-preview/index.php")
htaccess_bytes=api.read_bytes("php-site-preview/.htaccess")
if b"require_once __DIR__ . '/app/bootstrap.php';" not in index_bytes:
    raise RuntimeError("Preview root PHP entry point does not match the tested structure.")
if b"DirectoryIndex index.php" not in htaccess_bytes:
    raise RuntimeError("Preview .htaccess does not declare the tested PHP directory index.")
if api.hash("app/config/site.php").get("sha256")!="7c058d336fd0b5390aa078293723a0ec1622a01cc30d8c80d549906ae652c75f":
    raise RuntimeError("Staged root configuration differs from the verified root configuration.")
if api.hash("app/views/header.php").get("sha256")!="d84b0f8c47f2a58b3e0cd4a340cbe26fd62d09a0fbb997ac109b32f8439c9924":
    raise RuntimeError("Staged root header differs from the verified production header.")

def rollback():
    global created_index, created_htaccess
    errors=[]
    if created_htaccess:
        try: api.delete(".htaccess"); created_htaccess=False
        except Exception as e: errors.append("remove .htaccess: "+type(e).__name__)
    if created_index:
        try: api.delete("index.php"); created_index=False
        except Exception as e: errors.append("remove index.php: "+type(e).__name__)
    return errors

try:
    r=api.upload_file("index.php",BytesIO(index_bytes),overwrite=False,create_parents=False)
    if r.get("committed") is False: raise RuntimeError("Root index.php upload did not commit.")
    created_index=True
    if api.hash("index.php").get("sha256")!=hashlib.sha256(index_bytes).hexdigest():
        raise RuntimeError("Root index.php checksum verification failed.")

    chrome=Path(os.environ.get("ProgramFiles",r"C:\\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
    if not chrome.is_file(): raise RuntimeError("Installed Google Chrome was not found.")
    # Test the new PHP entry directly before changing the directory-index rule.
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=str(chrome),headless=True)
        page=browser.new_page()
        direct=page.goto(BASE+"index.php",wait_until="domcontentloaded",timeout=45000)
        direct_report={"status":direct.status if direct else None,"title":page.title(),"h1":page.locator("h1").inner_text()}
        browser.close()
    if direct_report["status"]!=200 or direct_report["title"]!="Главная — PROM-SKUPKA" or "Выкупаем промышленное холодильное оборудование" not in direct_report["h1"]:
        raise RuntimeError("New PHP homepage failed direct execution: "+json.dumps(direct_report,ensure_ascii=False))

    r=api.upload_file(".htaccess",BytesIO(htaccess_bytes),overwrite=False,create_parents=False)
    if r.get("committed") is False: raise RuntimeError("Root .htaccess upload did not commit.")
    created_htaccess=True
    if api.hash(".htaccess").get("sha256")!=hashlib.sha256(htaccess_bytes).hexdigest():
        raise RuntimeError("Root .htaccess checksum verification failed.")

    routes=[
    ("","Выкупаем промышленное холодильное оборудование"),
    ("about/","О компании PROM-SKUPKA"),
    ("equipment/","Какое оборудование мы рассматриваем"),
    ("equipment/compressors/","Выкуп компрессоров и компрессорных агрегатов"),
    ("equipment/evaporators/","Выкуп промышленных испарителей"),
    ("equipment/condensers/","Выкуп промышленных конденсаторов"),
    ("equipment/refrigeration/","Выкуп промышленного холодильного оборудования"),
    ("services/","Работы с промышленным оборудованием"),
    ("prices/","Как формируется оценка"),
    ("gallery/","Фотографии оборудования и работ"),
    ("geography/","Работаем по всей России"),
    ("contacts/","Контакты и заявка на оценку"),
    ("privacy-policy/","Политика обработки персональных данных"),
    ("personal-data-consent/","Согласие на обработку персональных данных"),
    ("site-owner-info/","Сведения о владельце сайта"),
    ]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=str(chrome),headless=True)
        page=browser.new_page(viewport={"width":1440,"height":1000})
        page.on("response",lambda x: bad.append({"status":x.status,"url":x.url}) if x.status>=400 else None)
        page.on("requestfailed",lambda x: failed.append({"url":x.url,"failure":x.failure}))
        page.on("console",lambda x: console_errors.append(x.text) if x.type=="error" else None)
        for route,expected in routes:
            response=page.goto(urljoin(BASE,route),wait_until="domcontentloaded",timeout=45000)
            if response is None or response.status!=200:
                raise RuntimeError("Activated route failed: /"+route)
            h1=page.locator("h1").inner_text()
            if expected not in h1: raise RuntimeError("Unexpected heading at /"+route+": "+h1)
            if page.locator("header.site-header").count()!=1 or page.locator("footer.site-footer").count()!=1:
                raise RuntimeError("Shared header/footer missing at /"+route)
            robots=page.locator('meta[name="robots"]').get_attribute("content")
            if robots!="index,follow": raise RuntimeError("Robots directive wrong at /"+route)
            browser_report.setdefault("routes",[]).append({"path":"/"+route,"status":response.status,"h1":h1})
        for asset in ["assets/css/site.css","assets/css/components.css","assets/css/responsive.css","assets/js/site.js","assets/prom-skupka-logo-47706179164-47707262061.png"]:
            response=page.request.get(urljoin(BASE,asset))
            if response.status!=200: raise RuntimeError("Required asset failed: "+asset+" HTTP "+str(response.status))
        page.set_viewport_size({"width":390,"height":844})
        page.goto(BASE+"contacts/",wait_until="domcontentloaded",timeout=45000)
        toggle=page.locator("[data-menu-toggle]")
        toggle.click()
        if toggle.get_attribute("aria-expanded")!="true" or page.locator("#mobile-nav").is_hidden():
            raise RuntimeError("Mobile navigation did not open on activated site.")
        page.locator("[data-open-contact]").first.click()
        if page.locator("#contact-drawer").is_hidden(): raise RuntimeError("Contact drawer did not open.")
        page.locator("[data-close-contact]").click()
        overflow=page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        if overflow: raise RuntimeError("Activated site has horizontal overflow.")
        private=page.request.get(BASE+"app/views/header.php")
        if private.status not in (403,404): raise RuntimeError("Private PHP view is exposed.")
        browser_report["mobile"]={"menu_opens":True,"contact_drawer_opens_and_closes":True,"horizontal_overflow":False}
        browser_report["private_view_status"]=private.status
        browser.close()
    critical=[x for x in bad if "favicon" not in x["url"].lower()]
    if critical: raise RuntimeError("Unexpected HTTP errors: "+json.dumps(critical,ensure_ascii=False))
except Exception as e:
    activation_error=type(e).__name__+": "+str(e)
    rollback_errors=rollback()
    # Verify the original production homepage is restored after rollback.
    chrome=Path(os.environ.get("ProgramFiles",r"C:\\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
    restored={}
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=str(chrome),headless=True)
            page=browser.new_page()
            resp=page.goto(BASE,wait_until="domcontentloaded",timeout=45000)
            restored={"status":resp.status if resp else None,"title":page.title()}
            browser.close()
    except Exception as re:
        restored={"error":type(re).__name__}
    if rollback_errors:
        final_status="rollback_incomplete"
    elif restored.get("status")==200 and restored.get("title")=="Выкуп промышленного холодильного оборудования — prom-skupka":
        final_status="rolled_back_to_original"
    else:
        final_status="rollback_attempted_verify_manually"
else:
    rollback_errors=[]
    restored=None
    final_status="active"

index_after=api.hash("index.html")
updater_after=api.hash("cloud-agent/updater.php")
backup_after=api.hash(BACKUP)
if index_after.get("sha256")!=OLD_INDEX:
    final_status="critical_index_html_changed"
if updater_after.get("sha256")!=UPDATER:
    final_status="critical_handler_updater_changed"
if backup_after.get("sha256")!=OLD_INDEX:
    final_status="critical_backup_changed"

report={
"status":final_status,"activation_error":activation_error,"direct_php_entry":direct_report if 'direct_report' in locals() else None,
"browser_qa":browser_report,"http_errors":bad,"failed_requests":failed,"console_errors":console_errors,
"rollback_errors":rollback_errors if 'rollback_errors' in locals() else [],
"homepage_after_rollback":restored,"root_index_html_sha256":index_after.get("sha256"),
"site_handler_updater_sha256":updater_after.get("sha256"),"server_backup_path":BACKUP,
"server_backup_sha256":backup_after.get("sha256"),"cloud_agent_modified":False,"config_directory_modified":False,
"database_modified":False,"old_index_html_preserved":index_after.get("sha256")==OLD_INDEX
}
(art/"root-php-activation-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
if final_status.startswith("critical_") or final_status=="rollback_incomplete":
    raise RuntimeError("Activation safety check failed: "+final_status)
