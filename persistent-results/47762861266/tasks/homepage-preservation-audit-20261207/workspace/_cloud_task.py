from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api = SiteFilesApiClient.from_environment()
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)

handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
database = {"configured": features.get("database") is True, "checked": False, "connected": None}
if database["configured"]:
    db = api.db_ping()
    database.update({"checked": True, "connected": db.get("connected") is True, "driver": db.get("driver")})

def listing(path):
    return api.list_dir(path, limit=1000).get("items", [])
def names(path):
    return sorted(str(x.get("name") or x.get("path") or "") for x in listing(path) if isinstance(x, dict))
def read(path):
    b = api.read_bytes(path)
    out = artifacts / path.replace("/", "__")
    out.write_bytes(b)
    return {"path": path, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "artifact": out.name, "text": b.decode("utf-8-sig", "replace")}
def inspect_html(path):
    try:
        x = read(path)
        s = x["text"]
        import re
        title = re.search(r"<title[^>]*>(.*?)</title>", s, re.I|re.S)
        h1 = re.findall(r"<h1\b[^>]*>(.*?)</h1>", s, re.I|re.S)
        sections = re.findall(r"<section\b[^>]*>", s, re.I)
        nav = re.findall(r"<nav\b[^>]*>", s, re.I)
        headings = re.findall(r"<h[1-3]\b[^>]*>(.*?)</h[1-3]>", s, re.I|re.S)
        strip = lambda v: re.sub(r"<[^>]+>", " ", v).replace("&nbsp;", " ").strip()
        return {k:v for k,v in x.items() if k != "text"} | {
            "title": strip(title.group(1)) if title else None,
            "h1": [strip(v) for v in h1[:8]],
            "headings": [strip(v)[:180] for v in headings[:100]],
            "section_open_tags": sections[:40], "nav_open_tags": nav[:20],
            "has_php": "<?php" in s, "has_header_include": "views/header.php" in s,
            "has_footer_include": "views/footer.php" in s,
        }
    except Exception as e:
        return {"path": path, "error": type(e).__name__ + ": " + str(e)}

root_items = listing("")
root_names = [str(x.get("name")) for x in root_items if isinstance(x, dict)]
paths = [
 "index.html","index.php",".htaccess",
 "app/bootstrap.php","app/config/site.php","app/views/header.php","app/views/footer.php",
 "app/views/home.php","app/config/pages.php",
 "php-site-preview/index.php","php-site-preview/.htaccess",
 "php-site-preview/app/bootstrap.php","php-site-preview/app/config/site.php",
 "php-site-preview/app/views/header.php","php-site-preview/app/views/footer.php",
 "php-site-preview/app/views/home.php","php-site-preview/app/config/pages.php",
 "php-site-preview/assets/css/site.css","php-site-preview/assets/css/components.css",
 "php-site-preview/assets/css/responsive.css","php-site-preview/assets/js/site.js",
 "cloud-agent/updater.php"
]
files = []
for p in paths:
    try:
        if p in ("index.html","app/bootstrap.php","app/config/site.php","app/views/header.php","app/views/footer.php","app/views/home.php","app/config/pages.php","php-site-preview/index.php","php-site-preview/app/bootstrap.php","php-site-preview/app/config/site.php","php-site-preview/app/views/header.php","php-site-preview/app/views/footer.php","php-site-preview/app/views/home.php","php-site-preview/app/config/pages.php"):
            info = inspect_html(p) if p == "index.html" else read(p)
            if "text" in info:
                txt = info.pop("text")
                # Include source for shared template/page files, but not the complete legacy HTML.
                info["source"] = txt[:30000]
            files.append(info)
        else:
            files.append({"path":p, "hash":api.hash(p)})
    except Exception as e:
        files.append({"path":p, "missing_or_error":type(e).__name__ + ": " + str(e)})

browser = {"desktop":{}, "mobile":{}}
with sync_playwright() as p:
    chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
    if not chrome.is_file():
        chrome = Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
    b = p.chromium.launch(executable_path=str(chrome), headless=True)
    for label, url, viewport in [
        ("desktop","https://prom-skupka.ru/",{"width":1440,"height":1000}),
        ("mobile","https://prom-skupka.ru/",{"width":390,"height":844}),
        ("preview","https://prom-skupka.ru/php-site-preview/",{"width":1440,"height":1000})
    ]:
        page = b.new_page(viewport=viewport)
        bad=[]; errs=[]
        page.on("response", lambda r: bad.append({"status":r.status,"url":r.url}) if r.status>=400 else None)
        page.on("console", lambda m: errs.append(m.text) if m.type=="error" else None)
        resp=page.goto(url,wait_until="networkidle",timeout=60000)
        page.wait_for_timeout(300)
        state=page.evaluate("""() => ({
          title:document.title, h1:[...document.querySelectorAll('h1')].map(x=>x.innerText.trim()),
          h2:[...document.querySelectorAll('h2')].map(x=>x.innerText.trim()).slice(0,60),
          header:!!document.querySelector('header'), footer:!!document.querySelector('footer'),
          nav:!!document.querySelector('nav'), bodyTextLength:document.body.innerText.length,
          bodyScrollWidth:document.body.scrollWidth, viewportWidth:innerWidth,
          topLevelChildren:[...document.body.children].map(x=>x.tagName.toLowerCase()+'.'+String(x.className).slice(0,100)).slice(0,30),
          styles:[...document.querySelectorAll('link[rel=stylesheet]')].map(x=>x.getAttribute('href')).slice(0,30),
          scripts:[...document.querySelectorAll('script[src]')].map(x=>x.getAttribute('src')).slice(0,30)
        })""")
        browser[label]={"http":resp.status if resp else None,"url":page.url,"state":state,"bad_responses":bad,"console_errors":errs[:30]}
        page.close()
    b.close()

report = {
 "status":"success","handler_version":(handler.get("capabilities",{}).get("handler",{}) or {}).get("version"),
 "site_files_api_reachable":bool(ping),"features":features,"database":database,
 "root_entries":root_names,"files":files,"browser":browser,
 "protected_updater_sha256":api.hash("cloud-agent/updater.php").get("sha256"),
 "credentials_emitted":False,"database_modified":False,"site_files_modified":False,
 "scope_note":"Read-only inventory and browser checks; no website files or database were changed."
}
(artifacts/"homepage-preservation-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
# Print a compact audit summary, while full source samples remain in the artifact.
compact={k:v for k,v in report.items() if k not in ("files",)}
compact["file_metadata"]=[{k:v for k,v in item.items() if k not in ("source",)} for item in files]
compact["template_sources"]=[{k:v for k,v in item.items() if k in ("path","source")} for item in files if "source" in item and item["path"]!="index.html"]
print("HOMEPAGE_PRESERVATION_AUDIT=SUCCESS")
print(json.dumps(compact,ensure_ascii=False,indent=2))
