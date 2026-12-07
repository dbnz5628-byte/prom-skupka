from __future__ import annotations
import json, os, re, sys, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()

template_path = "app/views/city-pages/elektrostal.php"
css_path = "assets/css/elektrostal-city.css"
backup_dir = "storage/backups/elektrostal-city-followup-20261207"
backup_template = backup_dir + "/elektrostal.php"
backup_css = backup_dir + "/elektrostal-city.css"

# Read and hash current live files before making any change.
template_hash_before = api.hash(template_path)
css_hash_before = api.hash(css_path)
template = api.read_bytes(template_path).decode("utf-8-sig")
css = api.read_bytes(css_path).decode("utf-8-sig")

# Ensure the target backup directory does not already contain an unrelated backup.
backup_root = api.list_dir("storage/backups", limit=200, cursor=0)
backup_names = {item.get("name") for item in backup_root.get("items", [])}
if backup_dir.split("/")[-1] in backup_names:
    raise RuntimeError("The chosen backup directory already exists; refusing to overwrite it.")

# Back up both existing files and verify their hashes before editing.
api.mkdir(backup_dir, parents=True)
api.copy(template_path, backup_template, create_parents=True)
api.copy(css_path, backup_css, create_parents=True)
backup_template_hash = api.hash(backup_template)
backup_css_hash = api.hash(backup_css)
if backup_template_hash.get("sha256") != template_hash_before.get("sha256"):
    raise RuntimeError("Template backup verification failed; site files were not edited.")
if backup_css_hash.get("sha256") != css_hash_before.get("sha256"):
    raise RuntimeError("CSS backup verification failed; site files were not edited.")

# Add the existing regional cities block after the Elektrostal page content and before scripts/footer.
old_marker = """</div>

<script src="<?= h(preview_url('assets/js/gallery-lightbox.js')) ?>" defer></script>
<?php require APP_ROOT . '/views/footer.php'; ?>"""
new_marker = """</div>

<div id="legacy-home-content">
  <?php require APP_ROOT . '/views/partials/service-area.php'; ?>
</div>

<script src="<?= h(preview_url('assets/js/gallery-lightbox.js')) ?>" defer></script>
<?php require APP_ROOT . '/views/footer.php'; ?>"""
if template.count(old_marker) != 1:
    raise RuntimeError("Could not locate the exact end of the Elektrostal template; refusing a broad replacement.")
if "views/partials/service-area.php" in template:
    raise RuntimeError("The common cities block already appears in the template; refusing to duplicate it.")
template = template.replace(old_marker, new_marker, 1)

# Load the same legacy CSS that styles the shared city directory on standard city pages.
legacy_import = "@import url('/assets/css/homepage-legacy.css');"
if legacy_import not in css:
    css = legacy_import + "\n" + css

# Fix the unexpectedly oversized button and set an explicit icon size.
button_fix = """
/* Compact submit control: explicitly size the inline SVG so its intrinsic 300x150
   dimensions cannot stretch the CSS Grid row or the button itself. */
.electro-city-form .site-quote-submit {
  align-self: start;
  justify-self: stretch;
  width: 100%;
  height: 46px;
  min-height: 46px;
  max-height: 46px;
  padding: 8px 18px;
  box-sizing: border-box;
  line-height: 1.2;
}
.electro-city-form .site-quote-submit svg {
  display: block;
  width: 18px;
  height: 18px;
  flex: 0 0 18px;
}
"""
if "height: 46px;" not in css or ".electro-city-form .site-quote-submit svg" not in css:
    css = css.rstrip() + "\n\n" + button_fix

# Write only the city template and its dedicated stylesheet.
api.write_bytes(template_path, template.encode("utf-8"), create_parents=False)
api.write_bytes(css_path, css.encode("utf-8"), create_parents=False)

# Verify the files and page after write.
result = {
    "backup": {
        "template_sha256": backup_template_hash.get("sha256"),
        "css_sha256": backup_css_hash.get("sha256"),
        "directory": backup_dir,
    },
    "files": {
        "template_sha256": api.hash(template_path).get("sha256"),
        "css_sha256": api.hash(css_path).get("sha256"),
        "template_size": api.stat(template_path).get("size"),
        "css_size": api.stat(css_path).get("size"),
    },
}
edge_candidates = [
    os.environ.get("PROGRAMFILES(X86)", "") + r"\\Microsoft\\Edge\\Application\\msedge.exe",
    os.environ.get("PROGRAMFILES", "") + r"\\Microsoft\\Edge\\Application\\msedge.exe",
    r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    r"C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
]
edge = next((p for p in edge_candidates if p and Path(p).exists()), None)
if not edge:
    raise RuntimeError("The page changes are written and backed up, but Microsoft Edge is unavailable for browser verification.")

base = "https://prom-skupka.ru"
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, executable_path=edge)
    for width in [390, 1440]:
        page = browser.new_page(viewport={"width": width, "height": 1000}, device_scale_factor=1)
        response = page.goto(base + "/elektrostal/", wait_until="networkidle", timeout=60000)
        if response is None or response.status != 200:
            raise RuntimeError(f"Elektrostal page did not return HTTP 200 at viewport {width}.")
        page.wait_for_function("""() => {
            const css = Array.from(document.styleSheets).some(sheet => {
              try { return Array.from(sheet.cssRules).some(rule => rule.cssText.includes('area-cities-panel')); }
              catch (_) { return false; }
            });
            return css || !!document.querySelector('.service-area');
        }""", timeout=15000)
        checks = page.evaluate("""() => {
          const button = document.querySelector('.electro-city-form .site-quote-submit');
          const icon = button && button.querySelector('svg');
          const area = document.querySelector('#legacy-home-content .service-area');
          const footer = document.querySelector('.site-footer');
          const finalCta = document.querySelector('.electro-final-cta');
          const currentCity = area && area.querySelector('a[href="/elektrostal/"]');
          const rect = button ? button.getBoundingClientRect() : null;
          const iconStyle = icon ? getComputedStyle(icon) : null;
          return {
            viewport: window.innerWidth,
            documentWidth: document.documentElement.scrollWidth,
            horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth,
            buttonHeight: rect ? Math.round(rect.height * 100) / 100 : null,
            buttonWidth: rect ? Math.round(rect.width) : null,
            buttonMinHeight: button ? getComputedStyle(button).minHeight : null,
            buttonSvgWidth: iconStyle ? iconStyle.width : null,
            buttonSvgHeight: iconStyle ? iconStyle.height : null,
            cityBlockPresent: !!area,
            cityLinks: area ? area.querySelectorAll('a[href]').length : 0,
            currentCityMarked: !!(currentCity && currentCity.getAttribute('aria-current') === 'page'),
            cityBlockAfterFinalCta: !!(area && finalCta && (finalCta.compareDocumentPosition(area) & Node.DOCUMENT_POSITION_FOLLOWING)),
            cityBlockBeforeFooter: !!(area && footer && (area.compareDocumentPosition(footer) & Node.DOCUMENT_POSITION_FOLLOWING)),
            serviceAreaBackground: area ? getComputedStyle(area).backgroundImage : null,
            equipmentCards: document.querySelectorAll('.electro-equipment-card').length,
            galleryCards: document.querySelectorAll('.electro-gallery-card').length,
            formCity: document.querySelector('.electro-city-form input[name="city"]')?.value || null
          };
        }""")
        result[f"browser_{width}"] = checks
        if checks["buttonHeight"] is None or not 44 <= checks["buttonHeight"] <= 48:
            raise RuntimeError(f"Submit button height is not within the expected 44-48px range at viewport {width}: {checks['buttonHeight']}")
        if checks["buttonSvgWidth"] != "18px" or checks["buttonSvgHeight"] != "18px":
            raise RuntimeError(f"Submit button SVG remains incorrectly sized at viewport {width}.")
        if not checks["cityBlockPresent"] or checks["cityLinks"] != 76:
            raise RuntimeError(f"The shared cities block is missing or has an unexpected number of city links at viewport {width}: {checks['cityLinks']}")
        if not checks["currentCityMarked"] or not checks["cityBlockAfterFinalCta"] or not checks["cityBlockBeforeFooter"]:
            raise RuntimeError(f"The shared city directory is not correctly placed or marked at viewport {width}.")
        if checks["horizontalOverflow"]:
            raise RuntimeError(f"Horizontal overflow detected at viewport {width}.")
        if checks["equipmentCards"] != 6 or checks["galleryCards"] != 8 or checks["formCity"] != "Электросталь":
            raise RuntimeError(f"Other city page sections changed unexpectedly at viewport {width}.")
        page.close()
    browser.close()

result["checks_passed"] = True
result["database_modified"] = False
result["mail_sent"] = False
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "elektrostal-button-and-city-directory-report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
print("TASK_FINISHED")
