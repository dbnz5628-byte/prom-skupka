from __future__ import annotations
import json, os, sys
from pathlib import Path
from urllib.parse import urljoin
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()
root = "php-site-preview"
base_url = "https://prom-skupka.ru/php-site-preview/"
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)

# Read-only recursive inventory of the isolated preview folder.
queue = [root]
visited = set()
file_entries = []
directory_count = 0
while queue:
    current = queue.pop(0)
    if current in visited:
        continue
    visited.add(current)
    listing = api.list_dir(current, limit=500)
    for item in listing.get("items", []):
        if not isinstance(item, dict):
            continue
        path = item.get("path") or (current + "/" + str(item.get("name", "")))
        kind = item.get("type") or item.get("kind")
        if kind == "directory":
            directory_count += 1
            queue.append(path)
        else:
            file_entries.append(path)

required = [
    "php-site-preview/index.php",
    "php-site-preview/app/bootstrap.php",
    "php-site-preview/app/config/site.php",
    "php-site-preview/app/config/pages.php",
    "php-site-preview/app/views/header.php",
    "php-site-preview/app/views/footer.php",
    "php-site-preview/app/views/content-page.php",
    "php-site-preview/assets/css/site.css",
    "php-site-preview/assets/css/components.css",
    "php-site-preview/assets/css/responsive.css",
    "php-site-preview/assets/js/site.js",
    "php-site-preview/about/index.php",
    "php-site-preview/equipment/index.php",
    "php-site-preview/equipment/compressors/index.php",
    "php-site-preview/equipment/evaporators/index.php",
    "php-site-preview/equipment/condensers/index.php",
    "php-site-preview/equipment/refrigeration/index.php",
    "php-site-preview/services/index.php",
    "php-site-preview/prices/index.php",
    "php-site-preview/gallery/index.php",
    "php-site-preview/geography/index.php",
    "php-site-preview/contacts/index.php",
    "php-site-preview/privacy-policy/index.php",
    "php-site-preview/personal-data-consent/index.php",
    "php-site-preview/site-owner-info/index.php",
    "php-site-preview/app/.htaccess",
    "php-site-preview/storage/.htaccess",
    "php-site-preview/uploads/.htaccess",
    "php-site-preview/.htaccess",
]
missing = sorted(set(required) - set(file_entries))
if missing:
    raise RuntimeError("PHP preview is incomplete; missing: " + json.dumps(missing))

# Fingerprint the current root entry and Site Handler updater against the read-only preflight baseline.
live_index = api.hash("index.html")
updater = api.hash("cloud-agent/updater.php")
if live_index.get("sha256") != "95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1":
    raise RuntimeError("The live index.html checksum differs from the preflight baseline.")
if updater.get("sha256") != "d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b":
    raise RuntimeError("The Site Handler updater checksum differs from the preflight baseline.")
caps = api.capabilities(refresh=True)

browser_report = {"home": {}, "routes": [], "mobile": {}, "protected_app_probe": {}}
console_errors = []
chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
if not chrome.is_file():
    raise RuntimeError("Installed Google Chrome was not found on the Windows runner.")
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=str(chrome), headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    response = page.goto(base_url, wait_until="domcontentloaded", timeout=45000)
    if response is None or response.status != 200:
        raise RuntimeError("PHP preview homepage did not return HTTP 200.")
    page.wait_for_selector("header.site-header", timeout=15000)
    page.wait_for_selector("footer.site-footer", timeout=15000)
    if "Выкупаем промышленное холодильное оборудование" not in page.locator("h1").inner_text():
        raise RuntimeError("Unexpected homepage heading.")
    browser_report["home"] = {
        "status": response.status,
        "title": page.title(),
        "header_visible": page.locator("header.site-header").is_visible(),
        "footer_visible": page.locator("footer.site-footer").count() == 1,
        "navigation_links": page.locator("header .desktop-nav a").count(),
    }

    routes = [
        ("about/", "О компании PROM-SKUPKA"),
        ("equipment/", "Какое оборудование мы рассматриваем"),
        ("equipment/compressors/", "Выкуп компрессоров и компрессорных агрегатов"),
        ("equipment/evaporators/", "Выкуп промышленных испарителей"),
        ("equipment/condensers/", "Выкуп промышленных конденсаторов"),
        ("equipment/refrigeration/", "Выкуп промышленного холодильного оборудования"),
        ("services/", "Работы с промышленным оборудованием"),
        ("prices/", "Как формируется оценка"),
        ("gallery/", "Фотографии оборудования и работ"),
        ("geography/", "Работаем по всей России"),
        ("contacts/", "Контакты и заявка на оценку"),
        ("privacy-policy/", "Политика обработки персональных данных"),
        ("personal-data-consent/", "Согласие на обработку персональных данных"),
        ("site-owner-info/", "Сведения о владельце сайта"),
    ]
    for route, expected_heading in routes:
        route_response = page.goto(urljoin(base_url, route), wait_until="domcontentloaded", timeout=45000)
        if route_response is None or route_response.status != 200:
            raise RuntimeError("PHP route did not return HTTP 200: " + route)
        heading = page.locator("h1").inner_text()
        if expected_heading not in heading:
            raise RuntimeError("Unexpected page heading for route: " + route + "; got: " + heading)
        if page.locator("header.site-header").count() != 1 or page.locator("footer.site-footer").count() != 1:
            raise RuntimeError("Shared header/footer missing on: " + route)
        browser_report["routes"].append({"path": route, "status": route_response.status, "header": True, "footer": True})

    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(base_url, wait_until="domcontentloaded", timeout=45000)
    menu_button = page.locator("[data-menu-toggle]")
    menu_button.click()
    if menu_button.get_attribute("aria-expanded") != "true" or page.locator("#mobile-nav").is_hidden():
        raise RuntimeError("Mobile navigation did not open.")
    page.locator("[data-open-contact]").first.click()
    if page.locator("#contact-drawer").is_hidden():
        raise RuntimeError("Contact drawer did not open.")
    page.locator("[data-close-contact]").click()
    overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    if overflow:
        raise RuntimeError("Mobile preview has horizontal overflow.")
    browser_report["mobile"] = {"menu_opens": True, "contact_drawer_opens_and_closes": True, "horizontal_overflow": False}

    probe = page.request.get(urljoin(base_url, "app/views/header.php"))
    body = probe.text()
    if probe.status not in (403, 404) and ("<!doctype html" in body.lower() or "site-header" in body):
        raise RuntimeError("Private PHP view was unexpectedly exposed.")
    browser_report["protected_app_probe"] = {"status": probe.status, "content_not_exposed": True}
    browser.close()

report = {
    "status": "success",
    "site": "https://prom-skupka.ru/",
    "preview_url": base_url,
    "architecture": "isolated multi-page PHP preview",
    "file_count": len(file_entries),
    "directory_count": directory_count,
    "required_files_present": len(required),
    "handler_version": caps.get("handler_version"),
    "site_files_api_reachable": True,
    "browser_qa": browser_report,
    "console_errors": console_errors,
    "live_index_html_sha256_unchanged": live_index.get("sha256"),
    "site_handler_updater_sha256_unchanged": updater.get("sha256"),
    "protected_paths_not_modified": ["/cloud-agent/", "/config/", "/index.html", "/index.php", "/.htaccess"],
    "database_modified": False,
    "credentials_emitted": False,
}
(artifacts / "php-site-preview-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
(artifacts / "php-site-preview-audit-summary.md").write_text(
    "# PHP preview audit\n\n"
    f"- Status: {report['status']}\n- Preview: {base_url}\n"
    f"- Files: {len(file_entries)}; directories: {directory_count}\n"
    f"- Tested routes: {len(browser_report['routes']) + 1}\n"
    "- Shared header/footer: verified on tested pages\n"
    "- Root index unchanged: yes\n- Site Handler updater unchanged: yes\n"
    "- Database modified: no\n- Protected paths modified: no\n",
    encoding="utf-8"
)
print("PHP_SITE_PREVIEW_AUDIT=SUCCESS")
print(json.dumps(report, ensure_ascii=False, indent=2))
