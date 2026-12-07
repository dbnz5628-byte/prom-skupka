import os, sys, json, re, urllib.request, urllib.error
from pathlib import Path
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)

template_path = "app/views/city-pages/elektrostal.php"
css_path = "assets/css/elektrostal-city.css"
template = api.read_bytes(template_path).decode("utf-8-sig")
css = api.read_bytes(css_path).decode("utf-8-sig")
(out / "elektrostal-template.php.txt").write_text(template, encoding="utf-8")
(out / "elektrostal-city.css.txt").write_text(css, encoding="utf-8")

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = []
        self.links = []
        self.images = []
        self.headings = []
        self.scripts = []
        self.title = ""
        self.mode = None
        self.buffer = []
        self.script_type = ""
        self.forms = []
        self.current_form = None
        self.text_parts = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            self.meta.append(a)
        elif tag == "link":
            self.links.append(a)
        elif tag == "img":
            self.images.append(a)
        elif tag in ("h1", "h2", "h3", "h4"):
            self.mode = tag
            self.buffer = []
        elif tag == "title":
            self.mode = "title"
            self.buffer = []
        elif tag == "script":
            self.mode = "script"
            self.buffer = []
            self.script_type = a.get("type", "")
        elif tag == "form":
            self.forms.append({"attrs": a, "controls": []})
            self.current_form = len(self.forms) - 1
        elif tag in ("input", "textarea", "select", "button") and self.current_form is not None:
            self.forms[self.current_form]["controls"].append({"tag": tag, **a})
    def handle_endtag(self, tag):
        if self.mode and ((self.mode in ("h1", "h2", "h3", "h4") and tag == self.mode) or (self.mode == "title" and tag == "title") or (self.mode == "script" and tag == "script")):
            value = " ".join("".join(self.buffer).split())
            if self.mode == "title":
                self.title = value
            elif self.mode == "script":
                self.scripts.append({"type": self.script_type, "text": value})
            else:
                self.headings.append({"level": self.mode, "text": value})
            self.mode = None
            self.buffer = []
        if tag == "form":
            self.current_form = None
    def handle_data(self, data):
        if self.mode:
            self.buffer.append(data)
        if data.strip():
            self.text_parts.append(data.strip())

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; SEOAudit/1.0)"})
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            raw = response.read(8 * 1024 * 1024)
            return {"status": response.status, "final_url": response.geturl(), "content_type": response.headers.get("Content-Type", ""), "text": raw.decode("utf-8-sig", "replace")}
    except urllib.error.HTTPError as error:
        return {"status": error.code, "final_url": error.geturl(), "content_type": error.headers.get("Content-Type", ""), "text": error.read(1024 * 1024).decode("utf-8", "replace")}
    except Exception as error:
        return {"status": None, "error": type(error).__name__ + ": " + str(error)}

base = "https://prom-skupka.ru"
urls = {}
for key, path in [("page", "/elektrostal/"), ("robots", "/robots.txt"), ("sitemap", "/sitemap.xml"), ("sitemap_index", "/sitemap_index.xml")]:
    urls[key] = fetch(base + path)

parser = PageParser()
parser.feed(urls["page"].get("text", ""))
meta = {}
for item in parser.meta:
    key = item.get("name") or item.get("property") or item.get("http-equiv")
    if key:
        meta.setdefault(key, []).append(item.get("content", ""))
canonical = [item.get("href") for item in parser.links if "canonical" in (item.get("rel") or "").lower()]
hreflang = [item for item in parser.links if "hreflang" in item]
jsonld = []
for item in parser.scripts:
    if "ld+json" in (item.get("type") or "").lower():
        try:
            jsonld.append(json.loads(item.get("text") or "null"))
        except Exception as error:
            jsonld.append({"parse_error": str(error), "sample": (item.get("text") or "")[:500]})
internal_links = [item.get("href") for item in parser.links if (item.get("href") or "").startswith("/") or (item.get("href") or "").startswith(base)]
missing_alt = [item for item in parser.images if not item.get("alt")]
robots_text = urls["robots"].get("text", "")

sitemap_locations = []
sitemap_sources = []
for key in ("sitemap", "sitemap_index"):
    text_value = urls[key].get("text", "")
    if urls[key].get("status") == 200 and "<" in text_value:
        try:
            xml_root = ET.fromstring(text_value)
            for element in xml_root.iter():
                if element.tag.endswith("loc") and element.text:
                    sitemap_locations.append(element.text.strip())
            sitemap_sources.append({"key": key, "root_tag": xml_root.tag})
        except Exception as error:
            sitemap_sources.append({"key": key, "parse_error": str(error)})

cta_found = bool(re.search(r'<section\s+class=["\']electro-final-cta["\']', template))
meta_desc_present = any(key.lower() == "description" for key in meta)
report = {
    "read_files": {
        "template_path": template_path,
        "template_bytes": len(template.encode("utf-8")),
        "css_path": css_path,
        "css_bytes": len(css.encode("utf-8")),
        "cta_markup_in_template": cta_found
    },
    "page": {
        "status": urls["page"].get("status"),
        "final_url": urls["page"].get("final_url"),
        "content_type": urls["page"].get("content_type"),
        "title": parser.title,
        "title_length": len(parser.title),
        "meta": meta,
        "canonical": canonical,
        "hreflang": hreflang,
        "headings": parser.headings,
        "heading_counts": {level: sum(1 for item in parser.headings if item["level"] == level) for level in ("h1", "h2", "h3")},
        "images_count": len(parser.images),
        "images_missing_alt": missing_alt,
        "internal_links_count": len(internal_links),
        "internal_links_sample": internal_links[:100],
        "jsonld": jsonld,
        "forms": parser.forms,
        "body_text_sample": " ".join(parser.text_parts)[:9000]
    },
    "robots": {
        "status": urls["robots"].get("status"),
        "text": robots_text[:12000],
        "disallow_rules": [line.strip() for line in robots_text.splitlines() if line.lower().startswith("disallow:")]
    },
    "sitemaps": {
        "responses": {key: {name: value for name, value in urls[key].items() if name != "text"} for key in ("sitemap", "sitemap_index")},
        "parsed_sources": sitemap_sources,
        "page_in_sitemap": base + "/elektrostal/" in sitemap_locations,
        "matching_urls": [url for url in sitemap_locations if "elektrostal" in url.lower()],
        "total_loc_urls": len(sitemap_locations)
    },
    "checks": {
        "meta_description_present": meta_desc_present,
        "meta_robots": meta.get("robots", []),
        "canonical_is_expected": canonical == [base + "/elektrostal/"],
        "robots_disallow_mentions_elektrostal": any("elektrostal" in line.lower() for line in robots_text.splitlines() if line.lower().startswith("disallow:"))
    }
}
(out / "elektrostal-seo-audit-initial.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
(out / "elektrostal-live-page.html").write_text(urls["page"].get("text", ""), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
