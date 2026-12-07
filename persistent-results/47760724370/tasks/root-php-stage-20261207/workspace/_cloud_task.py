from __future__ import annotations
import hashlib, json, os, re, sys
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
preview="php-site-preview"
root_listing=api.list_dir("",limit=1000)
root_items=root_listing.get("items",[])
root_names={i.get("name") for i in root_items if isinstance(i,dict)}
if "index.php" in root_names or ".htaccess" in root_names:
    raise RuntimeError("Root index.php or .htaccess already exists; refusing to overwrite.")
if "assets" not in root_names or "php-site-preview" not in root_names:
    raise RuntimeError("Expected root assets and verified PHP preview directories are missing.")

# Confirm the exact original production file before creating any backup or staged files.
old_hash=api.hash("index.html")
expected_old="95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1"
if old_hash.get("sha256") != expected_old:
    raise RuntimeError("Current index.html checksum differs from the verified baseline; aborting migration.")
old_bytes=api.read_bytes("index.html")
if hashlib.sha256(old_bytes).hexdigest()!=expected_old:
    raise RuntimeError("Read-back bytes for index.html do not match the baseline.")

# Enumerate the verified preview tree.
queue=[preview]; seen=set(); preview_files=[]; preview_dirs=[]
while queue:
    d=queue.pop(0)
    if d in seen: continue
    seen.add(d)
    listing=api.list_dir(d,limit=500)
    for it in listing.get("items",[]):
        if not isinstance(it,dict): continue
        p=it.get("path") or d+"/"+str(it.get("name",""))
        kind=it.get("type") or it.get("kind")
        if kind=="directory":
            preview_dirs.append(p); queue.append(p)
        else:
            preview_files.append(p)
if len(preview_files)!=30:
    raise RuntimeError(f"Expected 30 verified preview files, found {len(preview_files)}.")

# Build a full target inventory and refuse any overwrite.
target_files=[p[len(preview)+1:] for p in preview_files if p not in (preview+"/index.php",preview+"/.htaccess")]
existing_assets=api.walk_all("assets",limit=500,max_depth=20,max_entries=10000)
existing_paths=set()
for item in existing_assets:
    if isinstance(item,dict):
        p=item.get("path")
        if isinstance(p,str): existing_paths.add(p.strip("/"))
for p in target_files:
    parent=p.rsplit("/",1)[0] if "/" in p else ""
    if parent=="assets" or parent.startswith("assets/"):
        if p in existing_paths:
            raise RuntimeError("Target file already exists; refusing overwrite: "+p)
    elif parent:
        if parent.split("/",1)[0] in root_names:
            # Only the existing assets directory is permitted as a parent namespace.
            raise RuntimeError("Unexpected existing root namespace collision: "+parent)
    elif p in root_names:
        raise RuntimeError("Root file collision: "+p)

# Preserve an independently downloadable byte-exact backup and a server-side backup copy.
backup_server=preview+"/storage/backups/root-index-before-migration-20261207.html"
backup_listing=api.list_dir(preview+"/storage/backups",limit=100)
if any(isinstance(i,dict) and (i.get("name")=="root-index-before-migration-20261207.html" or i.get("path")==backup_server) for i in backup_listing.get("items",[])):
    raise RuntimeError("The designated server-side backup path already exists; refusing overwrite.")
(art/"original-root-index.html").write_bytes(old_bytes)
backup_upload=api.upload_file(backup_server,BytesIO(old_bytes),overwrite=False,create_parents=False)
if backup_upload.get("committed") is False:
    raise RuntimeError("Server-side backup upload did not commit.")
backup_check=api.hash(backup_server)
if backup_check.get("sha256")!=expected_old:
    raise RuntimeError("Server-side backup SHA-256 verification failed.")

# Create only missing directories under the new PHP tree; preserve existing /assets files.
target_dirs=sorted({p[len(preview)+1:] for p in preview_dirs},key=lambda p:(p.count("/"),p))
for rel in target_dirs:
    if rel=="assets":
        continue
    path=rel
    if path.startswith("assets/"):
        try:
            api.list_dir(path,limit=1)
        except Exception:
            api.mkdir(path,parents=True)
    else:
        api.mkdir(path,parents=True)

# Copy the verified PHP structure using create-only uploads. The root entry and root .htaccess
# are intentionally deferred until all nested routes pass QA.
uploaded=[]
file_hashes={}
for src in sorted(preview_files):
    if src in (preview+"/index.php",preview+"/.htaccess"):
        continue
    rel=src[len(preview)+1:]
    data=api.read_bytes(src)
    if rel=="app/config/site.php":
        text=data.decode("utf-8")
        old_line="'base_path' => '/php-site-preview',"
        if text.count(old_line)!=1:
            raise RuntimeError("Unexpected base_path configuration; refusing blind replacement.")
        data=text.replace(old_line,"'base_path' => '',").encode("utf-8")
    elif rel=="app/views/header.php":
        text=data.decode("utf-8")
        old_meta='<meta name="robots" content="noindex,nofollow">'
        if text.count(old_meta)!=1:
            raise RuntimeError("Expected exactly one preview noindex directive in header.php.")
        data=text.replace(old_meta,'<meta name="robots" content="index,follow">').encode("utf-8")
    result=api.upload_file(rel,BytesIO(data),overwrite=False,create_parents=False)
    if result.get("committed") is False:
        raise RuntimeError("Create-only upload did not commit: "+rel)
    actual=api.hash(rel)
    expected=hashlib.sha256(data).hexdigest()
    if actual.get("sha256")!=expected:
        raise RuntimeError("Post-upload checksum mismatch: "+rel)
    uploaded.append(rel)
    file_hashes[rel]=expected

# Browser QA of all nested production URLs before the homepage switch.
base="https://prom-skupka.ru/"
routes=[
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
chrome=Path(os.environ.get("ProgramFiles",r"C:\\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
if not chrome.is_file(): raise RuntimeError("Installed Google Chrome was not found.")
bad=[]; failed=[]; tested=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=str(chrome),headless=True)
    page=browser.new_page(viewport={"width":1440,"height":1000})
    page.on("response",lambda r: bad.append({"status":r.status,"url":r.url}) if r.status>=400 else None)
    page.on("requestfailed",lambda r: failed.append({"url":r.url,"failure":r.failure}))
    for route,heading_expected in routes:
        response=page.goto(urljoin(base,route),wait_until="domcontentloaded",timeout=45000)
        if response is None or response.status!=200:
            raise RuntimeError("Nested route failed before root activation: "+route)
        heading=page.locator("h1").inner_text()
        if heading_expected not in heading:
            raise RuntimeError("Unexpected h1 for "+route+": "+heading)
        if page.locator("header.site-header").count()!=1 or page.locator("footer.site-footer").count()!=1:
            raise RuntimeError("Shared header/footer missing on "+route)
        robots=page.locator('meta[name="robots"]').get_attribute("content")
        if robots!="index,follow":
            raise RuntimeError("Production robots directive incorrect on "+route+": "+str(robots))
        tested.append({"path":route,"status":response.status,"h1":heading})
    page.goto(base+"contacts/",wait_until="domcontentloaded",timeout=45000)
    page.set_viewport_size({"width":390,"height":844})
    toggle=page.locator("[data-menu-toggle]")
    toggle.click()
    if toggle.get_attribute("aria-expanded")!="true" or page.locator("#mobile-nav").is_hidden():
        raise RuntimeError("Root-staged mobile navigation failed.")
    page.locator("[data-open-contact]").first.click()
    if page.locator("#contact-drawer").is_hidden(): raise RuntimeError("Contact drawer failed to open.")
    page.locator("[data-close-contact]").click()
    if page.evaluate("document.documentElement.scrollWidth > window.innerWidth"):
        raise RuntimeError("Root-staged mobile layout has horizontal overflow.")
    private=page.request.get(base+"app/views/header.php")
    if private.status not in (403,404):
        raise RuntimeError("Private PHP view is not blocked; got HTTP "+str(private.status))
    browser.close()

# Root homepage remains on the original HTML until the final activation task.
root_after=api.hash("index.html")
updater=api.hash("cloud-agent/updater.php")
if root_after.get("sha256")!=expected_old:
    raise RuntimeError("Original root index.html changed during staging.")
expected_updater="d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b"
if updater.get("sha256")!=expected_updater:
    raise RuntimeError("Site Handler updater checksum changed during staging.")
root_page=page_title=None
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=str(chrome),headless=True)
    p=browser.new_page()
    rr=p.goto(base,wait_until="domcontentloaded",timeout=45000)
    root_page={"status":rr.status if rr else None,"title":p.title()}
    browser.close()
if root_page["status"]!=200:
    raise RuntimeError("Original root homepage stopped returning HTTP 200 during staging.")

report={
"status":"staged_and_verified","backup_server_path":backup_server,"backup_sha256":expected_old,
"backup_bytes":len(old_bytes),"backup_persisted_as_artifact":"original-root-index.html",
"uploaded_file_count":len(uploaded),"uploaded_files":uploaded,"file_sha256":file_hashes,
"tested_nested_routes":tested,"mobile_menu":True,"contact_drawer":True,"no_horizontal_overflow":True,
"private_app_view_http_status":private.status,"original_root_homepage":root_page,
"root_index_html_sha256_unchanged":root_after.get("sha256"),
"site_handler_updater_sha256_unchanged":updater.get("sha256"),
"root_index_php_deferred":True,"root_htaccess_deferred":True,
"database_modified":False,"cloud_agent_modified":False
}
(art/"root-php-stage-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
