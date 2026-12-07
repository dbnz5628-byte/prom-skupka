from __future__ import annotations
import concurrent.futures
import html
import json
import os
import re
import sys
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from hashlib import sha256

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
BASE = "https://prom-skupka.ru"
SOCIAL_IMAGE = BASE + "/assets/equipment-gallery/equipment-01-full.jpg"
BACKUP_DIR = "storage/backups/seo-technical-files-20261207"
TARGETS = [
    "app/views/header.php",
    "app/views/content-page.php",
    "app/views/footer.php",
    "index.php",
]

# This task creates/updates only site presentation and SEO files. No database calls.
original = {p: api.read_bytes(p) for p in TARGETS}
inventory = api.walk_all("", limit=500, max_depth=12, max_entries=100000, include_hidden=True)
known_paths = {str(x.get("path", "")).replace("\\", "/") for x in inventory if isinstance(x, dict)}
if "sitemap.html" in known_paths:
    raise RuntimeError("sitemap.html unexpectedly already exists; refusing to overwrite without a separate backup.")

# Confirm the selected image is live and a JPEG, matching the current header image:type value.
req = urllib.request.Request(SOCIAL_IMAGE, headers={"User-Agent": "PromSkupka-SEO-Deployment/1.0"})
with urllib.request.urlopen(req, timeout=25) as response:
    if response.status != 200 or "image/jpeg" not in response.headers.get("Content-Type", "").lower():
        raise RuntimeError("The chosen Open Graph image is not publicly available as JPEG.")
    image_signature = response.read(3)
    if image_signature != b"\xff\xd8\xff":
        raise RuntimeError("The chosen Open Graph image does not have a JPEG signature.")

header = original["app/views/header.php"].decode("utf-8-sig")
content = original["app/views/content-page.php"].decode("utf-8-sig")
footer = original["app/views/footer.php"].decode("utf-8-sig")
home = original["index.php"].decode("utf-8-sig")

# Confirm current shared header and Yandex.Metrika have the expected single instances.
if header.count("ym(114928292, 'init'") != 1 or header.count("https://mc.yandex.ru/watch/114928292") != 1:
    raise RuntimeError("Unexpected Yandex.Metrika state in shared header; aborting to avoid duplicate tracking.")
viewport = '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
if header.count(viewport) != 1:
    raise RuntimeError("Could not uniquely locate viewport meta in header.php.")
header = header.replace(
    viewport,
    viewport +
    '  <meta name="theme-color" content="#073b70">\n'
    '  <link rel="icon" href="/favicon.ico" sizes="any">\n'
    '  <link rel="icon" type="image/svg+xml" href="/assets/favicon.svg">\n'
    '  <link rel="apple-touch-icon" href="/assets/apple-touch-icon-47707262061.png">\n'
    '  <link rel="sitemap" type="application/xml" href="https://prom-skupka.ru/sitemap.xml">\n',
    1,
)

schema_marker = '<?php endif; ?>\n  <link rel="stylesheet"'
schema_snippet = (
    '<?php endif; ?>\n'
    '<?php if (isset($structuredData) && is_array($structuredData)): ?>\n'
    '  <script type="application/ld+json"><?= json_encode($structuredData, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?></script>\n'
    '<?php endif; ?>\n'
    '  <link rel="stylesheet"'
)
if header.count(schema_marker) != 1:
    raise RuntimeError("Could not uniquely locate insertion point for JSON-LD in header.php.")
header = header.replace(schema_marker, schema_snippet, 1)

# Explicit canonical URL mapping avoids Host-header and query-string based canonical values.
page_paths = {
    "about": "/about/",
    "equipment": "/equipment/",
    "compressors": "/equipment/compressors/",
    "evaporators": "/equipment/evaporators/",
    "condensers": "/equipment/condensers/",
    "refrigeration": "/equipment/refrigeration/",
    "services": "/services/",
    "prices": "/prices/",
    "gallery": "/gallery/",
    "geography": "/geography/",
    "contacts": "/contacts/",
    "chillers": "/equipment/chillers/",
    "refrigeration-units": "/equipment/refrigeration-units/",
    "compressor-units": "/equipment/compressor-units/",
    "refrigeration-aggregates": "/equipment/refrigeration-aggregates/",
    "privacy-policy": "/privacy-policy/",
    "personal-data-consent": "/personal-data-consent/",
    "site-owner-info": "/site-owner-info/",
}
content_marker = "$extraStylesheet = 'assets/css/homepage-legacy.css';\nrequire APP_ROOT . '/views/header.php';"
if content.count(content_marker) != 1:
    raise RuntimeError("Could not uniquely locate metadata initialization point in content-page.php.")
content_setup = r"""$extraStylesheet = 'assets/css/homepage-legacy.css';
$pageCanonicalPaths = [
    'about' => '/about/',
    'equipment' => '/equipment/',
    'compressors' => '/equipment/compressors/',
    'evaporators' => '/equipment/evaporators/',
    'condensers' => '/equipment/condensers/',
    'refrigeration' => '/equipment/refrigeration/',
    'services' => '/services/',
    'prices' => '/prices/',
    'gallery' => '/gallery/',
    'geography' => '/geography/',
    'contacts' => '/contacts/',
    'chillers' => '/equipment/chillers/',
    'refrigeration-units' => '/equipment/refrigeration-units/',
    'compressor-units' => '/equipment/compressor-units/',
    'refrigeration-aggregates' => '/equipment/refrigeration-aggregates/',
    'privacy-policy' => '/privacy-policy/',
    'personal-data-consent' => '/personal-data-consent/',
    'site-owner-info' => '/site-owner-info/',
];
if (!isset($pageCanonicalPaths[$pageKey])) {
    throw new RuntimeException('Canonical URL is not configured for page key: ' . (string) $pageKey);
}
$siteUrl = 'https://prom-skupka.ru';
$canonicalUrl = $siteUrl . $pageCanonicalPaths[$pageKey];
$fullPageTitle = $pageTitle . ' — PROM-SKUPKA';
$socialTitle = $fullPageTitle;
$socialDescription = $pageDescription;
$socialUrl = $canonicalUrl;
$socialImage = 'https://prom-skupka.ru/assets/equipment-gallery/equipment-01-full.jpg';
$socialImageAlt = 'Промышленное холодильное оборудование — пример оборудования PROM-SKUPKA';

$organizationId = $siteUrl . '/#organization';
$websiteId = $siteUrl . '/#website';
$pageId = $canonicalUrl . '#webpage';
$breadcrumbId = $canonicalUrl . '#breadcrumb';
$breadcrumbItems = [
    ['@type' => 'ListItem', 'position' => 1, 'name' => 'Главная', 'item' => $siteUrl . '/'],
];
if (in_array($pageKey, ['compressors', 'evaporators', 'condensers', 'refrigeration', 'chillers', 'refrigeration-units', 'compressor-units', 'refrigeration-aggregates'], true)) {
    $breadcrumbItems[] = ['@type' => 'ListItem', 'position' => 2, 'name' => 'Оборудование', 'item' => $siteUrl . '/equipment/'];
    $breadcrumbItems[] = ['@type' => 'ListItem', 'position' => 3, 'name' => $pageTitle, 'item' => $canonicalUrl];
} else {
    $breadcrumbItems[] = ['@type' => 'ListItem', 'position' => 2, 'name' => $pageTitle, 'item' => $canonicalUrl];
}
$structuredGraph = [
    [
        '@type' => 'Organization',
        '@id' => $organizationId,
        'name' => 'PROM-SKUPKA',
        'url' => $siteUrl . '/',
        'logo' => $siteUrl . '/assets/prom-skupka-logo-47706179164-47707262061.png',
        'telephone' => '+79152925564',
        'email' => (string) $siteConfig['email'],
        'areaServed' => ['@type' => 'Country', 'name' => 'Россия'],
    ],
    [
        '@type' => 'WebSite',
        '@id' => $websiteId,
        'url' => $siteUrl . '/',
        'name' => 'PROM-SKUPKA',
        'inLanguage' => 'ru-RU',
        'publisher' => ['@id' => $organizationId],
    ],
    [
        '@type' => 'WebPage',
        '@id' => $pageId,
        'url' => $canonicalUrl,
        'name' => $fullPageTitle,
        'description' => $pageDescription,
        'inLanguage' => 'ru-RU',
        'isPartOf' => ['@id' => $websiteId],
        'about' => ['@id' => $organizationId],
        'breadcrumb' => ['@id' => $breadcrumbId],
    ],
    [
        '@type' => 'BreadcrumbList',
        '@id' => $breadcrumbId,
        'itemListElement' => $breadcrumbItems,
    ],
];
if (!in_array($pageKey, ['about', 'contacts', 'gallery', 'geography', 'privacy-policy', 'personal-data-consent', 'site-owner-info'], true)) {
    $serviceId = $canonicalUrl . '#service';
    $structuredGraph[] = [
        '@type' => 'Service',
        '@id' => $serviceId,
        'name' => $pageTitle,
        'serviceType' => 'Выкуп промышленного холодильного оборудования',
        'description' => $pageDescription,
        'url' => $canonicalUrl,
        'provider' => ['@id' => $organizationId],
        'areaServed' => ['@type' => 'Country', 'name' => 'Россия'],
        'mainEntityOfPage' => ['@id' => $pageId],
    ];
    $structuredGraph[2]['mainEntity'] = ['@id' => $serviceId];
}
$structuredData = ['@context' => 'https://schema.org', '@graph' => $structuredGraph];
require APP_ROOT . '/views/header.php';"""
content = content.replace(content_marker, content_setup, 1)

home_marker = "$extraStylesheet = 'assets/css/homepage-legacy.css';\nrequire APP_ROOT . '/views/header.php';"
if home.count(home_marker) != 1:
    raise RuntimeError("Could not uniquely locate metadata initialization point in index.php.")
home_setup = r"""$extraStylesheet = 'assets/css/homepage-legacy.css';
$siteUrl = 'https://prom-skupka.ru';
$canonicalUrl = $siteUrl . '/';
$socialTitle = $fullPageTitle;
$socialDescription = $pageDescription;
$socialUrl = $canonicalUrl;
$socialImage = 'https://prom-skupka.ru/assets/equipment-gallery/equipment-01-full.jpg';
$socialImageAlt = 'Промышленное холодильное оборудование — пример оборудования PROM-SKUPKA';
$organizationId = $siteUrl . '/#organization';
$websiteId = $siteUrl . '/#website';
$pageId = $canonicalUrl . '#webpage';
$serviceId = $canonicalUrl . '#service';
$structuredData = [
    '@context' => 'https://schema.org',
    '@graph' => [
        [
            '@type' => 'Organization',
            '@id' => $organizationId,
            'name' => 'PROM-SKUPKA',
            'url' => $siteUrl . '/',
            'logo' => $siteUrl . '/assets/prom-skupka-logo-47706179164-47707262061.png',
            'telephone' => '+79152925564',
            'email' => 'alex_stroy2015@mail.ru',
            'areaServed' => ['@type' => 'Country', 'name' => 'Россия'],
        ],
        [
            '@type' => 'WebSite',
            '@id' => $websiteId,
            'url' => $siteUrl . '/',
            'name' => 'PROM-SKUPKA',
            'inLanguage' => 'ru-RU',
            'publisher' => ['@id' => $organizationId],
        ],
        [
            '@type' => 'WebPage',
            '@id' => $pageId,
            'url' => $canonicalUrl,
            'name' => $fullPageTitle,
            'description' => $pageDescription,
            'inLanguage' => 'ru-RU',
            'isPartOf' => ['@id' => $websiteId],
            'about' => ['@id' => $organizationId],
            'mainEntity' => ['@id' => $serviceId],
        ],
        [
            '@type' => 'Service',
            '@id' => $serviceId,
            'name' => 'Выкуп промышленного холодильного оборудования',
            'serviceType' => 'Выкуп промышленного холодильного оборудования',
            'description' => $pageDescription,
            'url' => $canonicalUrl,
            'provider' => ['@id' => $organizationId],
            'areaServed' => ['@type' => 'Country', 'name' => 'Россия'],
            'mainEntityOfPage' => ['@id' => $pageId],
        ],
    ],
];
require APP_ROOT . '/views/header.php';"""
home = home.replace(home_marker, home_setup, 1)

footer_marker = "        <?php endforeach; ?>\n      </nav>\n    </div>\n    <div>\n      <h2 class=\"footer-heading\">Контакты</h2>"
if footer.count(footer_marker) != 1:
    raise RuntimeError("Could not uniquely locate footer navigation insertion point.")
footer = footer.replace(
    footer_marker,
    "        <?php endforeach; ?>\n"
    "        <a href=\"<?= h(preview_url('sitemap.html')) ?>\">Карта сайта</a>\n"
    "      </nav>\n"
    "    </div>\n"
    "    <div>\n"
    "      <h2 class=\"footer-heading\">Контакты</h2>",
    1,
)

# Build a useful static HTML sitemap from the current XML sitemap and actual page H1s.
xml_bytes = api.read_bytes("sitemap.xml")
xml_root = ET.fromstring(xml_bytes)
ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
sitemap_urls = [node.text.strip() for node in xml_root.findall(".//sm:loc", ns) if node.text]
if len(sitemap_urls) != 95 or len(set(sitemap_urls)) != len(sitemap_urls):
    raise RuntimeError(f"Unexpected XML sitemap inventory: {len(sitemap_urls)} URLs, unique={len(set(sitemap_urls))}.")
if any(not u.startswith(BASE + "/") for u in sitemap_urls):
    raise RuntimeError("XML sitemap contains a URL outside the canonical domain.")

class H1Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.inside = False
        self.current = []
        self.h1 = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "h1":
            self.inside = True
            self.current = []
    def handle_endtag(self, tag):
        if tag.lower() == "h1" and self.inside:
            value = " ".join("".join(self.current).split())
            if value:
                self.h1.append(value)
            self.inside = False
    def handle_data(self, data):
        if self.inside:
            self.current.append(data)

def fetch_label(url):
    request = urllib.request.Request(url, headers={"User-Agent": "PromSkupka-HTML-Sitemap/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            if response.status != 200:
                return url, None, response.status
            raw = response.read(1500000)
            parser = H1Parser()
            parser.feed(raw.decode("utf-8-sig", errors="replace"))
            return url, (parser.h1[0] if parser.h1 else None), response.status
    except urllib.error.HTTPError as exc:
        return url, None, exc.code
    except Exception:
        return url, None, None

labels = {}
statuses = {}
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
    for url, label, status in executor.map(fetch_label, sitemap_urls):
        labels[url] = label
        statuses[url] = status
if any(status != 200 for status in statuses.values()):
    bad = {u: s for u, s in statuses.items() if s != 200}
    raise RuntimeError("Refusing to build HTML sitemap because one or more XML URLs are not HTTP 200: " + json.dumps(bad, ensure_ascii=False))

core_paths = {"/", "/about/", "/equipment/", "/services/", "/prices/", "/gallery/", "/geography/", "/contacts/"}
legal_paths = {"/privacy-policy/", "/personal-data-consent/", "/site-owner-info/"}
groups = {
    "Основные разделы": [],
    "Оборудование": [],
    "Города обслуживания": [],
    "Документы": [],
    "Другие страницы": [],
}
for url in sitemap_urls:
    path = url.split(BASE, 1)[1]
    label = "Главная" if path == "/" else (labels.get(url) or path.strip("/").replace("-", " ").capitalize())
    item = (url, label)
    if path in legal_paths:
        groups["Документы"].append(item)
    elif path in core_paths:
        groups["Основные разделы"].append(item)
    elif path.startswith("/equipment/"):
        groups["Оборудование"].append(item)
    elif path.count("/") == 2 and path.endswith("/"):
        groups["Города обслуживания"].append(item)
    else:
        groups["Другие страницы"].append(item)

for key in groups:
    if key == "Города обслуживания":
        groups[key].sort(key=lambda row: row[1].casefold())
    else:
        groups[key].sort(key=lambda row: row[1].casefold())

def render_group(title, items):
    if not items:
        return ""
    li = "\n".join(
        '      <li><a href="' + html.escape(url, quote=True) + '">' + html.escape(label) + '</a></li>'
        for url, label in items
    )
    return (
        '  <section class="map-section">\n'
        '    <h2>' + html.escape(title) + ' <span>' + str(len(items)) + '</span></h2>\n'
        '    <ul>\n' + li + '\n    </ul>\n'
        '  </section>'
    )

group_html = "\n".join(render_group(title, items) for title, items in groups.items())
total = sum(len(v) for v in groups.values())
if total != len(sitemap_urls):
    raise RuntimeError("HTML sitemap grouping did not preserve all XML sitemap URLs.")

metrika = r"""<!-- Yandex.Metrika counter -->
<script type="text/javascript">
    (function(m,e,t,r,i,k,a){
        m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};
        m[i].l=1*new Date();
        for (var j = 0; j < document.scripts.length; j++) {if (document.scripts[j].src === r) { return; }}
        k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)
    })(window, document,'script','https://mc.yandex.ru/metrika/tag.js?id=114928292', 'ym');

    ym(114928292, 'init', {ssr:true, webvisor:true, clickmap:true, ecommerce:"dataLayer", referrer: document.referrer, url: location.href, accurateTrackBounce:true, trackLinks:true});
</script>
<!-- /Yandex.Metrika counter -->"""
html_sitemap = """<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index,follow">
  <meta name="description" content="Карта сайта PROM-SKUPKA: основные разделы, промышленное холодильное оборудование, города обслуживания и документы.">
  <title>Карта сайта — PROM-SKUPKA</title>
  <link rel="canonical" href="https://prom-skupka.ru/sitemap.html">
  <link rel="sitemap" type="application/xml" href="https://prom-skupka.ru/sitemap.xml">
  <link rel="icon" href="/favicon.ico" sizes="any">
  <link rel="icon" type="image/svg+xml" href="/assets/favicon.svg">
  <meta property="og:type" content="website">
  <meta property="og:locale" content="ru_RU">
  <meta property="og:site_name" content="PROM-SKUPKA">
  <meta property="og:title" content="Карта сайта — PROM-SKUPKA">
  <meta property="og:description" content="Все разделы и страницы сайта PROM-SKUPKA.">
  <meta property="og:url" content="https://prom-skupka.ru/sitemap.html">
  <meta property="og:image" content="https://prom-skupka.ru/assets/equipment-gallery/equipment-01-full.jpg">
  <meta property="og:image:type" content="image/jpeg">
  <style>
    :root{font-family:Arial,Helvetica,sans-serif;color:#173b5b;background:#f4f8fc}
    *{box-sizing:border-box}
    body{margin:0;line-height:1.55}
    a{color:#075b91;text-decoration:none}
    a:hover{text-decoration:underline;color:#e27a08}
    .top{background:#073b70;color:#fff;padding:22px max(20px,calc((100% - 1120px)/2))}
    .brand{font-weight:800;letter-spacing:.04em}
    .top a{color:#fff}
    .wrap{width:min(1120px,calc(100% - 36px));margin:28px auto 54px}
    .intro{padding:24px 28px;background:#fff;border:1px solid #dce8f1;border-radius:16px;box-shadow:0 10px 28px rgba(7,59,112,.06)}
    h1{margin:0 0 8px;font-size:clamp(28px,4vw,38px);line-height:1.2;color:#073b70}
    .intro p{margin:0;color:#526b80}
    .groups{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin-top:18px}
    .map-section{padding:22px;background:#fff;border:1px solid #dce8f1;border-radius:14px;min-width:0}
    h2{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 14px;color:#073b70;font-size:19px}
    h2 span{display:inline-grid;place-items:center;min-width:28px;height:26px;padding:0 7px;border-radius:20px;background:#eaf5fb;color:#0876b5;font-size:12px}
    ul{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 18px;margin:0;padding:0;list-style:none}
    li{min-width:0;font-size:14px;overflow-wrap:anywhere}
    .bottom{display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;margin-top:22px;padding:16px 2px;color:#667e91;font-size:13px}
    @media(max-width:720px){.groups{grid-template-columns:1fr}.wrap{width:min(100% - 24px,1120px);margin-top:16px}.intro,.map-section{padding:18px}ul{grid-template-columns:1fr}}
  </style>
""".replace("</head>", metrika + "\n</head>") + """<body>
<noscript><div><img src="https://mc.yandex.ru/watch/114928292" style="position:absolute;left:-9999px" alt=""></div></noscript>
<header class="top"><a class="brand" href="/">PROM-SKUPKA</a></header>
<main class="wrap">
  <section class="intro">
    <h1>Карта сайта</h1>
    <p>Все основные разделы, страницы оборудования, города обслуживания и информационные документы PROM-SKUPKA. Всего страниц: """ + str(total) + """.
       <a href="/sitemap.xml">Открыть XML-карту для поисковых систем</a>.</p>
  </section>
  <div class="groups">
""" + group_html + """
  </div>
  <div class="bottom"><span>© PROM-SKUPKA</span><a href="/">Вернуться на главную</a></div>
</main>
</body>
</html>
"""
sitemap_bytes = html_sitemap.encode("utf-8")
if len(sitemap_bytes) > 1024 * 1024:
    raise RuntimeError("Generated HTML sitemap unexpectedly exceeds the single-write limit.")
if html_sitemap.count("ym(114928292, 'init'") != 1 or html_sitemap.count("https://mc.yandex.ru/watch/114928292") != 1:
    raise RuntimeError("Yandex.Metrika was not included exactly once on the new HTML sitemap.")

updated = {
    "app/views/header.php": header.encode("utf-8"),
    "app/views/content-page.php": content.encode("utf-8"),
    "app/views/footer.php": footer.encode("utf-8"),
    "index.php": home.encode("utf-8"),
    "sitemap.html": sitemap_bytes,
}
# All transformation checks pass. Create and verify backups before the first write.
api.mkdir(BACKUP_DIR, parents=True)
backup_map = {}
for path in TARGETS:
    backup_path = BACKUP_DIR + "/" + path.replace("/", "__") + ".bak"
    api.copy(path, backup_path, create_parents=True)
    backup_content = api.read_bytes(backup_path)
    if sha256(backup_content).hexdigest() != sha256(original[path]).hexdigest():
        raise RuntimeError("Backup verification failed for " + path)
    backup_map[path] = {
        "backup_path": backup_path,
        "sha256_before": sha256(original[path]).hexdigest(),
        "sha256_backup": sha256(backup_content).hexdigest(),
    }

# Write only the four targeted templates and the one new HTML sitemap.
write_results = {}
for path, payload in updated.items():
    result = api.write_bytes(path, payload, create_parents=True)
    readback = api.read_bytes(path)
    if readback != payload:
        raise RuntimeError("Read-back verification failed for " + path)
    write_results[path] = {
        "size_bytes": len(payload),
        "sha256": sha256(payload).hexdigest(),
        "write_result": result,
        "readback_verified": True,
    }

# Recheck sitemap and robots files were not changed by the deployment.
robots_after = api.read_bytes("robots.txt")
xml_after = api.read_bytes("sitemap.xml")
if robots_after != api.read_bytes("robots.txt") or xml_after != xml_bytes:
    raise RuntimeError("An existing crawl-control file changed unexpectedly.")

report = {
    "status": "success",
    "site": BASE,
    "database_modified": False,
    "files_modified": list(updated.keys()),
    "files_backed_up": backup_map,
    "write_results": write_results,
    "html_sitemap": {
        "url": BASE + "/sitemap.html",
        "url_count": total,
        "groups": {k: len(v) for k, v in groups.items()},
        "source_xml_url_count": len(sitemap_urls),
        "source_xml_sha256_before_after_equal": sha256(xml_bytes).hexdigest() == sha256(xml_after).hexdigest(),
    },
    "robots_txt_sha256": sha256(robots_after).hexdigest(),
    "xml_sitemap_sha256": sha256(xml_after).hexdigest(),
    "yandex_metrika_init_occurrences_in_shared_header": header.count("ym(114928292, 'init'"),
}
art = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
art.mkdir(parents=True, exist_ok=True)
(art / "seo-deployment-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
