from __future__ import annotations
import hashlib, io, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient, SiteFileNotFoundError
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)
BASE_INDEX = "95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1"
BASE_UPDATER = "d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b"
BASE_HEADER = "014b45de09a6e2e9dfc5210f15216dd54ea5f6d31ddd8d4c8fd1d1cd6d8f7a9b"
BACKUP = "php-site-preview/storage/backups/root-index-before-migration-20261207.html"

if api.hash("index.html").get("sha256") != BASE_INDEX:
    raise RuntimeError("The live original homepage changed; refusing to stage.")
if api.hash(BACKUP).get("sha256") != BASE_INDEX:
    raise RuntimeError("The saved rollback copy does not match original homepage.")
if api.hash("cloud-agent/updater.php").get("sha256") != BASE_UPDATER:
    raise RuntimeError("Protected Site Handler updater changed.")
if api.hash("app/views/header.php").get("sha256") != "d84b0f8c47f2a58b3e0cd4a340cbe26fd62d09a0fbb997ac109b32f8439c9924":
    raise RuntimeError("Root shared header changed since audit.")
if api.hash("app/views/footer.php").get("sha256") != "bcd02707e19e5afac8278596d004b19de36efc8b738f309c558072514e21e271":
    raise RuntimeError("Root shared footer changed since audit.")
if api.hash("app/config/site.php").get("sha256") != "7c058d336fd0b5390aa078293723a0ec1622a01cc30d8c80d549906ae652c75f":
    raise RuntimeError("Root site config changed since audit.")
root_names = {str(x.get("name")) for x in api.list_dir("", limit=1000).get("items", []) if isinstance(x, dict)}
if "index.php" in root_names or ".htaccess" in root_names:
    raise RuntimeError("Unexpected root PHP activation files appeared; stop and re-inventory.")

with sync_playwright() as p:
    chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
    if not chrome.is_file():
        chrome = Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
    browser = p.chromium.launch(executable_path=str(chrome), headless=True)
    source = browser.new_page(viewport={"width": 1440, "height": 1000})
    response = source.goto("https://prom-skupka.ru/", wait_until="networkidle", timeout=60000)
    if response is None or response.status != 200:
        raise RuntimeError("Original homepage did not return HTTP 200.")
    main_markup = source.locator("main").inner_html()
    source_text = source.locator("main").inner_text()
    headings = source.locator("main h1, main h2, main h3").all_inner_texts()
    section_count = source.locator("main section").count()
    modal_markup = source.locator("#lead-modal-overlay").evaluate("(el) => el.outerHTML")
    script_texts = source.locator("script").evaluate_all("(nodes) => nodes.map(n => n.textContent || '')")
    gallery_script = next((x for x in script_texts if "equipment-gallery" in x and "gallery-lightbox" in x), "")
    lead_script = next((x for x in script_texts if "lead-modal-overlay" in x and "lead-modal-form" in x), "")
    scoped_css = source.evaluate("""
() => {
  const node = Array.from(document.querySelectorAll("head style")).find(x => x.textContent.includes(".hero"));
  if (!node || !node.sheet) throw new Error("Cannot access original homepage stylesheet CSS rules");
  function splitSelectors(input) {
    const parts = [];
    let start = 0, depth = 0, bracket = 0, quote = "", escaped = false;
    for (let i = 0; i < input.length; i++) {
      const c = input[i];
      if (quote) {
        if (escaped) escaped = false;
        else if (c.charCodeAt(0) === 92) escaped = true;
        else if (c === quote) quote = "";
      } else if (c === '"' || c === "'") quote = c;
      else if (c === "(") depth++;
      else if (c === ")") depth = Math.max(0, depth - 1);
      else if (c === "[") bracket++;
      else if (c === "]") bracket = Math.max(0, bracket - 1);
      else if (c === "," && depth === 0 && bracket === 0) {
        parts.push(input.slice(start, i).trim()); start = i + 1;
      }
    }
    parts.push(input.slice(start).trim());
    return parts.filter(Boolean);
  }
  function scopeSelector(selector) {
    const s = selector.trim();
    if (/^html\\s+body(?=$|[\\s.#:[>+~])/i.test(s))
      return s.replace(/^html\\s+body/i, "#legacy-home-content");
    if (/^(?:html|body|:root)(?=$|[\\s.#:[>+~])/i.test(s))
      return s.replace(/^(?:html|body|:root)/i, "#legacy-home-content");
    if (s === "*") return "#legacy-home-content, #legacy-home-content *";
    return "#legacy-home-content " + s;
  }
  function walk(rules) {
    const out = [];
    for (const rule of rules) {
      const css = rule.cssText || "";
      if (rule.type === 1 && rule.selectorText) {
        out.push(splitSelectors(rule.selectorText).map(scopeSelector).join(", ") + "{" + rule.style.cssText + "}");
      } else if (rule.cssRules && /^@(media|supports|container|layer|scope)\\b/i.test(css.trim())) {
        const pos = css.indexOf("{");
        if (pos < 0) out.push(css);
        else out.push(css.slice(0, pos) + "{" + walk(rule.cssRules) + "}");
      } else {
        out.push(css);
      }
    }
    return out.join("\\n");
  }
  return walk(node.sheet.cssRules);
}
""")
    browser.close()

def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()

if not main_markup or len(main_markup) < 50000:
    raise RuntimeError("Extracted homepage main content is unexpectedly short.")
if not scoped_css or len(scoped_css) < 60000:
    raise RuntimeError("Original stylesheet extraction/scoping is incomplete.")
if not gallery_script or not lead_script or not modal_markup:
    raise RuntimeError("Original gallery or request-modal code is missing.")
if section_count != 10 or len(headings) < 30:
    raise RuntimeError("Original homepage structure differs from the verified 10-section baseline.")

preview_header = api.read_bytes("php-site-preview/app/views/header.php").decode("utf-8-sig")
old_title = "<title><?= h($pageTitle) ?> — <?= h($siteConfig['site_name']) ?></title>"
new_title = """<?php $documentTitle = isset($fullPageTitle) ? (string) $fullPageTitle : ($pageTitle . ' — ' . $siteConfig['site_name']); ?>
  <title><?= h($documentTitle) ?></title>"""
if old_title not in preview_header:
    raise RuntimeError("Shared header title template could not be located.")
preview_header = preview_header.replace(old_title, new_title, 1)
extra_link = """<?php if (!empty($extraStylesheet)): ?>
  <link rel="stylesheet" href="<?= h(preview_url((string) $extraStylesheet)) ?>">
  <?php endif; ?>
"""
if "</head>" not in preview_header:
    raise RuntimeError("Shared header closing head tag was not found.")
preview_header = preview_header.replace("</head>", extra_link + "</head>", 1)

content_php = '<div id="legacy-home-content"><div id="legacy-home-main">\n' + main_markup + '\n</div>\n' + modal_markup + '\n</div>\n'
scripts_php = "<script>\n" + gallery_script + "\n</script>\n<script>\n" + lead_script + "\n</script>\n"
entry_php = """<?php
require_once __DIR__ . '/app/bootstrap.php';
$pageTitle = 'Выкуп промышленного холодильного оборудования';
$fullPageTitle = 'Выкуп промышленного холодильного оборудования — prom-skupka';
$pageDescription = 'Купим дорого промышленное холодильное оборудование. Выкуп, оценка, демонтаж, погрузка и вывоз по всей России.';
$activePage = 'home';
$extraStylesheet = 'assets/css/homepage-legacy.css';
require APP_ROOT . '/views/header-home-test.php';
require APP_ROOT . '/views/homepage-legacy-content.php';
require APP_ROOT . '/views/homepage-legacy-scripts.php';
require APP_ROOT . '/views/footer.php';
"""
files = {
 "php-site-preview/app/views/header-home-test.php": preview_header.encode("utf-8"),
 "php-site-preview/app/views/homepage-legacy-content.php": content_php.encode("utf-8"),
 "php-site-preview/app/views/homepage-legacy-scripts.php": scripts_php.encode("utf-8"),
 "php-site-preview/assets/css/homepage-legacy.css": scoped_css.encode("utf-8"),
 "php-site-preview/homepage-integration-test.php": entry_php.encode("utf-8"),
}
uploaded = {}
for path, data in files.items():
    try:
        api.hash(path)
    except SiteFileNotFoundError:
        pass
    else:
        raise RuntimeError("Staging file already exists; refusing overwrite: " + path)
for path, data in files.items():
    result = api.upload_file(path, io.BytesIO(data), overwrite=False, create_parents=False)
    if result.get("committed") is False:
        raise RuntimeError("Staging upload did not commit: " + path)
    uploaded[path] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

qa = {}
with sync_playwright() as p:
    chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
    if not chrome.is_file():
        chrome = Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
    browser = p.chromium.launch(executable_path=str(chrome), headless=True)
    for label, viewport in [("desktop", {"width": 1440, "height": 1000}), ("mobile", {"width": 390, "height": 844})]:
        page = browser.new_page(viewport=viewport)
        bad, errors = [], []
        page.on("response", lambda r: bad.append({"status": r.status, "url": r.url}) if r.status >= 400 else None)
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        response = page.goto("https://prom-skupka.ru/php-site-preview/homepage-integration-test.php", wait_until="networkidle", timeout=60000)
        if response is None or response.status != 200:
            raise RuntimeError(label + " integrated preview did not return HTTP 200.")
        page.wait_for_timeout(400)
        state = page.evaluate("""() => ({
          title: document.title,
          h1: [...document.querySelectorAll("#legacy-home-main h1")].map(x => x.innerText.trim()),
          headings: [...document.querySelectorAll("#legacy-home-main h1,#legacy-home-main h2,#legacy-home-main h3")].map(x => x.innerText.trim()),
          sections: document.querySelectorAll("#legacy-home-main section").length,
          headerCount: document.querySelectorAll("body > header.site-header").length,
          footerCount: document.querySelectorAll("body > footer.site-footer").length,
          mainText: document.querySelector("#legacy-home-main")?.innerText || "",
          width: innerWidth, scrollWidth: document.documentElement.scrollWidth,
          legacyStylesheet: [...document.styleSheets].some(x => (x.href || "").includes("homepage-legacy.css")),
          modal: !!document.querySelector("#lead-modal-overlay"),
          contactDrawer: !!document.querySelector("#contact-drawer")
        })""")
        if norm(state["mainText"]) != norm(source_text):
            raise RuntimeError(label + " integrated main text differs from original main text.")
        if state["sections"] != 10 or len(state["headings"]) < 30:
            raise RuntimeError(label + " did not preserve the full homepage structure.")
        if state["headerCount"] != 1 or state["footerCount"] != 1:
            raise RuntimeError(label + " did not render exactly one shared header and one shared footer.")
        if not state["legacyStylesheet"] or not state["modal"] or not state["contactDrawer"]:
            raise RuntimeError(label + " is missing legacy stylesheet, request modal, or shared contact drawer.")
        if state["scrollWidth"] > state["width"]:
            raise RuntimeError(label + " has horizontal overflow.")
        if bad or errors:
            raise RuntimeError(label + " browser reports resource/console errors: " + json.dumps({"bad": bad, "errors": errors[:10]}))
        if label == "desktop":
            page.locator("[data-open-contact]").first.click()
            page.wait_for_timeout(250)
            state["contactDrawerOpens"] = page.locator("#contact-drawer").is_visible() and page.locator("#contact-drawer").get_attribute("aria-hidden") == "false"
            page.locator("#legacy-home-main a.btn").first.click()
            page.wait_for_timeout(300)
            state["leadModalOpens"] = "is-open" in (page.locator("#lead-modal-overlay").get_attribute("class") or "")
            page.locator("#equipment-gallery .gallery-slide").first.click()
            page.wait_for_timeout(200)
            state["galleryLightboxOpens"] = "is-open" in (page.locator("#gallery-lightbox").get_attribute("class") or "")
        else:
            page.locator("[data-menu-toggle]").click()
            page.wait_for_timeout(200)
            state["mobileMenuOpens"] = page.locator("#mobile-nav").is_visible()
        qa[label] = {"http": response.status, "state": state, "bad_responses": bad, "console_errors": errors}
        page.close()
    browser.close()

for key in ("contactDrawerOpens", "leadModalOpens", "galleryLightboxOpens"):
    if not qa["desktop"]["state"].get(key):
        raise RuntimeError("Desktop interaction failed: " + key)
if not qa["mobile"]["state"].get("mobileMenuOpens"):
    raise RuntimeError("Mobile menu did not open.")

if api.hash("index.html").get("sha256") != BASE_INDEX or api.hash("cloud-agent/updater.php").get("sha256") != BASE_UPDATER:
    raise RuntimeError("Original homepage or protected handler changed during preview staging.")
report = {
 "status": "staged_and_browser_verified",
 "source_homepage_sha256": BASE_INDEX,
 "rollback_copy_sha256": api.hash(BACKUP).get("sha256"),
 "original_main_sections": section_count,
 "original_heading_count": len(headings),
 "original_main_markup_bytes": len(main_markup.encode("utf-8")),
 "original_stylesheet_bytes": len(scoped_css.encode("utf-8")),
 "preserved_scripts": ["original equipment gallery/lightbox", "original lead request modal"],
 "shared_layout": "reused existing PHP header and footer; old homepage CSS is isolated under #legacy-home-content",
 "uploaded_test_files": uploaded,
 "browser_qa": qa,
 "root_index_html_unchanged": True,
 "protected_site_handler_unchanged": True,
 "root_php_activation_performed": False,
 "database_modified": False,
 "credentials_emitted": False
}
(artifacts / "homepage-integration-preview-qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("HOMEPAGE_INTEGRATION_PREVIEW=SUCCESS")
print(json.dumps(report, ensure_ascii=False, indent=2))
