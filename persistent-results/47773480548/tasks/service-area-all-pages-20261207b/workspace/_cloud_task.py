from __future__ import annotations
import hashlib, io, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

BASE_URL = "https://prom-skupka.ru"
TARGET = "app/views/content-page.php"
BACKUP_DIR = "storage/backups/city-pages-shared-area-20261207"
BACKUP_NAME = "content-page-before-all-pages.php"
BACKUP = BACKUP_DIR + "/" + BACKUP_NAME
ARTIFACTS = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
ARTIFACTS.mkdir(parents=True, exist_ok=True)
api = SiteFilesApiClient.from_environment()

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def live_sha(path: str) -> str:
    return str(api.hash(path).get("sha256") or "")

original = b""
proposed = b""
updated = False
backup_verified = False
before_sha = ""
new_sha = ""

old_css = """if ($pageKey === 'geography') {
    $extraStylesheet = 'assets/css/homepage-legacy.css';
}"""
new_css = "$extraStylesheet = 'assets/css/homepage-legacy.css';"

old_block = """<?php if ($pageKey === 'geography'): ?>
<div id="legacy-home-content">
  <?php require APP_ROOT . '/views/partials/service-area.php'; ?>
</div>
<?php endif; ?>"""
new_block = """<div id="legacy-home-content">
  <?php require APP_ROOT . '/views/partials/service-area.php'; ?>
</div>"""

try:
    handler = api.handler_capabilities()
    if not api.ping():
        raise RuntimeError("Site Files API preflight failed.")
    capabilities = api.capabilities(refresh=True)
    features = capabilities.get("features", {}) if isinstance(capabilities, dict) else {}
    if not isinstance(features, dict):
        features = {}

    original = api.read_bytes(TARGET)
    before_sha = sha(original)
    if live_sha(TARGET) != before_sha:
        raise RuntimeError("The live content-page.php checksum changed during the read-only read.")

    bom = original.startswith(b"\xef\xbb\xbf")
    source = original.decode("utf-8-sig", "strict")
    eol = "\r\n" if "\r\n" in source else "\n"
    old_css_text = old_css.replace("\n", eol)
    new_css_text = new_css.replace("\n", eol)
    old_block_text = old_block.replace("\n", eol)
    new_block_text = new_block.replace("\n", eol)

    # Enable the shared component stylesheet on every common-renderer page.
    if source.count(old_css_text) == 1:
        source = source.replace(old_css_text, new_css_text, 1)
    elif source.count(new_css_text) == 1:
        pass
    else:
        raise RuntimeError("The exact geography-only stylesheet condition was not found once.")

    # Remove the geography-only guard so every common-renderer page includes the same partial.
    if source.count(old_block_text) == 1:
        source = source.replace(old_block_text, new_block_text, 1)
    elif source.count(new_block_text) == 1:
        pass
    else:
        raise RuntimeError("The exact geography-only service-area include was not found once.")

    if source.count(new_css_text) != 1 or source.count(new_block_text) != 1:
        raise RuntimeError("The common renderer does not contain exactly one global stylesheet and partial include.")

    proposed = (b"\xef\xbb\xbf" if bom else b"") + source.encode("utf-8")
    new_sha = sha(proposed)

    # Check the existing backup directory first. Site Handler intentionally reports
    # a generic protected-path error for hash requests on files that do not exist.
    backup_listing = api.list_dir(BACKUP_DIR, limit=500).get("items", [])
    backup_names = {
        str(item.get("name")) for item in backup_listing if isinstance(item, dict)
    }
    if BACKUP_NAME in backup_names:
        if live_sha(BACKUP) != before_sha:
            raise RuntimeError("The dedicated backup filename already exists with different content.")
    else:
        backup_result = api.upload_file(
            BACKUP, io.BytesIO(original), overwrite=False, create_parents=False
        )
        if backup_result.get("committed") is False:
            raise RuntimeError("Could not save the content-page.php backup.")
    if live_sha(BACKUP) != before_sha:
        raise RuntimeError("The content-page.php backup checksum did not verify.")
    backup_verified = True

    if new_sha != before_sha:
        result = api.upload_file(
            TARGET,
            io.BytesIO(proposed),
            overwrite=True,
            expected_target_sha256=before_sha,
            create_parents=False,
        )
        if live_sha(TARGET) != new_sha:
            raise RuntimeError("The shared content-page.php replacement failed checksum verification.")
        updated = True
        if result.get("committed") is False:
            raise RuntimeError("Site Handler reported that the shared template was not committed.")

    # Verify the shared component on the homepage and every common-renderer route.
    static_routes = [
        "/", "/about/", "/equipment/", "/equipment/compressors/",
        "/equipment/evaporators/", "/equipment/condensers/",
        "/equipment/refrigeration/", "/services/", "/prices/", "/gallery/",
        "/geography/", "/contacts/", "/privacy-policy/",
        "/personal-data-consent/", "/site-owner-info/",
    ]
    browser_report = {
        "static_routes": [],
        "city_pages": {
            "count": 0, "all_http_200": True,
            "all_have_one_component": True, "all_have_76_city_links": True
        },
        "mobile": [],
        "page_hero_routes": [],
    }

    with sync_playwright() as p:
        chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
        if not chrome.is_file():
            chrome = Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
        if not chrome.is_file():
            raise RuntimeError("Google Chrome is unavailable for final browser verification.")

        browser = p.chromium.launch(executable_path=str(chrome), headless=True)
        page = browser.new_page(viewport={"width": 1365, "height": 900})

        # Collect the expected 76 city routes from the visible homepage links.
        home_response = page.goto(BASE_URL + "/", wait_until="domcontentloaded", timeout=45000)
        if home_response is None or home_response.status != 200:
            raise RuntimeError("Homepage did not return HTTP 200.")
        city_paths = page.locator(".service-area .area-city-link").evaluate_all(
            "(links) => links.map(a => a.getAttribute('href')).filter(Boolean)"
        )
        city_paths = list(dict.fromkeys(city_paths))
        if len(city_paths) != 76:
            raise RuntimeError("Homepage must expose exactly 76 city links before the all-pages check.")
        home_state = page.evaluate("""() => ({
            count:document.querySelectorAll('.service-area').length,
            links:document.querySelectorAll('.service-area .area-city-link').length
        })""")
        if home_state["count"] != 1 or home_state["links"] != 76:
            raise RuntimeError("Homepage service-area block is missing or duplicated.")

        # All published non-city routes share one PHP renderer and now must show one block.
        for route in static_routes:
            response = page.goto(BASE_URL + route, wait_until="domcontentloaded", timeout=35000)
            if response is None or response.status != 200:
                raise RuntimeError("Existing route failed HTTP 200: " + route)
            state = page.evaluate("""() => ({
                title:document.title,
                serviceAreaCount:document.querySelectorAll('.service-area').length,
                cityLinks:document.querySelectorAll('.service-area .area-city-link').length,
                pageHeroCount:document.querySelectorAll('.page-hero').length,
                pageHeroImage:document.querySelector('.page-hero')
                    ? getComputedStyle(document.querySelector('.page-hero')).backgroundImage : ''
            })""")
            if state["serviceAreaCount"] != 1 or state["cityLinks"] != 76:
                raise RuntimeError(
                    "The shared service-area component must appear exactly once with 76 links on "
                    + route + "; observed " + json.dumps(state, ensure_ascii=False)
                )
            if state["pageHeroCount"] and "event-6-hero-4k.png" not in state["pageHeroImage"]:
                raise RuntimeError("The homepage-matching page-hero background is missing on " + route)
            browser_report["static_routes"].append({"path": route, "http": response.status, **state})
            if state["pageHeroCount"]:
                browser_report["page_hero_routes"].append(route)

        # Verify the partial and all city links on each of the 76 generated city pages.
        for city_path in city_paths:
            response = page.request.get(BASE_URL + city_path, timeout=30000)
            if response.status != 200:
                browser_report["city_pages"]["all_http_200"] = False
                raise RuntimeError("City page did not return HTTP 200: " + city_path)
            body = response.text()
            component_count = len(re.findall(r'class=["\'][^"\']*\bservice-area\b[^"\']*["\']', body))
            link_count = len(re.findall(r'class=["\'][^"\']*\barea-city-link\b[^"\']*["\']', body))
            if component_count != 1:
                browser_report["city_pages"]["all_have_one_component"] = False
                raise RuntimeError("City page must contain exactly one service-area component: " + city_path)
            if link_count != 76:
                browser_report["city_pages"]["all_have_76_city_links"] = False
                raise RuntimeError("City page does not contain all 76 city links: " + city_path)
            browser_report["city_pages"]["count"] += 1

        # Responsive checks for pages that now inherit the global component and stylesheet.
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        for route in ["/services/", "/privacy-policy/", "/balashiha/"]:
            response = mobile.goto(BASE_URL + route, wait_until="domcontentloaded", timeout=35000)
            if response is None or response.status != 200:
                raise RuntimeError("Mobile route failed HTTP 200: " + route)
            state = mobile.evaluate("""() => ({
                width:innerWidth,
                scrollWidth:document.documentElement.scrollWidth,
                serviceAreaCount:document.querySelectorAll('.service-area').length,
                cityLinks:document.querySelectorAll('.service-area .area-city-link').length
            })""")
            if state["scrollWidth"] > state["width"] or state["serviceAreaCount"] != 1 or state["cityLinks"] != 76:
                raise RuntimeError("Mobile all-pages component check failed on " + route + ": " + json.dumps(state))
            mobile_results = state
            browser_report["mobile"].append({"path": route, "http": response.status, **mobile_results})
        mobile.close()
        browser.close()

    if browser_report["city_pages"]["count"] != 76:
        raise RuntimeError("Not all 76 city pages were checked.")
    if live_sha(TARGET) != new_sha:
        raise RuntimeError("The final shared content renderer checksum changed unexpectedly.")

    report = {
        "status": "service_area_connected_to_all_pages",
        "site": BASE_URL + "/",
        "handler_version": (handler.get("capabilities", {}).get("handler", {}) or {}).get("version"),
        "target": TARGET,
        "backup": BACKUP,
        "backup_sha256": before_sha,
        "original_sha256": before_sha,
        "new_sha256": new_sha,
        "global_include": True,
        "global_homepage_legacy_stylesheet": True,
        "static_route_count": len(static_routes),
        "static_routes": browser_report["static_routes"],
        "city_route_count": browser_report["city_pages"]["count"],
        "city_pages_all_http_200": browser_report["city_pages"]["all_http_200"],
        "city_pages_all_have_one_component": browser_report["city_pages"]["all_have_one_component"],
        "city_pages_all_have_76_links": browser_report["city_pages"]["all_have_76_city_links"],
        "page_hero_routes_checked": browser_report["page_hero_routes"],
        "mobile_checks": browser_report["mobile"],
        "site_files_api_reachable": True,
        "database_modified": False,
        "config_directory_modified": False,
        "credentials_emitted": False,
        "rollback_performed": False,
    }
    (ARTIFACTS / "service-area-all-pages-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("SERVICE_AREA_ALL_PAGES=SUCCESS")
    print(json.dumps(report, ensure_ascii=False, indent=2))

except Exception as exc:
    rollback = {"attempted": False, "restored": False, "errors": []}
    try:
        if updated:
            current = live_sha(TARGET)
            if current == new_sha:
                restored = api.upload_file(
                    TARGET,
                    io.BytesIO(original),
                    overwrite=True,
                    expected_target_sha256=new_sha,
                    create_parents=False,
                )
                rollback["attempted"] = True
                rollback["restored"] = (
                    restored.get("committed") is not False and live_sha(TARGET) == sha(original)
                )
                if not rollback["restored"]:
                    rollback["errors"].append("Restored content-page.php checksum did not verify.")
            elif current == sha(original):
                rollback.update({"attempted": True, "restored": True, "already_original": True})
            else:
                rollback["errors"].append("Live content-page.php changed independently; not overwritten.")
    except Exception as rollback_exc:
        rollback["errors"].append(type(rollback_exc).__name__ + ": " + str(rollback_exc)[:400])

    failure = {
        "status": "failed_rolled_back" if not rollback["errors"] else "failed_rollback_incomplete",
        "error_type": type(exc).__name__,
        "error": str(exc)[:2500],
        "target": TARGET,
        "backup": BACKUP if backup_verified else None,
        "rollback": rollback,
        "database_modified": False,
        "config_directory_modified": False,
        "credentials_emitted": False,
    }
    (ARTIFACTS / "service-area-all-pages-report.json").write_text(
        json.dumps(failure, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("SERVICE_AREA_ALL_PAGES=FAILED")
    print(json.dumps(failure, ensure_ascii=False, indent=2))
    raise
