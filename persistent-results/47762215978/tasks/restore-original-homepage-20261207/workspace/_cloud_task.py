from __future__ import annotations
import hashlib, json, os, sys
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://prom-skupka.ru/"
ORIGINAL_INDEX_SHA256 = "95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1"
UPDATER_SHA256 = "d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b"
BACKUP_PATH = "php-site-preview/storage/backups/root-index-before-migration-20261207.html"

# Mandatory read-only preflight. No changes are made until every guard below passes.
caps = api.capabilities(refresh=True)
if not caps:
    raise RuntimeError("Site Handler did not return capabilities.")
root_before = api.list_dir("", limit=1000)
root_entries = root_before.get("items", [])
root_names = {
    item.get("name") for item in root_entries
    if isinstance(item, dict) and isinstance(item.get("name"), str)
}
if "index.php" not in root_names or ".htaccess" not in root_names or "index.html" not in root_names:
    raise RuntimeError("Root entry inventory does not contain all three expected files; refusing restoration.")
if "cloud-agent" not in root_names:
    raise RuntimeError("Expected /cloud-agent directory is missing; refusing restoration.")

index_html_hash = api.hash("index.html")
backup_hash = api.hash(BACKUP_PATH)
updater_hash = api.hash("cloud-agent/updater.php")
if index_html_hash.get("sha256") != ORIGINAL_INDEX_SHA256:
    raise RuntimeError("The original root index.html no longer matches the saved original checksum.")
if backup_hash.get("sha256") != ORIGINAL_INDEX_SHA256:
    raise RuntimeError("The saved server-side backup does not match the original index.html.")
if updater_hash.get("sha256") != UPDATER_SHA256:
    raise RuntimeError("The Site Handler updater checksum differs from its protected baseline.")

# Verify these are exactly the two files created by the previous migration.
original_php_index = api.read_bytes("php-site-preview/index.php")
original_htaccess = api.read_bytes("php-site-preview/.htaccess")
root_php_hash = api.hash("index.php")
root_htaccess_hash = api.hash(".htaccess")
if root_php_hash.get("sha256") != hashlib.sha256(original_php_index).hexdigest():
    raise RuntimeError("Root index.php no longer matches the PHP preview copy; refusing to delete a changed file.")
if root_htaccess_hash.get("sha256") != hashlib.sha256(original_htaccess).hexdigest():
    raise RuntimeError("Root .htaccess no longer matches the exact file created for migration; refusing to delete it.")

# Confirm HTTPS site connectivity before restoring the original entry point.
chrome = Path(os.environ.get("ProgramFiles", r"C:\\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
if not chrome.is_file():
    raise RuntimeError("Installed Google Chrome was not found on the Cloud Sandbox runner.")
preflight_browser = {}
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=str(chrome), headless=True)
    page = browser.new_page()
    response = page.goto(BASE_URL, wait_until="domcontentloaded", timeout=45000)
    preflight_browser = {
        "http_status": response.status if response else None,
        "title_before_restore": page.title(),
    }
    browser.close()
if preflight_browser["http_status"] != 200:
    raise RuntimeError("The live site did not return HTTP 200 before restoration.")

# Preserve proof of the original file in this run's permanent result artifacts as well.
original_html = api.read_bytes("index.html")
if hashlib.sha256(original_html).hexdigest() != ORIGINAL_INDEX_SHA256:
    raise RuntimeError("Original index.html read-back checksum failed.")
(artifacts / "restored-original-index.html").write_bytes(original_html)

# Remove only the two exact migration files. All PHP content directories and assets are left intact.
# Removing .htaccess first returns directory handling to the host's previous default configuration.
delete_htaccess = api.delete(".htaccess")
delete_index_php = api.delete("index.php")

# Verify root inventory now selects the preserved original index.html.
root_after = api.list_dir("", limit=1000)
after_items = root_after.get("items", [])
after_names = {
    item.get("name") for item in after_items
    if isinstance(item, dict) and isinstance(item.get("name"), str)
}
if "index.html" not in after_names or "index.php" in after_names or ".htaccess" in after_names:
    raise RuntimeError("Root entry files are not in the expected restored state.")

index_after = api.hash("index.html")
updater_after = api.hash("cloud-agent/updater.php")
backup_after = api.hash(BACKUP_PATH)
if index_after.get("sha256") != ORIGINAL_INDEX_SHA256:
    raise RuntimeError("The original index.html checksum changed during restoration.")
if updater_after.get("sha256") != UPDATER_SHA256:
    raise RuntimeError("The Site Handler updater checksum changed during restoration.")
if backup_after.get("sha256") != ORIGINAL_INDEX_SHA256:
    raise RuntimeError("The server-side backup checksum changed during restoration.")

# Browser verification: homepage must now serve the byte-for-byte original HTML file,
# including all of its previous page content and markup.
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=str(chrome), headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    live_response = page.goto(BASE_URL, wait_until="networkidle", timeout=45000)
    if live_response is None or live_response.status != 200:
        raise RuntimeError("Restored homepage did not return HTTP 200.")
    live_body = live_response.body()
    live_sha256 = hashlib.sha256(live_body).hexdigest()
    live_title = page.title()
    live_h1 = page.locator("h1").all_inner_texts()
    body_text_length = len(page.locator("body").inner_text())
    # Sample the original site's main document links and headings; exact body hash is the decisive check.
    old_markup_matches = live_sha256 == ORIGINAL_INDEX_SHA256
    if not old_markup_matches:
        raise RuntimeError("The homepage response is not byte-for-byte equal to the original saved index.html.")

    page.set_viewport_size({"width": 390, "height": 844})
    mobile_response = page.goto(BASE_URL, wait_until="domcontentloaded", timeout=45000)
    mobile_width = page.evaluate("document.documentElement.scrollWidth")
    viewport_width = page.evaluate("window.innerWidth")
    browser.close()

if live_title != "Выкуп промышленного холодильного оборудования — prom-skupka":
    raise RuntimeError("Unexpected homepage title after restoration: " + live_title)
if not live_h1 or body_text_length < 1000:
    raise RuntimeError("The restored homepage appears to be missing its original content.")

report = {
    "status": "restored_original_homepage",
    "preflight": {
        "handler_version": caps.get("handler_version"),
        "site_files_api_reachable": True,
        "database_feature": (caps.get("features") or {}).get("database") if isinstance(caps.get("features"), dict) else caps.get("database"),
        "homepage_before_restore": preflight_browser,
    },
    "removed_only": [".htaccess", "index.php"],
    "original_index_html_preserved": True,
    "original_index_html_sha256": index_after.get("sha256"),
    "live_homepage_response_sha256": live_sha256,
    "live_response_matches_original_byte_for_byte": old_markup_matches,
    "homepage_http_status": live_response.status,
    "homepage_title": live_title,
    "homepage_h1": live_h1,
    "homepage_body_text_characters": body_text_length,
    "mobile_http_status": mobile_response.status if mobile_response else None,
    "mobile_has_horizontal_overflow": mobile_width > viewport_width,
    "server_backup_path": BACKUP_PATH,
    "server_backup_sha256": backup_after.get("sha256"),
    "site_handler_updater_sha256": updater_after.get("sha256"),
    "cloud_agent_modified": False,
    "config_directory_modified": False,
    "database_modified": False,
    "php_page_files_preserved": True,
}
(artifacts / "homepage-restoration-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps(report, ensure_ascii=False, indent=2))
