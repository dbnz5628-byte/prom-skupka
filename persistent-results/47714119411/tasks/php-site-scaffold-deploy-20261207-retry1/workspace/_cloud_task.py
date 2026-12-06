from __future__ import annotations
import hashlib, json, os, shutil, subprocess, sys
from io import BytesIO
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

source_root = Path(os.environ["CLOUD_TASK_WORKSPACE"]) / "source"
source_root.mkdir(parents=True, exist_ok=True)
raw_files = json.loads((Path(os.environ["CLOUD_TASK_WORKSPACE"]) / "input" / "site-files.json").read_text(encoding="utf-8"))
directories = json.loads((Path(os.environ["CLOUD_TASK_WORKSPACE"]) / "input" / "site-directories.json").read_text(encoding="utf-8"))

# Keep the brand mark already present on the live site when available.
logo_path = "assets/prom-skupka-logo-47706179164-47707262061.png"
try:
    logo_url = "/" + logo_path if api.exists(logo_path) else ""
except Exception:
    logo_url = ""
if "app/config/site.php" in raw_files:
    raw_files["app/config/site.php"] = raw_files["app/config/site.php"].replace("__LOGO_URL__", logo_url)

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

contents = {name: value.encode("utf-8") for name, value in raw_files.items()}
manifest = []
# Preflight every target file before making any change. Existing identical files are safe to reuse;
# existing different files abort the task and are never overwritten.
for relative, data in contents.items():
    path = root + "/" + relative
    try:
        if api.exists(path):
            current = api.read_bytes(path)
            current_hash = sha256(current)
            desired_hash = sha256(data)
            if current_hash != desired_hash:
                raise RuntimeError("Refusing to overwrite an existing non-matching preview file: " + path)
            manifest.append({"path": path, "sha256": desired_hash, "bytes": len(data), "action": "already_identical"})
        else:
            manifest.append({"path": path, "sha256": sha256(data), "bytes": len(data), "action": "create"})
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError("Could not safely inspect target path " + path + ": " + type(exc).__name__) from None

# Create only the isolated preview directory tree. No site-root, handler, or config paths are targeted.
for relative in sorted(set(directories), key=lambda x: (x.count("/"), x)):
    path = root + "/" + relative
    try:
        api.mkdir(path, parents=True)
    except Exception:
        # Some server adapters report "already exists"; accept only if the path can now be listed.
        try:
            api.list_dir(path, limit=1)
        except Exception:
            raise

for item in manifest:
    if item["action"] == "already_identical":
        continue
    relative = item["path"][len(root) + 1:]
    result = api.upload_file(item["path"], BytesIO(contents[relative]), overwrite=False, create_parents=False)
    if result.get("committed") is False:
        raise RuntimeError("Upload did not commit: " + item["path"])

# Confirm the current site's entry point and the protected updater are unchanged.
live_index = api.hash("index.html")
updater = api.hash("cloud-agent/updater.php")
if live_index.get("sha256") != "95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1":
    raise RuntimeError("The live index.html checksum differs from the preflight baseline.")
if updater.get("sha256") != "d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b":
    raise RuntimeError("The protected Site Handler updater checksum differs from the preflight baseline.")

# Browser verification against the staging URL; the production root is never redirected.
browser_report = {"home": {}, "routes": [], "mobile": {}, "protected_app_probe": {}}
console_errors = []
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    response = page.goto(base_url, wait_until="networkidle", timeout=45000)
    if response is None or response.status != 200:
        raise RuntimeError("PHP preview homepage did not return HTTP 200.")
    page.wait_for_selector("header.site-header")
    page.wait_for_selector("footer.site-footer")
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
        ("equipment/", "Какое оборудование мы рассматриваем"),
        ("equipment/compressors/", "Выкуп компрессоров и компрессорных агрегатов"),
        ("services/", "Работы с промышленным оборудованием"),
        ("gallery/", "Фотографии оборудования и работ"),
        ("contacts/", "Контакты и заявка на оценку"),
        ("privacy-policy/", "Политика обработки персональных данных"),
    ]
    for route, expected_heading in routes:
        route_response = page.goto(urljoin(base_url, route), wait_until="networkidle", timeout=45000)
        if route_response is None or route_response.status != 200:
            raise RuntimeError("PHP route did not return HTTP 200: " + route)
        heading = page.locator("h1").inner_text()
        if expected_heading not in heading:
            raise RuntimeError("Unexpected page heading for route: " + route)
        if page.locator("header.site-header").count() != 1 or page.locator("footer.site-footer").count() != 1:
            raise RuntimeError("Shared header/footer missing on: " + route)
        browser_report["routes"].append({"path": route, "status": route_response.status, "header": True, "footer": True})

    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(base_url, wait_until="networkidle", timeout=45000)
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
    probe_body = probe.text()
    if probe.status not in (403, 404) and ("<!doctype html" in probe_body.lower() or "site-header" in probe_body):
        raise RuntimeError("Private PHP view was unexpectedly exposed.")
    browser_report["protected_app_probe"] = {"status": probe.status, "content_not_exposed": True}
    browser.close()

php_lint = "php_binary_unavailable_on_runner"
php_binary = shutil.which("php")
if php_binary:
    errors = []
    for relative in contents:
        if relative.endswith(".php"):
            local = source_root / relative
            local.parent.mkdir(parents=True, exist_ok=True)
            local.write_bytes(contents[relative])
            result = subprocess.run([php_binary, "-l", str(local)], capture_output=True, text=True, timeout=15)
            if result.returncode:
                errors.append({"file": relative, "stderr": result.stderr[-1000:], "stdout": result.stdout[-1000:]})
    if errors:
        raise RuntimeError("PHP lint failed: " + json.dumps(errors, ensure_ascii=False))
    php_lint = "passed"

# Confirm every created file has the expected hash.
verified = []
for item in manifest:
    actual = api.hash(item["path"])
    if actual.get("sha256") != item["sha256"]:
        raise RuntimeError("SHA-256 verification failed: " + item["path"])
    verified.append({"path": item["path"], "sha256": item["sha256"], "bytes": item["bytes"]})

report = {
    "status": "success",
    "site": "https://prom-skupka.ru/",
    "preview_url": base_url,
    "architecture": "isolated multi-page PHP preview",
    "created_files": len(verified),
    "directories": len(directories),
    "php_lint": php_lint,
    "browser_qa": browser_report,
    "console_errors": console_errors,
    "logo_reused_from_existing_assets": bool(logo_url),
    "live_index_html_sha256_unchanged": live_index.get("sha256"),
    "site_handler_updater_sha256_unchanged": updater.get("sha256"),
    "protected_paths_not_modified": ["/cloud-agent/", "/config/", "/index.html", "/index.php", "/.htaccess"],
    "database_modified": False,
    "site_files_modified": True,
    "credentials_emitted": False,
    "files": verified
}
(artifacts / "php-site-scaffold-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
(artifacts / "php-site-scaffold-summary.md").write_text(
    "# PHP preview scaffold\\n\\n"
    f"- Status: {report['status']}\\n- Preview: {base_url}\\n"
    f"- New files: {len(verified)}\\n- Browser QA routes: {len(browser_report['routes'])}\\n"
    f"- PHP lint: {php_lint}\\n- Root index unchanged: yes\\n- Site Handler updater unchanged: yes\\n"
    "- Database modified: no\\n- Protected paths modified: no\\n",
    encoding="utf-8"
)
print("PHP_SITE_SCAFFOLD=SUCCESS")
print(json.dumps({k: v for k, v in report.items() if k != "files"}, ensure_ascii=False, indent=2))
