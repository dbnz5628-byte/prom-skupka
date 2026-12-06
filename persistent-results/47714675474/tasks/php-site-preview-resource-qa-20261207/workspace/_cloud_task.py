from __future__ import annotations
import json, os, sys
from pathlib import Path
from urllib.parse import urljoin
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()
base_url = "https://prom-skupka.ru/php-site-preview/"
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)
chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
if not chrome.is_file():
    raise RuntimeError("Installed Google Chrome was not found.")

bad_responses = []
failed_requests = []
console_errors = []
images = []
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=str(chrome), headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.on("response", lambda response: bad_responses.append({"status": response.status, "url": response.url}) if response.status >= 400 else None)
    page.on("requestfailed", lambda request: failed_requests.append({"url": request.url, "failure": request.failure}))
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.goto(base_url, wait_until="networkidle", timeout=45000)
    page.wait_for_timeout(500)
    images = page.locator("img").evaluate_all(
        "(nodes) => nodes.map(img => ({src: img.currentSrc || img.src, complete: img.complete, naturalWidth: img.naturalWidth, alt: img.alt}))"
    )
    browser.close()

report = {
    "status": "success" if not bad_responses and not failed_requests else "resource_warnings",
    "preview_url": base_url,
    "http_errors": bad_responses,
    "failed_requests": failed_requests,
    "console_errors": console_errors,
    "images": images,
    "database_modified": False,
    "site_files_modified": False,
}
(artifacts / "php-site-preview-resource-qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("PHP_SITE_PREVIEW_RESOURCE_QA=" + report["status"].upper())
print(json.dumps(report, ensure_ascii=False, indent=2))
