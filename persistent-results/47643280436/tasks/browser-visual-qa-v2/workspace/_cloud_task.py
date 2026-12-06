from __future__ import annotations
import json, os, subprocess, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

url = "https://prom-skupka.ru/"
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
page_errors = []
console_errors = []

def launch_chromium(p):
    try:
        return p.chromium.launch(headless=True)
    except Exception:
        subprocess.check_call([sys.executable, "-m", "playwright", "install", "chromium"])
        return p.chromium.launch(headless=True)

def inspect_page(page, label):
    response = page.goto(url, wait_until="networkidle", timeout=60000)
    if response is None or response.status != 200:
        raise RuntimeError(label + ": homepage did not return HTTP 200.")
    page.wait_for_load_state("domcontentloaded")
    images = page.locator("img").evaluate_all(
        "(items) => items.map(i => ({src:i.getAttribute('src'), loaded:i.complete && i.naturalWidth>0, width:i.naturalWidth, height:i.naturalHeight, alt:i.alt}))"
    )
    if len(images) != 5 or any(not item["loaded"] for item in images):
        raise RuntimeError(label + ": one or more standalone photo files did not load.")
    anchors = page.locator("a[href^='#']").evaluate_all("(items) => items.map(a => a.getAttribute('href'))")
    missing = page.evaluate("(hrefs) => hrefs.filter(h => !document.getElementById(h.slice(1)))", anchors)
    if missing:
        raise RuntimeError(label + ": navigation anchors are missing targets.")
    overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    if overflow:
        raise RuntimeError(label + ": horizontal page overflow detected.")
    return {
        "http_status": response.status,
        "title": page.title(),
        "h1": page.locator("h1").inner_text(),
        "image_count": len(images),
        "images": images,
        "anchor_count": len(anchors),
        "missing_anchor_targets": missing,
        "horizontal_overflow": overflow,
        "viewport_width": page.evaluate("window.innerWidth"),
        "document_width": page.evaluate("document.documentElement.scrollWidth"),
    }

with sync_playwright() as p:
    browser = launch_chromium(p)
    desktop = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
    desktop.on("pageerror", lambda exc: page_errors.append(str(exc)))
    desktop.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    desktop_report = inspect_page(desktop, "desktop")
    desktop.screenshot(path=str(out / "desktop-fullpage.png"), full_page=True)

    mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
    mobile.on("pageerror", lambda exc: page_errors.append(str(exc)))
    mobile_report = inspect_page(mobile, "mobile")
    mobile.screenshot(path=str(out / "mobile-fullpage.png"), full_page=True)
    mobile.locator("details.mobile summary").click()
    menu_open = mobile.locator("details.mobile").evaluate("(el) => el.open")
    mobile_links_visible = mobile.locator(".mobile-links a").first.is_visible()
    if not menu_open or not mobile_links_visible:
        raise RuntimeError("The native mobile navigation menu did not open.")
    mobile.locator("details.mobile summary").click()
    browser.close()

report = {
    "status": "visual_qa_passed",
    "desktop": desktop_report,
    "mobile": mobile_report,
    "mobile_menu_opens": True,
    "page_errors": page_errors,
    "console_errors": console_errors,
    "site_files_modified": False,
    "database_modified": False,
}
if page_errors or console_errors:
    raise RuntimeError("Browser reported runtime errors: " + json.dumps(report, ensure_ascii=True))
(out / "visual-qa.json").write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
print("VISUAL_QA=PASS")
print("DESKTOP_WIDTH=" + str(desktop_report["viewport_width"]))
print("MOBILE_WIDTH=" + str(mobile_report["viewport_width"]))
print("PHOTO_FILES_LOADED=" + str(len(desktop_report["images"])))
print("MOBILE_MENU=PASS")
