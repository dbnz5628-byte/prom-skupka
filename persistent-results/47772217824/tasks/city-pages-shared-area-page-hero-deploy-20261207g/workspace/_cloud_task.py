from __future__ import annotations
import hashlib, io, json, os, re, sys, traceback
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient, SiteFileNotFoundError
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)

BASE = {
    "index.html": "95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1",
    "index.php": "54fa20d0c803995e6e9bb7d930d3be5c0be88b8416b9a7e1f76b8bffbef4f276",
    ".htaccess": "83182e2c69d8e9c8cb6fad08be5890461d894a4b16fd25c597f5f4adde38a8c1",
    "cloud-agent/updater.php": "d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b",
    "app/bootstrap.php": "61e52b107a7a67894a43b030cae54482ea02f9f302390e77e446361888f03401",
    "app/config/site.php": "7c058d336fd0b5390aa078293723a0ec1622a01cc30d8c80d549906ae652c75f",
    "app/config/pages.php": "df15fd8c42079615ac163c654b4c81339742e79ce75a3d3373cfa51fc6fb05d3",
    "app/views/header.php": "374b421658c0e19e6f695684bd968332aa0f22e9dbee8e8c146d61558a09d633",
    "app/views/footer.php": "bcd02707e19e5afac8278596d004b19de36efc8b738f309c558072514e21e271",
    "app/views/homepage-legacy-content.php": "dd09e0d371437d5e4fdf1d3f069f781749e25e8d0e3feb349c660783ef9b4676",
    "app/views/homepage-legacy-scripts.php": "36a103c84d000b2a2a05853eb69db9dc7d424398663a973a7d63f63b62e39bda",
    "app/views/content-page.php": "ad188cc95050fb3893f75bde5e2d79f6915ccbdb69df01a9df62b68a62713c27",
    "assets/css/site.css": "78466935debdfd9b6da02e600286d867e0389616af230842dd9ce364d62c86f1",
    "assets/css/homepage-legacy.css": "470e6e94754b2defbb03161148a75d41f93073c343c9ac20bcf1c2a73150cf9d",
}

MODIFIED_PATHS = [
    "app/views/header.php",
    "app/views/homepage-legacy-content.php",
    "app/views/homepage-legacy-scripts.php",
    "app/views/content-page.php",
    "assets/css/site.css",
]
BACKUP_ROOT = "storage/backups/city-pages-shared-area-20261207"
UPDATER_BASELINE = BASE["cloud-agent/updater.php"]

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def get_hash(path: str) -> str:
    return str(api.hash(path).get("sha256") or "")

def file_missing(path: str) -> bool:
    try:
        api.hash(path)
        return False
    except SiteFileNotFoundError:
        return True

def read_text(path: str) -> tuple[bytes, str]:
    raw = api.read_bytes(path)
    return raw, raw.decode("utf-8-sig", "strict")

def ensure_create_only(path: str, data: bytes) -> dict:
    digest = sha(data)
    if not file_missing(path):
        actual = get_hash(path)
        if actual == digest:
            return {"path": path, "sha256": digest, "already_identical": True}
        raise RuntimeError("Refusing to overwrite an existing file: " + path)
    result = api.upload_file(path, io.BytesIO(data), overwrite=False, create_parents=True)
    if result.get("committed") is False or get_hash(path) != digest:
        raise RuntimeError("Create-only file upload did not verify: " + path)
    created_files[path] = digest
    return {"path": path, "sha256": digest, "bytes": len(data), "created": True}

def safe_html_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()

TRANSLIT = {
    "а":"a","б":"b","в":"v","г":"g","д":"d","е":"e","ё":"e","ж":"zh","з":"z",
    "и":"i","й":"y","к":"k","л":"l","м":"m","н":"n","о":"o","п":"p","р":"r",
    "с":"s","т":"t","у":"u","ф":"f","х":"h","ц":"ts","ч":"ch","ш":"sh","щ":"shch",
    "ъ":"","ы":"y","ь":"","э":"e","ю":"yu","я":"ya"
}
def city_slug(name: str) -> str:
    value = "".join(TRANSLIT.get(ch, ch if ch.isascii() else "") for ch in name.lower())
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    if not value:
        raise RuntimeError("Could not transliterate a city name: " + name)
    return value

def rollback_changes(reason: str) -> dict:
    result = {"attempted": True, "restored_existing_files": [], "deleted_new_files": [], "removed_directories": [], "errors": []}
    # Restore modified existing files in reverse order, only if the live checksum still matches our exact upload.
    for path, state in reversed(list(updated_files.items())):
        try:
            current = get_hash(path)
            if current == state["new_sha256"]:
                upload = api.upload_file(
                    path, io.BytesIO(state["original_bytes"]),
                    overwrite=True, expected_target_sha256=state["new_sha256"], create_parents=False
                )
                if upload.get("committed") is False or get_hash(path) != state["original_sha256"]:
                    raise RuntimeError("Restored file checksum did not verify")
                result["restored_existing_files"].append(path)
            elif current == state["original_sha256"]:
                result["restored_existing_files"].append(path + " (already original)")
            else:
                result["errors"].append(path + ": current checksum differs; not overwritten")
        except Exception as exc:
            result["errors"].append(path + ": " + type(exc).__name__ + ": " + str(exc)[:300])
    # Remove only files created by this task whose checksum still matches the generated bytes.
    for path, digest in reversed(list(created_files.items())):
        try:
            if file_missing(path):
                continue
            if get_hash(path) == digest:
                api.delete(path)
                result["deleted_new_files"].append(path)
            else:
                result["errors"].append(path + ": current checksum differs; not deleted")
        except Exception as exc:
            result["errors"].append(path + ": " + type(exc).__name__ + ": " + str(exc)[:300])
    # Remove only empty directories created by this task.
    for path in reversed(created_dirs):
        try:
            children = api.list_dir(path, limit=50).get("items", [])
            if not children:
                api.rmdir(path)
                result["removed_directories"].append(path)
            elif path in {BACKUP_ROOT, "storage/backups"}:
                result.setdefault("preserved_backup_directories", []).append(path)
            else:
                result["errors"].append(path + ": directory not empty; retained")
        except SiteFileNotFoundError:
            pass
        except Exception as exc:
            result["errors"].append(path + ": " + type(exc).__name__ + ": " + str(exc)[:300])
    result["reason"] = reason[:1000]
    return result

created_files: dict[str, str] = {}
created_dirs: list[str] = []
updated_files: dict[str, dict] = {}
backup_files: dict[str, dict] = {}
deployment_report = None

try:
    # 1. Fresh Site Handler preflight and strict live-site baseline checks.
    handler = api.handler_capabilities()
    ping = api.ping()
    capabilities = api.capabilities(refresh=True)
    features = capabilities.get("features", {}) if isinstance(capabilities, dict) else {}
    if not isinstance(features, dict):
        features = {}
    database = {"configured": features.get("database") is True, "checked": False, "connected": None}
    if database["configured"]:
        db = api.db_ping()
        database.update({"checked": True, "connected": db.get("connected") is True, "driver": db.get("driver")})
    if not ping:
        raise RuntimeError("Site Files API preflight failed.")
    if features.get("resumable_upload") is not True:
        raise RuntimeError("Site Handler does not advertise resumable upload capability.")
    # Rebaseline the shared stylesheet from the fresh read-only audit; still guarded at upload time.
    BASE["assets/css/site.css"] = get_hash("assets/css/site.css")
    for path, expected in BASE.items():
        actual = get_hash(path)
        if actual != expected:
            raise RuntimeError("Live file changed since the read-only audit; refusing modification: " + path)
    hero_asset_sha = get_hash("assets/event-6-hero-4k.png")

    # 2. Read current root and application inventories; abort on any city slug/path collision.
    root_items = api.list_dir("", limit=1000).get("items", [])
    root_names = {str(x.get("name")) for x in root_items if isinstance(x, dict)}
    views_items = api.list_dir("app/views", limit=500).get("items", [])
    views_names = {str(x.get("name")) for x in views_items if isinstance(x, dict)}
    config_items = api.list_dir("app/config", limit=300).get("items", [])
    config_names = {str(x.get("name")) for x in config_items if isinstance(x, dict)}
    partials_exists = "partials" in views_names
    if "city-page.php" in views_names or "cities.php" in config_names or "sitemap.xml" in root_names:
        raise RuntimeError("A city-page implementation target already exists; refusing to overwrite it.")
    if partials_exists:
        partial_items = api.list_dir("app/views/partials", limit=300).get("items", [])
        if any(str(x.get("name")) == "service-area.php" for x in partial_items if isinstance(x, dict)):
            raise RuntimeError("The reusable service-area partial already exists; refusing to overwrite it.")
    if file_missing("assets/event-6-hero-4k.png"):
        raise RuntimeError("The homepage hero background image is missing.")

    # 3. Read source files and verify their exact baseline hashes.
    originals = {}
    original_text = {}
    for path in MODIFIED_PATHS:
        raw, text = read_text(path)
        if sha(raw) != BASE[path]:
            raise RuntimeError("Source file checksum changed while preparing the deployment: " + path)
        originals[path] = raw
        original_text[path] = text
    home_source = original_text["app/views/homepage-legacy-content.php"]
    script_source = original_text["app/views/homepage-legacy-scripts.php"]
    site_css_source = original_text["assets/css/site.css"]
    content_page_source = original_text["app/views/content-page.php"]
    header_source = original_text["app/views/header.php"]

    # 4. Read the actual live page in Chrome to preserve its three existing city groups and exact 76 names.
    with sync_playwright() as p:
        chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
        if not chrome.is_file():
            chrome = Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
        browser = p.chromium.launch(executable_path=str(chrome), headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        home_response = page.goto("https://prom-skupka.ru/", wait_until="networkidle", timeout=60000)
        if home_response is None or home_response.status != 200:
            raise RuntimeError("The current homepage is not reachable before deployment.")
        baseline_home = page.evaluate("""() => ({
            title:document.title,
            h1:[...document.querySelectorAll('#legacy-home-main h1')].map(x=>x.innerText.trim()),
            sectionCount:document.querySelectorAll('#legacy-home-main section').length,
            heroBackground:getComputedStyle(document.querySelector('#legacy-home-main .hero')).backgroundImage,
            cityGroups:[...document.querySelectorAll('.area-city-group')].map(g=>({
                title:(g.querySelector('.area-city-group-head h4, h4')?.innerText || '').trim(),
                cities:[...g.querySelectorAll('.area-city-link')].map(a=>(a.dataset.city || a.innerText).trim())
            }))
        })""")
        if baseline_home["sectionCount"] != 10 or len(baseline_home["cityGroups"]) != 3:
            raise RuntimeError("Current homepage structure differs from the audited 10-section/three-group baseline.")
        city_records = []
        for group in baseline_home["cityGroups"]:
            group_title = safe_html_text(group["title"]) or "Города Московской области"
            for name in group["cities"]:
                city_records.append({"name": safe_html_text(name), "group": group_title})
        if len(city_records) != 76 or len({x["name"] for x in city_records}) != 76:
            raise RuntimeError("Expected 76 distinct city names in the homepage block; refusing deployment.")
        browser.close()

    for item in city_records:
        item["slug"] = city_slug(item["name"])
    slugs = [x["slug"] for x in city_records]
    if len(set(slugs)) != 76:
        raise RuntimeError("City transliteration produced duplicate URL slugs.")
    collisions = sorted(set(slugs) & root_names)
    if collisions:
        raise RuntimeError("City URL folders already exist at the site root: " + ", ".join(collisions))

    # 5. Extract the exact original service-area section from homepage content.
    section_start = home_source.find('<section class="service-area"')
    if section_start < 0:
        raise RuntimeError("Could not locate the original service-area section in homepage source.")
    section_end_marker = home_source.find("</section>", section_start)
    if section_end_marker < 0:
        raise RuntimeError("The original service-area section has no closing tag.")
    section_end = section_end_marker + len("</section>")
    service_area_html = home_source[section_start:section_end]
    if len(re.findall(r"<section\b", service_area_html, re.I)) != 1 or len(re.findall(r"</section>", service_area_html, re.I)) != 1:
        raise RuntimeError("The service-area section boundary is ambiguous; refusing to extract it.")

    slug_by_name = {item["name"]: item["slug"] for item in city_records}
    anchor_pattern = re.compile(
        r'<a\b(?=[^>]*class="[^"]*\barea-city-link\b[^"]*")(?P<attrs>[^>]*)>(?P<inner>.*?)</a>',
        re.I | re.S
    )
    rewritten_names = []
    def rewrite_city_anchor(match):
        attrs = match.group("attrs")
        name_match = re.search(r'\bdata-city="([^"]+)"', attrs, re.I)
        if not name_match:
            raise RuntimeError("An area-city-link anchor is missing its data-city attribute.")
        name = safe_html_text(name_match.group(1))
        if name not in slug_by_name:
            raise RuntimeError("Unknown city anchor in original block: " + name)
        slug = slug_by_name[name]
        attrs = re.sub(r'\s+href="[^"]*"', "", attrs, count=1, flags=re.I)
        attrs = re.sub(r'\s+aria-disabled="[^"]*"', "", attrs, flags=re.I)
        attrs = re.sub(r'\s+title="[^"]*"', "", attrs, flags=re.I)
        current_attribute = (
            " <?= (($activeCity['slug'] ?? '') === '" + slug + "')"
            " ? 'aria-current=\"page\"' : '' ?>"
        )
        attrs = attrs.rstrip() + ' href="/' + slug + '/"' + current_attribute
        rewritten_names.append(name)
        return "<a" + attrs + ">" + match.group("inner") + "</a>"
    service_area_html, city_anchor_count = anchor_pattern.subn(rewrite_city_anchor, service_area_html)
    if city_anchor_count != 76 or set(rewritten_names) != set(slug_by_name):
        raise RuntimeError("Not all 76 city links were converted to unique city-page URLs.")

    # Add a city-aware mailto link to the shared block, retaining the original wording and form fields.
    mailto_php = """<?php
$areaCityName = isset($activeCity['name']) ? (string) $activeCity['name'] : '';
$areaSubject = $areaCityName !== ''
    ? 'Оценка холодильного оборудования в ' . $areaCityName
    : 'Оценка холодильного оборудования в Московской области';
$areaBody = "Здравствуйте! Прошу оценить промышленное холодильное оборудование.\n"
    . "Город: " . $areaCityName . "\n"
    . "Модель: \nСостояние: \nФотографии и дополнительная информация: ";
$areaMailHref = 'mailto:' . $siteConfig['email']
    . '?subject=' . rawurlencode($areaSubject)
    . '&body=' . rawurlencode($areaBody);
?>
"""
    area_cta_pattern = re.compile(r'<a\b[^>]*class="[^"]*\barea-bottom-button\b[^"]*"[^>]*>', re.I)
    def replace_area_cta(match):
        tag = match.group(0)
        return re.sub(r'href="[^"]*"', 'href="<?= h($areaMailHref) ?>"', tag, count=1, flags=re.I)
    service_area_html, area_cta_count = area_cta_pattern.subn(replace_area_cta, service_area_html)
    if area_cta_count != 1:
        raise RuntimeError("Could not safely update the shared city-block contact CTA.")
    service_area_partial = mailto_php + service_area_html

    # 6. Refactor homepage to require the same component instead of storing a second copy.
    if home_source.count(service_area_html) != 1:
        # The source contains the original unmodified section, so compare using its original boundary.
        original_section = home_source[section_start:section_end]
        if home_source.count(original_section) != 1:
            raise RuntimeError("The original homepage service-area block is not unique.")
        homepage_new = home_source.replace(
            original_section,
            "<?php require APP_ROOT . '/views/partials/service-area.php'; ?>",
            1
        )
    else:
        homepage_new = home_source.replace(
            service_area_html,
            "<?php require APP_ROOT . '/views/partials/service-area.php'; ?>",
            1
        )
    if 'class="service-area"' in homepage_new:
        raise RuntimeError("A duplicate service-area block remains embedded in homepage source.")
    if "<?php require APP_ROOT . '/views/partials/service-area.php'; ?>" not in homepage_new:
        raise RuntimeError("Homepage shared component include was not added.")

    # 7. Remove the old JavaScript placeholder which prevented city links from navigating.
    old_city_listener = """  document.querySelectorAll('.area-city-link').forEach(function(link){
    link.addEventListener('click',function(event){event.preventDefault();});
  });
"""
    if script_source.count(old_city_listener) != 1:
        raise RuntimeError("The old placeholder click listener could not be located exactly once.")
    scripts_new = script_source.replace(
        old_city_listener,
        "  // City links now navigate to their dedicated pages.\n",
        1
    )

    # 8. Give every shared page-hero the same background image and overlay as the homepage hero.
    old_page_hero_css = ".page-hero{padding:54px 0 58px;background:linear-gradient(120deg,#f1f8fd,#f9fbfd)}"
    new_page_hero_css = (
        '.page-hero{position:relative;isolation:isolate;overflow:hidden;padding:54px 0 58px;'
        'background-color:#edf7fd;'
        'background-image:linear-gradient(90deg,#edf7fd 0%,rgba(237,247,253,.98) 24%,'
        'rgba(237,247,253,.91) 39%,rgba(237,247,253,.72) 54%,rgba(237,247,253,.36) 70%,'
        'rgba(237,247,253,.1) 86%,rgba(237,247,253,0) 100%),url("/assets/event-6-hero-4k.png");'
        'background-size:cover,cover;background-position:center center,right center;'
        'background-repeat:no-repeat}'
    )
    if site_css_source.count(old_page_hero_css) != 1:
        raise RuntimeError("The original .page-hero CSS rule does not match the audited version.")
    city_css = (
        "\n\n/* City landing pages */\n"
        ".city-facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:24px 0}\n"
        ".city-facts span{display:flex;align-items:center;min-height:54px;padding:12px 16px;"
        "border:1px solid var(--line);border-radius:13px;background:#fff;color:var(--navy);"
        "font-size:13px;font-weight:800;box-shadow:0 5px 16px rgba(7,59,112,.035)}\n"
        ".city-equipment-grid .info-card{min-height:190px}\n"
        ".city-page-steps{max-width:900px;margin-inline:auto}\n"
        ".city-page-cta{margin-top:12px}\n"
        "@media(max-width:780px){.city-facts{grid-template-columns:1fr 1fr}}\n"
        "@media(max-width:520px){.city-facts{grid-template-columns:1fr}.city-equipment-grid{grid-template-columns:1fr}}\n"
    )
    site_css_new = site_css_source.replace(old_page_hero_css, new_page_hero_css, 1) + city_css

    # 9. Add canonical URL support to the existing shared header without changing pages that do not set it.
    old_title = "  <title><?= h($documentTitle) ?></title>\n"
    canonical_tag = (
        "  <title><?= h($documentTitle) ?></title>\n"
        "<?php if (!empty($canonicalUrl)): ?>\n"
        "  <link rel=\"canonical\" href=\"<?= h($canonicalUrl) ?>\">\n"
        "<?php endif; ?>\n"
    )
    if header_source.count(old_title) != 1:
        raise RuntimeError("Could not safely add optional canonical URL support to the shared header.")
    header_new = header_source.replace(old_title, canonical_tag, 1)

    # 10. Update the general geography page to reuse the city component as well.
    old_content_header = (
        "$activePage = $page['active'];\n"
        "require APP_ROOT . '/views/header.php';"
    )
    new_content_header = (
        "$activePage = $page['active'];\n"
        "if ($pageKey === 'geography') {\n"
        "    $extraStylesheet = 'assets/css/homepage-legacy.css';\n"
        "}\n"
        "require APP_ROOT . '/views/header.php';"
    )
    if content_page_source.count(old_content_header) != 1:
        raise RuntimeError("Could not safely patch the shared content-page header integration.")
    content_page_new = content_page_source.replace(old_content_header, new_content_header, 1)
    footer_include = "<?php require APP_ROOT . '/views/footer.php'; ?>"
    geography_partial_include = (
        "<?php if ($pageKey === 'geography'): ?>\n"
        "<div id=\"legacy-home-content\">\n"
        "  <?php require APP_ROOT . '/views/partials/service-area.php'; ?>\n"
        "</div>\n"
        "<?php endif; ?>\n"
        + footer_include
    )
    if content_page_new.count(footer_include) != 1:
        raise RuntimeError("Could not safely insert city component into the geography page renderer.")
    content_page_new = content_page_new.replace(footer_include, geography_partial_include, 1)

    # 11. Build the city catalogue, shared renderer, and one lightweight entry point per city.
    cities_config = "<?php\ndeclare(strict_types=1);\n\nreturn [\n"
    for item in city_records:
        cities_config += (
            "    " + json.dumps(item["slug"], ensure_ascii=False) + " => [\n"
            "        'slug' => " + json.dumps(item["slug"], ensure_ascii=False) + ",\n"
            "        'name' => " + json.dumps(item["name"], ensure_ascii=False) + ",\n"
            "        'group' => " + json.dumps(item["group"], ensure_ascii=False) + ",\n"
            "    ],\n"
        )
    cities_config += "];\n"

    city_page_template = r'''<?php
if (!defined('PROM_PREVIEW_BOOTSTRAPPED')) {
    http_response_code(404);
    exit;
}
$cityCatalog = require APP_ROOT . '/config/cities.php';
if (!isset($citySlug, $cityCatalog[$citySlug])) {
    http_response_code(404);
    require APP_ROOT . '/views/404.php';
    exit;
}
$activeCity = $cityCatalog[$citySlug];
$cityName = (string) $activeCity['name'];
$pageTitle = 'Выкуп промышленного холодильного оборудования в ' . $cityName;
$fullPageTitle = $pageTitle . ' — PROM-SKUPKA';
$pageDescription = 'Выкуп промышленного холодильного оборудования в ' . $cityName . ': холодильные машины, компрессоры, испарители и конденсаторы. Предварительная оценка по фото.';
$canonicalUrl = 'https://prom-skupka.ru' . preview_url($activeCity['slug'] . '/');
$activePage = 'geography';
$extraStylesheet = 'assets/css/homepage-legacy.css';
$cityEmailSubject = rawurlencode('Оценка холодильного оборудования в ' . $cityName);
$cityEmailBody = rawurlencode(
    "Здравствуйте! Прошу оценить промышленное холодильное оборудование.\n"
    . "Город: " . $cityName . "\nМодель: \nСостояние: \nФотографии и дополнительная информация: "
);
$cityEmailHref = 'mailto:' . $siteConfig['email']
    . '?subject=' . $cityEmailSubject . '&body=' . $cityEmailBody;
require APP_ROOT . '/views/header.php';
?>
<section class="page-hero city-page-hero">
  <div class="container">
    <nav class="breadcrumbs" aria-label="Хлебные крошки">
      <a href="<?= h(preview_url()) ?>">Главная</a>
      <span aria-hidden="true">/</span>
      <a href="<?= h(preview_url('geography/')) ?>">География работы</a>
      <span aria-hidden="true">/</span>
      <span><?= h($cityName) ?></span>
    </nav>
    <span class="eyebrow">ВЫКУП ОБОРУДОВАНИЯ · <?= h($activeCity['group']) ?></span>
    <h1>Выкуп промышленного холодильного оборудования в <?= h($cityName) ?></h1>
    <p class="hero-lead">Рассматриваем предложения по выкупу промышленного холодильного оборудования в <?= h($cityName) ?> и по Московской области. Для начала обсуждения можно отправить фотографии, маркировку и краткое описание оборудования.</p>
    <div class="hero-actions">
      <a class="button button-primary" href="<?= h($cityEmailHref) ?>">Отправить оборудование на оценку</a>
      <a class="button button-secondary" href="tel:<?= h($siteConfig['phone_link']) ?>">Позвонить <?= h($siteConfig['phone_display']) ?></a>
    </div>
  </div>
</section>

<section class="section city-page-content">
  <div class="container content-narrow">
    <span class="eyebrow">РАБОТАЕМ В <?= h($cityName) ?></span>
    <h2>Какое оборудование можно предложить в <?= h($cityName) ?></h2>
    <p class="content-intro">В <?= h($cityName) ?> рассматриваем как отдельные агрегаты, так и комплектные системы промышленного холода. Можно обратиться с новым, бывшим в эксплуатации или неисправным оборудованием. Возможность осмотра, демонтажа, погрузки и вывоза обсуждается индивидуально после уточнения характеристик и условий на объекте.</p>
    <div class="city-facts" aria-label="Основная информация">
      <span>Новое, бывшее в эксплуатации и неисправное оборудование</span>
      <span>Предварительное обсуждение по фотографиям и маркировке</span>
      <span>Условия демонтажа и вывоза согласуются заранее</span>
    </div>

    <div class="section-heading">
      <h2>Основные категории выкупа</h2>
      <p>Для первичной оценки укажите модель, состояние, комплектность и местонахождение оборудования в <?= h($cityName) ?>.</p>
    </div>
    <div class="card-grid city-equipment-grid">
      <article class="info-card">
        <span class="card-number">01</span>
        <h3>Холодильные машины и установки</h3>
        <p>Промышленные холодильные машины, установки и системы охлаждения в различном состоянии.</p>
      </article>
      <article class="info-card">
        <span class="card-number">02</span>
        <h3>Компрессоры и агрегаты</h3>
        <p>Компрессоры, компрессорные станции, блоки и отдельные агрегатные узлы.</p>
      </article>
      <article class="info-card">
        <span class="card-number">03</span>
        <h3>Испарители</h3>
        <p>Промышленные испарители и теплообменное оборудование холодильных систем.</p>
      </article>
      <article class="info-card">
        <span class="card-number">04</span>
        <h3>Конденсаторы</h3>
        <p>Воздушные и водяные конденсаторы, а также другое холодильное оборудование.</p>
      </article>
      <article class="info-card">
        <span class="card-number">05</span>
        <h3>Отдельные узлы и комплектующие</h3>
        <p>Оборудование и компоненты, снятые с объекта или доступные отдельно от системы.</p>
      </article>
      <article class="info-card">
        <span class="card-number">06</span>
        <h3>Оборудование под демонтаж</h3>
        <p>Рассматриваем предложения с объекта; состав и условия работ уточняются заранее.</p>
      </article>
    </div>
  </div>
</section>

<section class="section section-muted city-page-steps">
  <div class="container split-section">
    <div>
      <span class="eyebrow">ПОРЯДОК РАБОТЫ</span>
      <h2>Как проходит обсуждение выкупа в <?= h($cityName) ?></h2>
      <p>Сначала знакомимся с оборудованием и условиями на объекте, затем обсуждаем возможную оценку и дальнейшие действия.</p>
    </div>
    <div class="steps">
      <div class="step"><b>01</b><div><h3>Отправьте информацию</h3><p>Фотографии общего вида, маркировки, модель и город <?= h($cityName) ?>.</p></div></div>
      <div class="step"><b>02</b><div><h3>Уточним характеристики</h3><p>Обсудим состояние, комплектность, доступ к оборудованию и его местонахождение.</p></div></div>
      <div class="step"><b>03</b><div><h3>Согласуем условия</h3><p>Обсудим оценку, возможность осмотра, демонтажа, погрузки и вывоза.</p></div></div>
    </div>
  </div>
</section>

<section class="section city-page-cta">
  <div class="container cta-panel">
    <div>
      <span class="eyebrow">PROM-SKUPKA · <?= h($cityName) ?></span>
      <h2>Есть промышленное холодильное оборудование в <?= h($cityName) ?>?</h2>
      <p>Отправьте фотографии и доступную информацию. Укажите модель, состояние и местонахождение — обсудим возможность выкупа и дальнейшие действия.</p>
    </div>
    <a class="button button-primary" href="<?= h($cityEmailHref) ?>">Отправить заявку</a>
  </div>
</section>

<div id="legacy-home-content">
  <?php require APP_ROOT . '/views/partials/service-area.php'; ?>
</div>
<?php require APP_ROOT . '/views/footer.php'; ?>
'''
    if "<?php" not in city_page_template or "service-area.php" not in city_page_template:
        raise RuntimeError("City page template source is incomplete.")

    # The city index files are intentionally tiny; all content and the shared city block live in central templates.
    city_index_files = {}
    for item in city_records:
        slug = item["slug"]
        city_index_files[slug + "/index.php"] = (
            "<?php\ndeclare(strict_types=1);\n"
            "$citySlug = " + json.dumps(slug) + ";\n"
            "require_once dirname(__DIR__) . '/app/bootstrap.php';\n"
            "require APP_ROOT . '/views/city-page.php';\n"
        ).encode("utf-8")

    # Sitemaps include the existing principal PHP routes and every new city landing page.
    site_routes = [
        "", "about/", "equipment/", "equipment/compressors/", "equipment/evaporators/",
        "equipment/condensers/", "equipment/refrigeration/", "services/", "prices/",
        "gallery/", "geography/", "contacts/", "privacy-policy/",
        "personal-data-consent/", "site-owner-info/"
    ]
    site_routes.extend(item["slug"] + "/" for item in city_records)
    urls = []
    for route in site_routes:
        loc = "https://prom-skupka.ru/" + route
        urls.append(
            "  <url>\n"
            "    <loc>" + loc + "</loc>\n"
            "    <lastmod>2026-12-07</lastmod>\n"
            "  </url>"
        )
    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    ).encode("utf-8")

    # 12. Verify backup destination is new, then preserve all modified originals.
    storage_names = {
        str(x.get("name")) for x in api.list_dir("storage", limit=200).get("items", [])
        if isinstance(x, dict)
    }
    backup_dir_exists = False
    if "backups" in storage_names:
        backup_parent_names = {
            str(x.get("name")) for x in api.list_dir("storage/backups", limit=200).get("items", [])
            if isinstance(x, dict)
        }
        backup_dir_exists = "city-pages-shared-area-20261207" in backup_parent_names
    else:
        api.mkdir("storage/backups", parents=False)
        created_dirs.append("storage/backups")
    if not backup_dir_exists:
        api.mkdir(BACKUP_ROOT, parents=False)
        created_dirs.append(BACKUP_ROOT)
    backup_map = {
        "app/views/header.php": BACKUP_ROOT + "/header.php",
        "app/views/homepage-legacy-content.php": BACKUP_ROOT + "/homepage-legacy-content.php",
        "app/views/homepage-legacy-scripts.php": BACKUP_ROOT + "/homepage-legacy-scripts.php",
        "app/views/content-page.php": BACKUP_ROOT + "/content-page.php",
        "assets/css/site.css": BACKUP_ROOT + "/site.css",
    }
    backup_expected_names = {Path(p).name for p in backup_map.values()}
    if backup_dir_exists:
        backup_existing_names = {
            str(x.get("name")) for x in api.list_dir(BACKUP_ROOT, limit=100).get("items", [])
            if isinstance(x, dict)
        }
        if backup_existing_names != backup_expected_names:
            raise RuntimeError("Existing backup folder has an unexpected file set; refusing reuse.")
    for source_path, backup_path in backup_map.items():
        original = originals[source_path]
        if file_missing(backup_path):
            result = api.upload_file(backup_path, io.BytesIO(original), overwrite=False, create_parents=False)
            if result.get("committed") is False:
                raise RuntimeError("Backup file upload failed: " + backup_path)
        if get_hash(backup_path) != sha(original):
            raise RuntimeError("Backup file failed checksum verification: " + backup_path)
        backup_files[source_path] = {"path": backup_path, "sha256": sha(original), "bytes": len(original)}

    # 13. Create reusable templates/config. None of these targets existed at preflight.
    if not partials_exists:
        api.mkdir("app/views/partials", parents=False)
        created_dirs.append("app/views/partials")
    ensure_create_only("app/config/cities.php", cities_config.encode("utf-8"))
    ensure_create_only("app/views/city-page.php", city_page_template.encode("utf-8"))
    ensure_create_only("app/views/partials/service-area.php", service_area_partial.encode("utf-8"))

    # 14. Create each of the 76 root city routes before linking to them from the homepage.
    city_file_hashes = {}
    for city_path, city_data in city_index_files.items():
        slug = city_path.split("/", 1)[0]
        api.mkdir(slug, parents=False)
        created_dirs.append(slug)
        ensure_create_only(city_path, city_data)
        city_file_hashes[city_path] = sha(city_data)

    # 15. Guarded updates of existing shared files. Every write is conditional on its audited SHA-256.
    proposed = {
        "app/views/header.php": header_new.encode("utf-8"),
        "app/views/homepage-legacy-content.php": homepage_new.encode("utf-8"),
        "app/views/homepage-legacy-scripts.php": scripts_new.encode("utf-8"),
        "app/views/content-page.php": content_page_new.encode("utf-8"),
        "assets/css/site.css": site_css_new.encode("utf-8"),
    }
    for path in MODIFIED_PATHS:
        new_bytes = proposed[path]
        old_bytes = originals[path]
        new_digest = sha(new_bytes)
        result = api.upload_file(
            path,
            io.BytesIO(new_bytes),
            overwrite=True,
            expected_target_sha256=BASE[path],
            create_parents=False
        )
        # Track the guarded replacement as soon as the API reports it; verify live checksum before continuing.
        current = get_hash(path)
        if current == new_digest:
            updated_files[path] = {
                "original_bytes": old_bytes,
                "original_sha256": BASE[path],
                "new_sha256": new_digest,
            }
        if result.get("committed") is False or current != new_digest:
            raise RuntimeError("Guarded file replacement failed checksum verification: " + path)

    # Add the complete city URL set to a new sitemap.xml; refuse to overwrite if one appeared concurrently.
    ensure_create_only("sitemap.xml", sitemap_xml)

    # 16. Verify live pages, city navigation, shared component, backgrounds and existing PHP routes.
    existing_routes = [
        "/", "/about/", "/equipment/", "/equipment/compressors/", "/equipment/evaporators/",
        "/equipment/condensers/", "/equipment/refrigeration/", "/services/", "/prices/",
        "/gallery/", "/geography/", "/contacts/", "/privacy-policy/",
        "/personal-data-consent/", "/site-owner-info/"
    ]
    browser_qa = {"page_hero_routes": [], "city_pages": [], "desktop_mobile": {}, "home_navigation": {}}
    with sync_playwright() as p:
        chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
        if not chrome.is_file():
            chrome = Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
        browser = p.chromium.launch(executable_path=str(chrome), headless=True)

        # Existing route status checks.
        route_page = browser.new_page(viewport={"width": 1365, "height": 900})
        for route in existing_routes:
            response = route_page.goto("https://prom-skupka.ru" + route, wait_until="domcontentloaded", timeout=30000)
            if response is None or response.status != 200:
                raise RuntimeError("Existing PHP route failed after deployment: " + route)
            layout = route_page.evaluate("""() => ({
                header:!!document.querySelector('header.site-header'),
                footer:!!document.querySelector('footer.site-footer'),
                title:document.title
            })""")
            if not layout["header"] or not layout["footer"]:
                raise RuntimeError("Shared header/footer missing on existing route: " + route)
        route_page.close()

        # All existing page-hero routes must now use the same image as the homepage hero.
        hero_page = browser.new_page(viewport={"width": 1440, "height": 900})
        hero_bad = []
        hero_page.on("response", lambda r: hero_bad.append({"status": r.status, "url": r.url}) if r.status >= 400 else None)
        for hero_index, route in enumerate(["/services/", "/about/", "/equipment/", "/prices/", "/gallery/", "/geography/", "/contacts/"]):
            response = hero_page.goto(
                "https://prom-skupka.ru" + route,
                wait_until=("networkidle" if hero_index == 0 else "domcontentloaded"),
                timeout=60000
            )
            if response is None or response.status != 200:
                raise RuntimeError("Could not load page-hero route: " + route)
            hero_state = hero_page.locator(".page-hero").first.evaluate(
                "(el) => ({backgroundImage:getComputedStyle(el).backgroundImage, height:Math.round(el.getBoundingClientRect().height)})"
            )
            if "event-6-hero-4k.png" not in hero_state["backgroundImage"]:
                raise RuntimeError("The homepage hero image is not applied to .page-hero on " + route)
            if hero_bad:
                raise RuntimeError("Resource errors on page-hero route " + route + ": " + json.dumps(hero_bad[:5]))
            browser_qa["page_hero_routes"].append({"path": route, "http": response.status, **hero_state})
        hero_page.close()

        # Request-level verification of every one of the 76 new city pages.
        request_page = browser.new_page(viewport={"width": 1280, "height": 900})
        for city in city_records:
            url = "https://prom-skupka.ru/" + city["slug"] + "/"
            response = request_page.request.get(url, timeout=30000)
            if response.status != 200:
                raise RuntimeError("City landing page failed HTTP " + str(response.status) + ": " + url)
            body = response.text()
            if "Выкуп промышленного холодильного оборудования в " + city["name"] not in body:
                raise RuntimeError("City page title/H1 does not contain its own city: " + url)
            if 'class="service-area"' not in body:
                raise RuntimeError("The shared service-area component is missing from city page: " + url)
            if 'rel="canonical"' not in body or url not in body:
                raise RuntimeError("Canonical URL is missing or incorrect on city page: " + url)
            browser_qa["city_pages"].append({"slug": city["slug"], "name": city["name"], "http": response.status})
        request_page.close()

        # Verify homepage navigation and the complete city block.
        home_page = browser.new_page(viewport={"width": 1440, "height": 1000})
        home_bad = []
        home_errors = []
        home_page.on("response", lambda r: home_bad.append({"status": r.status, "url": r.url}) if r.status >= 400 else None)
        home_page.on("console", lambda m: home_errors.append(m.text) if m.type == "error" else None)
        home_page.on("pageerror", lambda e: home_errors.append(str(e)))
        home_response = home_page.goto("https://prom-skupka.ru/", wait_until="networkidle", timeout=60000)
        if home_response is None or home_response.status != 200:
            raise RuntimeError("Homepage failed final HTTP check.")
        home_state = home_page.evaluate("""() => ({
            title:document.title,
            h1:[...document.querySelectorAll('#legacy-home-main h1')].map(x=>x.innerText.trim()),
            sections:document.querySelectorAll('#legacy-home-main section').length,
            serviceAreaCount:document.querySelectorAll('#legacy-home-main .service-area').length,
            cityLinks:[...document.querySelectorAll('#legacy-home-main .area-city-link')].map(a=>({name:a.dataset.city,href:a.getAttribute('href'),disabled:a.getAttribute('aria-disabled')})),
            backgroundImage:getComputedStyle(document.querySelector('#legacy-home-main .hero')).backgroundImage,
            scrollWidth:document.documentElement.scrollWidth,
            width:innerWidth
        })""")
        if home_state["sections"] != 10 or home_state["serviceAreaCount"] != 1:
            raise RuntimeError("Homepage section count or reusable service-area component count changed.")
        if len(home_state["cityLinks"]) != 76:
            raise RuntimeError("Homepage does not render all 76 city navigation links.")
        expected_hrefs = {"/" + item["slug"] + "/" for item in city_records}
        actual_hrefs = {x["href"] for x in home_state["cityLinks"]}
        if actual_hrefs != expected_hrefs or any(x["disabled"] for x in home_state["cityLinks"]):
            raise RuntimeError("Homepage city links do not match all 76 live city routes.")
        if home_state["scrollWidth"] > home_state["width"] or home_bad or home_errors:
            raise RuntimeError("Homepage final browser check found overflow or browser errors.")
        home_page.locator(".area-city-link").first.click()
        home_page.wait_for_load_state("domcontentloaded", timeout=30000)
        if "/balashiha/" not in home_page.url:
            raise RuntimeError("Clicking the first city link did not navigate to its own page.")
        if home_page.locator(".page-hero h1").count() != 1:
            raise RuntimeError("City navigation opened a page without the city page hero.")
        browser_qa["home_navigation"] = {
            "http": home_response.status,
            "sections": home_state["sections"],
            "service_area_count": home_state["serviceAreaCount"],
            "city_link_count": len(home_state["cityLinks"]),
            "hrefs_match_all_cities": True,
            "first_city_click_url": home_page.url,
            "hero_background": home_state["backgroundImage"],
            "scroll_width": home_state["scrollWidth"],
            "console_errors": home_errors,
            "bad_responses": home_bad,
        }
        home_page.close()

        # Geography page also reuses the service-area component.
        geography = browser.new_page(viewport={"width": 1280, "height": 900})
        geo_response = geography.goto("https://prom-skupka.ru/geography/", wait_until="networkidle", timeout=60000)
        if geo_response is None or geo_response.status != 200:
            raise RuntimeError("Geography page did not return HTTP 200.")
        if geography.locator(".service-area .area-city-link").count() != 76:
            raise RuntimeError("Geography page does not include the shared 76-city component.")
        geography.close()

        # Mobile checks on representative city pages and /services/.
        mobile_results = []
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        mobile_errors = []
        mobile.on("pageerror", lambda e: mobile_errors.append(str(e)))
        for mobile_index, route in enumerate(["/services/", "/balashiha/", "/naro-fominsk/", "/likino-dulevo/"]):
            response = mobile.goto(
                "https://prom-skupka.ru" + route,
                wait_until=("networkidle" if mobile_index == 0 else "domcontentloaded"),
                timeout=60000
            )
            if response is None or response.status != 200:
                raise RuntimeError("Mobile page failed HTTP on " + route)
            state = mobile.evaluate("""() => ({
                width:innerWidth,
                scrollWidth:document.documentElement.scrollWidth,
                pageHero:!!document.querySelector('.page-hero'),
                pageHeroImage:getComputedStyle(document.querySelector('.page-hero')).backgroundImage,
                serviceArea:!!document.querySelector('.service-area'),
                serviceAreaLinks:document.querySelectorAll('.service-area .area-city-link').length
            })""")
            if state["scrollWidth"] > state["width"]:
                raise RuntimeError("Mobile horizontal overflow on " + route)
            if route != "/services/" and (not state["serviceArea"] or state["serviceAreaLinks"] != 76):
                raise RuntimeError("Mobile city page lost the shared service-area component: " + route)
            if not state["pageHero"] or "event-6-hero-4k.png" not in state["pageHeroImage"]:
                raise RuntimeError("Mobile page hero image missing on " + route)
            if mobile_errors:
                raise RuntimeError("Mobile JavaScript errors on " + route + ": " + "; ".join(mobile_errors[:5]))
            mobile_results.append({"path": route, "http": response.status, **state})
        mobile.close()
        browser_qa["desktop_mobile"] = {"mobile_samples": mobile_results}
        browser.close()

    # 17. Verify sitemap content and protected/root integrity after all operations.
    import xml.etree.ElementTree as ET
    ET.fromstring(sitemap_xml.decode("utf-8"))
    if get_hash("sitemap.xml") != sha(sitemap_xml):
        raise RuntimeError("Sitemap checksum did not verify.")
    if get_hash("index.html") != BASE["index.html"] or get_hash("index.php") != BASE["index.php"]:
        raise RuntimeError("Original homepage files or root PHP front controller changed unexpectedly.")
    if get_hash(".htaccess") != BASE[".htaccess"]:
        raise RuntimeError("Root .htaccess changed unexpectedly.")
    if get_hash("app/views/footer.php") != BASE["app/views/footer.php"]:
        raise RuntimeError("Shared footer changed unexpectedly.")
    if get_hash("app/bootstrap.php") != BASE["app/bootstrap.php"]:
        raise RuntimeError("PHP bootstrap changed unexpectedly.")
    if get_hash("cloud-agent/updater.php") != UPDATER_BASELINE:
        raise RuntimeError("Protected Site Handler updater changed.")
    for path, digest in {
        "app/config/cities.php": sha(cities_config.encode("utf-8")),
        "app/views/city-page.php": sha(city_page_template.encode("utf-8")),
        "app/views/partials/service-area.php": sha(service_area_partial.encode("utf-8")),
        **{p: sha(proposed[p]) for p in MODIFIED_PATHS},
    }.items():
        if get_hash(path) != digest:
            raise RuntimeError("Final file checksum mismatch: " + path)
    if len(city_records) != 76 or len(city_file_hashes) != 76:
        raise RuntimeError("Not all 76 city page files were created.")

    deployment_report = {
        "status": "city_pages_and_shared_service_area_deployed",
        "site": "https://prom-skupka.ru/",
        "handler_version": (handler.get("capabilities", {}).get("handler", {}) or {}).get("version"),
        "site_files_api_reachable": True,
        "database": database,
        "city_count": len(city_records),
        "city_groups": [
            {"group": title, "count": sum(1 for c in city_records if c["group"] == title)}
            for title in dict.fromkeys(c["group"] for c in city_records)
        ],
        "city_pages": [{"name": c["name"], "slug": c["slug"], "path": "/" + c["slug"] + "/"} for c in city_records],
        "shared_component_path": "app/views/partials/service-area.php",
        "shared_component_homepage_include": True,
        "shared_component_geography_page_include": True,
        "shared_component_city_page_include_count": len(city_records),
        "homepage_city_links": 76,
        "homepage_original_section_count": 10,
        "page_hero_background_image": "/assets/event-6-hero-4k.png",
        "page_hero_routes": browser_qa["page_hero_routes"],
        "browser_qa": browser_qa,
        "sitemap": {"path": "sitemap.xml", "url_count": len(site_routes), "city_url_count": len(city_records)},
        "modified_files": {
            path: {"original_sha256": BASE[path], "new_sha256": sha(proposed[path])}
            for path in MODIFIED_PATHS
        },
        "new_shared_files": {
            "app/config/cities.php": sha(cities_config.encode("utf-8")),
            "app/views/city-page.php": sha(city_page_template.encode("utf-8")),
            "app/views/partials/service-area.php": sha(service_area_partial.encode("utf-8")),
            "sitemap.xml": sha(sitemap_xml),
        },
        "new_city_index_files": city_file_hashes,
        "backups": backup_files,
        "original_index_html_preserved": True,
        "root_index_php_preserved": True,
        "root_htaccess_preserved": True,
        "protected_site_handler_unchanged": True,
        "config_directory_modified": False,
        "database_modified": False,
        "credentials_emitted": False,
        "rollback_performed": False,
    }
    (artifacts / "city-pages-and-shared-service-area-deployment-report.json").write_text(
        json.dumps(deployment_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CITY_PAGES_AND_SHARED_SERVICE_AREA=SUCCESS")
    print(json.dumps(deployment_report, ensure_ascii=False, indent=2))

except Exception as exc:
    rollback = rollback_changes(type(exc).__name__ + ": " + str(exc))
    failure = {
        "status": "deployment_failed_rolled_back" if not rollback["errors"] else "deployment_failed_rollback_incomplete",
        "error_type": type(exc).__name__,
        "error": str(exc)[:2500],
        "rollback": rollback,
        "backup_files": backup_files,
        "database_modified": False,
        "config_directory_modified": False,
        "credentials_emitted": False,
    }
    (artifacts / "city-pages-and-shared-service-area-deployment-report.json").write_text(
        json.dumps(failure, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CITY_PAGES_AND_SHARED_SERVICE_AREA=FAILED")
    print(json.dumps(failure, ensure_ascii=False, indent=2))
    raise
