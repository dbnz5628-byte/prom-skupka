from __future__ import annotations
import hashlib, io, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient, SiteFileNotFoundError
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True,exist_ok=True)
BASE_INDEX="95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1"
BASE_HEADER="d84b0f8c47f2a58b3e0cd4a340cbe26fd62d09a0fbb997ac109b32f8439c9924"
BASE_FOOTER="bcd02707e19e5afac8278596d004b19de36efc8b738f309c558072514e21e271"
BASE_CONFIG="7c058d336fd0b5390aa078293723a0ec1622a01cc30d8c80d549906ae652c75f"
BASE_UPDATER="d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b"
ROLLBACK_INDEX="php-site-preview/storage/backups/root-index-before-migration-20261207.html"
HEADER_BACKUP="php-site-preview/storage/backups/root-header-before-home-integration-20261207.php"
PREVIEW="php-site-preview"

def sha(data):
 return hashlib.sha256(data).hexdigest()
def get_hash(path):
 return api.hash(path).get("sha256")
def missing(path):
 try:
  api.hash(path)
  return False
 except SiteFileNotFoundError:
  return True
def create_only(path,data):
 digest=sha(data)
 try:
  current=api.hash(path).get("sha256")
 except SiteFileNotFoundError:
  current=None
 if current is not None:
  if current==digest: return {"path":path,"sha256":digest,"already_identical":True}
  raise RuntimeError("Refusing to overwrite an existing non-identical file: "+path)
 result=api.upload_file(path,io.BytesIO(data),overwrite=False,create_parents=True)
 if result.get("committed") is False or api.hash(path).get("sha256")!=digest:
  raise RuntimeError("Create-only upload did not verify: "+path)
 return {"path":path,"sha256":digest,"bytes":len(data),"created":True}
def norm(value):
 return re.sub(r"\s+"," ",value or "").strip()

handler=api.handler_capabilities()
ping=api.ping()
capabilities=api.capabilities(refresh=True)
features=capabilities.get("features",{}) if isinstance(capabilities,dict) else {}
if not ping or features.get("database") is True:
 raise RuntimeError("Preflight failed or database capability unexpectedly enabled.")
if get_hash("index.html")!=BASE_INDEX or get_hash(ROLLBACK_INDEX)!=BASE_INDEX:
 raise RuntimeError("The live original homepage or saved rollback copy changed.")
if get_hash("cloud-agent/updater.php")!=BASE_UPDATER:
 raise RuntimeError("Protected /cloud-agent/updater.php does not match the baseline.")
if get_hash("app/views/header.php")!=BASE_HEADER or get_hash("app/views/footer.php")!=BASE_FOOTER:
 raise RuntimeError("Shared PHP header/footer changed since verified audit.")
if get_hash("app/config/site.php")!=BASE_CONFIG:
 raise RuntimeError("Root site config changed since verified audit.")
root_names={str(x.get("name")) for x in api.list_dir("",limit=1000).get("items",[]) if isinstance(x,dict)}
if "index.php" in root_names or ".htaccess" in root_names:
 raise RuntimeError("Root index.php or .htaccess already exists; refusing activation.")
try:
 api.list_dir("assets/css",limit=500)
except SiteFileNotFoundError:
 api.mkdir("assets/css",parents=True)

# Use the exact files already compared against the original homepage in the passing preview browser tests.
content=api.read_bytes(PREVIEW+"/app/views/homepage-legacy-content.php")
scripts=api.read_bytes(PREVIEW+"/app/views/homepage-legacy-scripts.php")
legacy_css=api.read_bytes(PREVIEW+"/assets/css/homepage-legacy.css")
expected_hashes={
 "content":"dd09e0d371437d5e4fdf1d3f069f781749e25e8d0e3feb349c660783ef9b4676",
 "scripts":"36a103c84d000b2a2a05853eb69db9dc7d424398663a973a7d63f63b62e39bda",
 "legacy_css":"470e6e94754b2defbb03161148a75d41f93073c343c9ac20bcf1c2a73150cf9d"
}
for label,data in [("content",content),("scripts",scripts),("legacy_css",legacy_css)]:
 if sha(data)!=expected_hashes[label]:
  raise RuntimeError("A browser-verified preview artifact changed: "+label)

# Complete shared styles/scripts required by the existing root PHP page templates.
common_assets={}
for relative in ["assets/css/site.css","assets/css/components.css","assets/css/responsive.css","assets/js/site.js"]:
 source_bytes=api.read_bytes(PREVIEW+"/"+relative)
 common_assets[relative]=create_only(relative,source_bytes)

# The preview's minimal directory-index rules were tested successfully; no rewrite rules are allowed.
htaccess=api.read_bytes(PREVIEW+"/.htaccess")
htaccess_text=htaccess.decode("utf-8-sig")
if "DirectoryIndex" not in htaccess_text or "index.php" not in htaccess_text:
 raise RuntimeError("Preview .htaccess does not contain its tested PHP DirectoryIndex rule.")
if "RewriteRule" in htaccess_text or "Redirect" in htaccess_text:
 raise RuntimeError("Preview .htaccess includes extra routing rules; refusing to copy them to root.")

# Add only optional title/stylesheet handling to the existing shared header.
root_header=api.read_bytes("app/views/header.php").decode("utf-8-sig")
if "fullPageTitle" in root_header or "extraStylesheet" in root_header:
 raise RuntimeError("Root header already contains integration changes; stop for fresh review.")
old_title="<title><?= h($pageTitle) ?> — <?= h($siteConfig['site_name']) ?></title>"
new_title="""<?php $documentTitle = isset($fullPageTitle) ? (string) $fullPageTitle : ($pageTitle . ' — ' . $siteConfig['site_name']); ?>
  <title><?= h($documentTitle) ?></title>"""
if old_title not in root_header or "</head>" not in root_header:
 raise RuntimeError("Root shared header differs from the audited source.")
patched_header=root_header.replace(old_title,new_title,1)
extra_link="""<?php if (!empty($extraStylesheet)): ?>
  <link rel="stylesheet" href="<?= h(preview_url((string) $extraStylesheet)) ?>">
  <?php endif; ?>
"""
patched_header=patched_header.replace("</head>",extra_link+"</head>",1)
root_header_bytes=patched_header.encode("utf-8")

root_index="""<?php
require_once __DIR__ . '/app/bootstrap.php';
$pageTitle = 'Выкуп промышленного холодильного оборудования';
$fullPageTitle = 'Выкуп промышленного холодильного оборудования — prom-skupka';
$pageDescription = 'Купим дорого промышленное холодильное оборудование. Выкуп, оценка, демонтаж, погрузка и вывоз по всей России.';
$activePage = 'home';
$extraStylesheet = 'assets/css/homepage-legacy.css';
require APP_ROOT . '/views/header.php';
require APP_ROOT . '/views/homepage-legacy-content.php';
require APP_ROOT . '/views/homepage-legacy-scripts.php';
require APP_ROOT . '/views/footer.php';
""".encode("utf-8")

created_files={}
activation_hashes={}
try:
 # Back up the shared template before its single guarded overwrite.
 try:
  backup_hash=get_hash(HEADER_BACKUP)
 except SiteFileNotFoundError:
  backup_hash=None
 if backup_hash is None:
  api.upload_file(HEADER_BACKUP,io.BytesIO(root_header.encode("utf-8")),overwrite=False,create_parents=False)
  backup_hash=get_hash(HEADER_BACKUP)
 if backup_hash!=BASE_HEADER:
  raise RuntimeError("Root header backup does not match its original checksum.")

 for path,data in [
  ("app/views/homepage-legacy-content.php",content),
  ("app/views/homepage-legacy-scripts.php",scripts),
  ("assets/css/homepage-legacy.css",legacy_css)
 ]:
  created_files[path]=create_only(path,data)

 # Copy common PHP assets only if missing, never overwrite a pre-existing non-identical asset.
 header_upload=api.upload_file(
  "app/views/header.php",io.BytesIO(root_header_bytes),
  overwrite=True,expected_target_sha256=BASE_HEADER,create_parents=False
 )
 patched_header_sha=sha(root_header_bytes)
 if header_upload.get("committed") is False or get_hash("app/views/header.php")!=patched_header_sha:
  raise RuntimeError("Guarded shared-header update did not verify.")

 # Only now create the root entry point, after all required files are ready.
 root_index_hash=sha(root_index)
 result=api.upload_file("index.php",io.BytesIO(root_index),overwrite=False,create_parents=False)
 if result.get("committed") is False or get_hash("index.php")!=root_index_hash:
  raise RuntimeError("Root PHP front controller did not verify.")
 activation_hashes["index.php"]=root_index_hash

 htaccess_hash=sha(htaccess)
 result=api.upload_file(".htaccess",io.BytesIO(htaccess),overwrite=False,create_parents=False)
 if result.get("committed") is False or get_hash(".htaccess")!=htaccess_hash:
  raise RuntimeError("Root DirectoryIndex configuration did not verify.")
 activation_hashes[".htaccess"]=htaccess_hash

 browser_qa={}
 key_routes=[
  "/about/","/equipment/","/equipment/compressors/","/equipment/evaporators/",
  "/equipment/condensers/","/equipment/refrigeration/","/services/","/prices/",
  "/gallery/","/geography/","/contacts/","/privacy-policy/",
  "/personal-data-consent/","/site-owner-info/"
 ]
 with sync_playwright() as p:
  chrome=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
  if not chrome.is_file(): chrome=Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
  browser=p.chromium.launch(executable_path=str(chrome),headless=True)

  preview=browser.new_page(viewport={"width":1440,"height":1000})
  preview_response=preview.goto("https://prom-skupka.ru/php-site-preview/homepage-integration-test.php",wait_until="networkidle",timeout=60000)
  if preview_response is None or preview_response.status!=200:
   raise RuntimeError("Verified preview baseline is unavailable.")
  expected_text=preview.locator("#legacy-home-main").inner_text()
  expected_headings=preview.locator("#legacy-home-main h1,#legacy-home-main h2,#legacy-home-main h3").all_inner_texts()
  expected_sections=preview.locator("#legacy-home-main section").count()
  preview.close()

  for label,viewport in [("desktop",{"width":1440,"height":1000}),("mobile",{"width":390,"height":844})]:
   page=browser.new_page(viewport=viewport)
   bad=[]; errors=[]
   page.on("response",lambda r:bad.append({"status":r.status,"url":r.url}) if r.status>=400 else None)
   page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
   page.on("pageerror",lambda e:errors.append(str(e)))
   response=page.goto("https://prom-skupka.ru/",wait_until="networkidle",timeout=60000)
   if response is None or response.status!=200:
    raise RuntimeError(label+" root homepage did not return HTTP 200.")
   page.wait_for_timeout(300)
   state=page.evaluate("""() => ({
    title:document.title,
    mainText:document.querySelector("#legacy-home-main")?.innerText||"",
    headings:[...document.querySelectorAll("#legacy-home-main h1,#legacy-home-main h2,#legacy-home-main h3")].map(x=>x.innerText.trim()),
    sections:document.querySelectorAll("#legacy-home-main section").length,
    headerCount:document.querySelectorAll("body > header.site-header").length,
    footerCount:document.querySelectorAll("body > footer.site-footer").length,
    legacyStylesheet:[...document.styleSheets].some(x=>(x.href||"").endsWith("/assets/css/homepage-legacy.css")),
    width:innerWidth,scrollWidth:document.documentElement.scrollWidth
   })""")
   if norm(state["mainText"])!=norm(expected_text):
    raise RuntimeError(label+" root main content differs from original verified content.")
   if state["headings"]!=[x.strip() for x in expected_headings] or state["sections"]!=expected_sections or expected_sections!=10:
    raise RuntimeError(label+" root heading/section structure differs from preview.")
   if state["headerCount"]!=1 or state["footerCount"]!=1 or not state["legacyStylesheet"]:
    raise RuntimeError(label+" root shared header/footer or legacy CSS missing.")
   if state["scrollWidth"]>state["width"]:
    raise RuntimeError(label+" root page has horizontal overflow.")
   if label=="desktop":
    page.locator("#legacy-home-main a.btn").first.click()
    page.wait_for_timeout(300)
    state["leadModalOpens"]=page.locator("#lead-modal-overlay").is_visible() and "is-open" in (page.locator("#lead-modal-overlay").get_attribute("class") or "")
    if not state["leadModalOpens"]: raise RuntimeError("Root original lead modal did not open.")
    page.locator("#lead-modal-overlay .lead-modal-close").click()
    page.wait_for_timeout(300)
    page.locator("#equipment-gallery .gallery-slide").first.click()
    page.wait_for_timeout(200)
    state["galleryLightboxOpens"]=page.locator("#gallery-lightbox").is_visible()
    if not state["galleryLightboxOpens"]: raise RuntimeError("Root equipment gallery lightbox did not open.")
    page.locator("#gallery-lightbox .gallery-lightbox-close").click()
    page.wait_for_timeout(150)
    page.locator("[data-open-contact]").first.click()
    page.wait_for_timeout(250)
    state["sharedContactDrawerOpens"]=page.locator("#contact-drawer").is_visible() and page.locator("#contact-drawer").get_attribute("aria-hidden")=="false"
    if not state["sharedContactDrawerOpens"]: raise RuntimeError("Root shared contact drawer did not open.")
   else:
    page.locator("[data-menu-toggle]").click()
    page.wait_for_timeout(200)
    state["mobileMenuOpens"]=page.locator("#mobile-nav").is_visible()
    if not state["mobileMenuOpens"]: raise RuntimeError("Root mobile navigation did not open.")
   if bad or errors:
    raise RuntimeError(label+" root resource or JavaScript errors: "+json.dumps({"bad":bad,"errors":errors[:20]}))
   browser_qa[label]={"http":response.status,"state":state,"bad_responses":bad,"console_errors":errors}
   page.close()

  route_results=[]
  for route in key_routes:
   page=browser.new_page(viewport={"width":1280,"height":900})
   response=page.goto("https://prom-skupka.ru"+route,wait_until="domcontentloaded",timeout=30000)
   if response is None or response.status!=200:
    raise RuntimeError("Existing PHP route failed: "+route)
   structure=page.evaluate("""() => ({
    title:document.title,
    header:!!document.querySelector("header.site-header"),
    footer:!!document.querySelector("footer.site-footer"),
    bodyLength:document.body.innerText.length
   })""")
   if not structure["header"] or not structure["footer"] or structure["bodyLength"]<100:
    raise RuntimeError("Existing PHP route lost shared layout or content: "+route)
   route_results.append({"path":route,"http":response.status,"title":structure["title"],"body_text_characters":structure["bodyLength"],"header":structure["header"],"footer":structure["footer"]})
   page.close()
  browser.close()

 if get_hash("index.html")!=BASE_INDEX or get_hash("cloud-agent/updater.php")!=BASE_UPDATER:
  raise RuntimeError("Original index.html or protected updater changed.")
 if get_hash("app/views/footer.php")!=BASE_FOOTER:
  raise RuntimeError("Shared footer changed unexpectedly.")
 report={
  "status":"root_homepage_integrated_and_verified",
  "live_homepage":"https://prom-skupka/",
  "original_index_html_sha256":get_hash("index.html"),
  "original_index_html_preserved":True,
  "original_rollback_copy_sha256":get_hash(ROLLBACK_INDEX),
  "shared_header_backup_path":HEADER_BACKUP,
  "shared_header_backup_sha256":get_hash(HEADER_BACKUP),
  "shared_header_new_sha256":get_hash("app/views/header.php"),
  "shared_footer_unchanged_sha256":get_hash("app/views/footer.php"),
  "root_php_front_controller_sha256":get_hash("index.php"),
  "root_htaccess_sha256":get_hash(".htaccess"),
  "legacy_content_sha256":get_hash("app/views/homepage-legacy-content.php"),
  "legacy_scripts_sha256":get_hash("app/views/homepage-legacy-scripts.php"),
  "legacy_css_sha256":get_hash("assets/css/homepage-legacy.css"),
  "common_assets":common_assets,
  "desktop_mobile_browser_qa":browser_qa,
  "existing_php_routes":route_results,
  "protected_updater_unchanged":True,
  "config_directory_modified":False,
  "database_modified":False,
  "credentials_emitted":False,
  "rollback_performed":False
 }
 (artifacts/"root-homepage-integration-deployment-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
 print("ROOT_HOMEPAGE_INTEGRATION=SUCCESS")
 print(json.dumps(report,ensure_ascii=False,indent=2))

except Exception as exc:
 rollback={"attempted":False,"removed":[],"errors":[]}
 for path in [".htaccess","index.php"]:
  expected=activation_hashes.get(path)
  if not expected: continue
  try:
   current=get_hash(path)
   if current==expected:
    api.delete(path)
    rollback["removed"].append(path)
   elif current is not None:
    rollback["errors"].append(path+": checksum differs; not deleted")
  except SiteFileNotFoundError:
   pass
  except Exception as rollback_exc:
   rollback["errors"].append(path+": "+type(rollback_exc).__name__)
 rollback["attempted"]=bool(activation_hashes)
 rollback["original_index_html_sha256"]=get_hash("index.html")
 rollback["protected_updater_sha256"]=get_hash("cloud-agent/updater.php")
 rollback["remaining_root_index_php"]=not missing("index.php")
 rollback["remaining_root_htaccess"]=not missing(".htaccess")
 failure={
  "status":"deployment_failed_rolled_back" if rollback["removed"] else "deployment_failed_before_or_during_activation",
  "error_type":type(exc).__name__,
  "error":str(exc)[:2000],
  "rollback":rollback,
  "database_modified":False,
  "config_directory_modified":False,
  "credentials_emitted":False
 }
 (artifacts/"root-homepage-integration-deployment-report.json").write_text(json.dumps(failure,ensure_ascii=False,indent=2),encoding="utf-8")
 print("ROOT_HOMEPAGE_INTEGRATION=FAILED")
 print(json.dumps(failure,ensure_ascii=False,indent=2))
 raise
