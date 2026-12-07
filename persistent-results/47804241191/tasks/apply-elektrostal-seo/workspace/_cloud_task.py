import os, sys, re, json, hashlib, urllib.request, urllib.error
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
root = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
root.mkdir(parents=True, exist_ok=True)

template_path = "app/views/city-pages/elektrostal.php"
header_path = "app/views/header.php"
robots_path = "robots.txt"
backup_dir = "storage/backups/elektrostal-seo-20261207"
template = api.read_bytes(template_path).decode("utf-8-sig")
header = api.read_bytes(header_path).decode("utf-8-sig")

old_description = "Выкуп холодильных машин, чиллеров, промышленных установок, компрессорных агрегатов и испарителей в Электростали. Оценка по фото, демонтаж и вывоз по согласованию."
new_description = "Выкуп промышленного холодильного оборудования в Электростали: чиллеры, установки и компрессоры. Оценка по фото, демонтаж и вывоз по согласованию."
if template.count(old_description) != 1:
    raise RuntimeError("The expected original city meta description was not found exactly once.")
if template.count("$extraStylesheet = 'assets/css/elektrostal-city.css';") != 1:
    raise RuntimeError("Could not locate the city-only stylesheet setting.")
if template.count("require APP_ROOT . '/views/header.php';") != 1:
    raise RuntimeError("Could not locate the page header include.")
cta_pattern = re.compile(r'\n  <section class="electro-final-cta">\s*.*?\s*</section>\n', re.S)
template_after, cta_count = cta_pattern.subn("\n", template)
if cta_count != 1 or "electro-final-cta" in template_after:
    raise RuntimeError("The specified CTA block could not be removed unambiguously.")

template_after = template_after.replace(old_description, new_description, 1)
social_vars = """$socialTitle = $fullPageTitle;
$socialDescription = $pageDescription;
$socialUrl = $canonicalUrl;
$socialImage = 'https://prom-skupka.ru/assets/equipment-gallery/equipment-01-full.jpg';
$socialImageAlt = 'Промышленная холодильная машина — пример оборудования PROM-SKUPKA';
"""
template_after = template_after.replace(
    "$extraStylesheet = 'assets/css/elektrostal-city.css';\n",
    "$extraStylesheet = 'assets/css/elektrostal-city.css';\n" + social_vars,
    1
)

structured_schema = r"""
$citySeoSchema = [
    '@context' => 'https://schema.org',
    '@graph' => [
        [
            '@type' => 'Organization',
            '@id' => 'https://prom-skupka.ru/#organization',
            'name' => 'PROM-SKUPKA',
            'url' => 'https://prom-skupka.ru/',
            'telephone' => '+7 915 292-55-64',
        ],
        [
            '@type' => 'Service',
            '@id' => $canonicalUrl . '#service',
            'name' => $pageTitle,
            'serviceType' => 'Выкуп промышленного холодильного оборудования',
            'description' => $pageDescription,
            'url' => $canonicalUrl,
            'provider' => [
                '@id' => 'https://prom-skupka.ru/#organization',
            ],
            'areaServed' => [
                '@type' => 'City',
                'name' => 'Электросталь',
                'containedInPlace' => [
                    '@type' => 'AdministrativeArea',
                    'name' => 'Московская область',
                    'containedInPlace' => [
                        '@type' => 'Country',
                        'name' => 'Россия',
                    ],
                ],
            ],
            'mainEntityOfPage' => [
                '@id' => $canonicalUrl . '#webpage',
            ],
        ],
        [
            '@type' => 'WebPage',
            '@id' => $canonicalUrl . '#webpage',
            'url' => $canonicalUrl,
            'name' => $fullPageTitle,
            'description' => $pageDescription,
            'inLanguage' => 'ru-RU',
            'mainEntity' => [
                '@id' => $canonicalUrl . '#service',
            ],
            'breadcrumb' => [
                '@id' => $canonicalUrl . '#breadcrumb',
            ],
        ],
        [
            '@type' => 'BreadcrumbList',
            '@id' => $canonicalUrl . '#breadcrumb',
            'itemListElement' => [
                [
                    '@type' => 'ListItem',
                    'position' => 1,
                    'name' => 'Главная',
                    'item' => 'https://prom-skupka.ru/',
                ],
                [
                    '@type' => 'ListItem',
                    'position' => 2,
                    'name' => 'География выкупа',
                    'item' => 'https://prom-skupka.ru/geography/',
                ],
                [
                    '@type' => 'ListItem',
                    'position' => 3,
                    'name' => 'Электросталь',
                    'item' => $canonicalUrl,
                ],
            ],
        ],
    ],
];
"""
include_marker = "require APP_ROOT . '/views/header.php';"
template_after = template_after.replace(include_marker, structured_schema + "\n" + include_marker, 1)
template_after = template_after.replace(
    '<script type="application/ld+json"><?= json_encode($faqSchema, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?></script>',
    '<script type="application/ld+json"><?= json_encode($faqSchema, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?></script>\n<script type="application/ld+json"><?= json_encode($citySeoSchema, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?></script>',
    1
)
if template_after.count("$citySeoSchema = [") != 1 or template_after.count("json_encode($citySeoSchema") != 1:
    raise RuntimeError("The city JSON-LD block was not inserted as expected.")
if "electro-final-cta" in template_after:
    raise RuntimeError("CTA markup remains in the city template.")

header_after = header
page_desc_line = "$pageDescription = isset($pageDescription) ? (string) $pageDescription : $siteConfig['tagline'];"
if header_after.count(page_desc_line) != 1:
    raise RuntimeError("Could not identify the shared header description assignment.")
header_after = header_after.replace(
    page_desc_line,
    page_desc_line + """
$socialTitle = isset($socialTitle) ? (string) $socialTitle : '';
$socialDescription = isset($socialDescription) ? (string) $socialDescription : '';
$socialUrl = isset($socialUrl) ? (string) $socialUrl : '';
$socialImage = isset($socialImage) ? (string) $socialImage : '';
$socialImageAlt = isset($socialImageAlt) ? (string) $socialImageAlt : '';
""",
    1
)
canonical_marker = """<?php if (!empty($canonicalUrl)): ?>
  <link rel="canonical" href="<?= h($canonicalUrl) ?>">
<?php endif; ?>"""
social_head = canonical_marker + """
<?php if ($socialTitle !== '' && $socialDescription !== '' && $socialUrl !== '' && $socialImage !== ''): ?>
  <meta property="og:type" content="website">
  <meta property="og:locale" content="ru_RU">
  <meta property="og:site_name" content="PROM-SKUPKA">
  <meta property="og:title" content="<?= h($socialTitle) ?>">
  <meta property="og:description" content="<?= h($socialDescription) ?>">
  <meta property="og:url" content="<?= h($socialUrl) ?>">
  <meta property="og:image" content="<?= h($socialImage) ?>">
  <meta property="og:image:type" content="image/jpeg">
  <meta property="og:image:alt" content="<?= h($socialImageAlt) ?>">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="<?= h($socialTitle) ?>">
  <meta name="twitter:description" content="<?= h($socialDescription) ?>">
  <meta name="twitter:image" content="<?= h($socialImage) ?>">
  <meta name="twitter:image:alt" content="<?= h($socialImageAlt) ?>">
<?php endif; ?>"""
if header_after.count(canonical_marker) != 1:
    raise RuntimeError("Could not find the canonical insertion point in shared header.")
header_after = header_after.replace(canonical_marker, social_head, 1)

# Existing robots.txt was verified absent on the live host and in the document root.
robots_content = "User-agent: *\nAllow: /\n\nSitemap: https://prom-skupka.ru/sitemap.xml\n"
try:
    api.stat(robots_path)
    raise RuntimeError("robots.txt appeared after inspection; refusing to overwrite an unreviewed file.")
except Exception as error:
    if getattr(error, "error_code", None) != "file_not_found":
        # SiteHandler's not-found code is required before creating a new file.
        if "not found" not in str(error).lower() and "404" not in str(error):
            raise

# Preserve exact current versions before changing the two PHP files.
backup_template = backup_dir + "/elektrostal.php"
backup_header = backup_dir + "/header.php"
copy_template = api.copy(template_path, backup_template, create_parents=True)
copy_header = api.copy(header_path, backup_header, create_parents=True)

# Update only the city template and the shared head's opt-in social metadata support.
api.write_bytes(template_path, template_after.encode("utf-8"), create_parents=False)
api.write_bytes(header_path, header_after.encode("utf-8"), create_parents=False)
api.write_bytes(robots_path, robots_content.encode("utf-8"), create_parents=False)

# Read back changed files and collect checksums for durable audit evidence.
written_template = api.read_bytes(template_path)
written_header = api.read_bytes(header_path)
written_robots = api.read_bytes(robots_path)
report = {
    "status": "success",
    "changed_files": [template_path, header_path, robots_path],
    "removed_cta_occurrences": cta_count,
    "cta_absent_from_template": b"electro-final-cta" not in written_template,
    "city_description_updated": new_description in written_template.decode("utf-8"),
    "service_schema_present": b"'@type' => 'Service'" in written_template,
    "breadcrumb_schema_present": b"'@type' => 'BreadcrumbList'" in written_template,
    "faq_schema_preserved": b"'@type' => 'FAQPage'" in written_template,
    "social_tags_are_opt_in": "$socialTitle !== ''" in written_header and "$socialImage !== ''" in written_header,
    "robots_content": written_robots.decode("utf-8"),
    "backups": {
        "template": {"path": backup_template, "sha256": api.hash(backup_template).get("sha256")},
        "header": {"path": backup_header, "sha256": api.hash(backup_header).get("sha256")},
    },
    "new_files_sha256": {
        template_path: hashlib.sha256(written_template).hexdigest(),
        header_path: hashlib.sha256(written_header).hexdigest(),
        robots_path: hashlib.sha256(written_robots).hexdigest(),
    },
    "bytes": {
        template_path: len(written_template),
        header_path: len(written_header),
        robots_path: len(written_robots),
    },
    "database_modified": False,
}
if not all([report["cta_absent_from_template"], report["city_description_updated"], report["service_schema_present"], report["breadcrumb_schema_present"], report["faq_schema_preserved"], report["social_tags_are_opt_in"]]):
    raise RuntimeError("Post-write source verification failed.")

# Confirm live HTTP after write; do not send a form or trigger email side effects.
def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; SEOAudit/1.0)"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return {"status": response.status, "content_type": response.headers.get("Content-Type", ""), "text": response.read(8 * 1024 * 1024).decode("utf-8-sig", "replace")}
    except urllib.error.HTTPError as error:
        return {"status": error.code, "content_type": error.headers.get("Content-Type", ""), "text": error.read(1024 * 1024).decode("utf-8", "replace")}
page_live = get("https://prom-skupka.ru/elektrostal/")
robots_live = get("https://prom-skupka.ru/robots.txt")
report["live_checks"] = {
    "page_status": page_live["status"],
    "robots_status": robots_live["status"],
    "robots_body": robots_live["text"],
    "cta_absent_from_live_html": "electro-final-cta" not in page_live["text"],
    "new_description_in_live_html": new_description in page_live["text"],
    "service_jsonld_in_live_html": '"@type":"Service"' in page_live["text"],
    "breadcrumb_jsonld_in_live_html": '"@type":"BreadcrumbList"' in page_live["text"],
    "og_title_present": 'property="og:title"' in page_live["text"],
    "og_image_present": 'property="og:image"' in page_live["text"],
    "twitter_card_present": 'name="twitter:card"' in page_live["text"],
}
(root / "elektrostal-seo-deployment.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
(root / "elektrostal-page-live-after.html").write_text(page_live["text"], encoding="utf-8")
(root / "robots-live-after.txt").write_text(robots_live["text"], encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
if page_live["status"] != 200 or robots_live["status"] != 200 or not report["live_checks"]["cta_absent_from_live_html"] or not report["live_checks"]["service_jsonld_in_live_html"] or not report["live_checks"]["og_title_present"]:
    raise RuntimeError("Live HTTP/HTML verification did not pass.")
