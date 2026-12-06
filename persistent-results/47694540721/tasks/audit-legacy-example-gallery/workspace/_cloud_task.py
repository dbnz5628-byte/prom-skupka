from __future__ import annotations
import hashlib, json, os, re, sys, urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

OLD_URL = "https://promskupka.ru/"
HEADING = "примеры выкупаемого оборудования"

class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []
        self.parts = []
    def text(self):
        chunks = list(self.parts)
        for child in self.children:
            chunks.append(child.text())
        return " ".join(chunks)
    def descendants(self, tag=None):
        for child in self.children:
            if tag is None or child.tag == tag:
                yield child
            yield from child.descendants(tag)

class TreeParser(HTMLParser):
    VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document", [])
        self.stack = [self.root]
    def handle_starttag(self, tag, attrs):
        parent = self.stack[-1]
        node = Node(tag, attrs, parent)
        parent.children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)
    def handle_startendtag(self, tag, attrs):
        parent = self.stack[-1]
        parent.children.append(Node(tag, attrs, parent))
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return
    def handle_data(self, data):
        if data and self.stack:
            self.stack[-1].parts.append(data.strip())

def main():
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)

    api = SiteFilesApiClient.from_environment()
    handler = api.handler_capabilities()
    ping = api.ping()
    caps = api.capabilities(refresh=True)
    old_index = api.read_bytes("index.html")
    old_sha = hashlib.sha256(old_index).hexdigest()
    old_txt = old_index.decode("utf-8-sig")
    expected = "a13929af7001ee1458c643e21a89d95758179ca139175806351c7571729eb2d6"
    preflight = {
        "handler_version": handler.get("capabilities", {}).get("handler", {}).get("version") if isinstance(handler,dict) else None,
        "site_files_api_reachable": isinstance(ping,dict),
        "index_size": len(old_index),
        "index_sha256": old_sha,
        "expected_index_sha256": expected,
        "index_hash_matches_expected": old_sha == expected,
        "database_configured": caps.get("features",{}).get("database") is True,
        "database_modified": False,
        "site_files_modified": False
    }
    (out/"site-preflight.json").write_text(json.dumps(preflight,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"current-index.html").write_bytes(old_index)

    req = urllib.request.Request(OLD_URL, headers={"User-Agent":"Mozilla/5.0 (compatible; CloudSandboxAudit/1.0)"})
    with urllib.request.urlopen(req, timeout=40) as response:
        page_bytes = response.read(20 * 1024 * 1024 + 1)
        if len(page_bytes) > 20 * 1024 * 1024:
            raise RuntimeError("Legacy source HTML exceeds 20 MiB.")
        page_html = page_bytes.decode(response.headers.get_content_charset() or "utf-8", errors="replace")
        source_status = response.status
        source_url = response.geturl()
    (out/"legacy-source-page.html").write_text(page_html,encoding="utf-8")

    parser = TreeParser()
    parser.feed(page_html)
    heading_nodes = [
        node for node in parser.root.descendants()
        if node.tag in {"h1","h2","h3","h4","h5","h6"}
        and HEADING in re.sub(r"\s+"," ",node.text()).casefold()
    ]
    if not heading_nodes:
        raise RuntimeError("Could not locate exact 'Примеры выкупаемого оборудования' heading in live legacy HTML.")

    heading = heading_nodes[0]
    ancestor_reports = []
    candidate = None
    candidate_imgs = []
    cur = heading.parent
    level = 1
    while cur is not None and level <= 9:
        imgs = list(cur.descendants("img"))
        report = {"level":level,"tag":cur.tag,"attrs":{k:v for k,v in cur.attrs.items() if k in {"id","class","data-id","data-elementor-type","role"}},"img_count":len(imgs),"text_start":re.sub(r"\s+"," ",cur.text())[:230]}
        if imgs:
            report["images"] = [{
                "src": img.attrs.get("src"),
                "data_src": img.attrs.get("data-src"),
                "data_lazy_src": img.attrs.get("data-lazy-src"),
                "srcset": img.attrs.get("srcset"),
                "alt": img.attrs.get("alt"),
                "width": img.attrs.get("width"),
                "height": img.attrs.get("height")
            } for img in imgs[:35]]
        ancestor_reports.append(report)
        if candidate is None and 3 <= len(imgs) <= 24:
            candidate, candidate_imgs = cur, imgs
        cur = cur.parent
        level += 1

    # Select the closest ancestor that groups a genuine image collection; if none, keep image-free audit only.
    downloads = []
    if candidate is not None:
        seen = set()
        for index, img in enumerate(candidate_imgs, start=1):
            raw_candidates = [img.attrs.get("data-src"), img.attrs.get("data-lazy-src"), img.attrs.get("src")]
            raw = next((x.strip() for x in raw_candidates if isinstance(x,str) and x.strip() and not x.strip().startswith("data:")), None)
            if not raw:
                srcset = img.attrs.get("srcset","")
                if srcset:
                    raw = srcset.split(",")[-1].strip().split(" ")[0]
            if not raw:
                continue
            url = urljoin(source_url, raw)
            if url in seen:
                continue
            seen.add(url)
            parsed = urlsplit(url)
            if parsed.scheme not in {"http","https"}:
                continue
            try:
                image_req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; CloudSandboxAudit/1.0)"})
                with urllib.request.urlopen(image_req, timeout=35) as image_response:
                    content_type = image_response.headers.get("Content-Type","")
                    data = image_response.read(18 * 1024 * 1024 + 1)
                    if len(data) > 18 * 1024 * 1024:
                        downloads.append({"index":index,"url":url,"status":"skipped_too_large","bytes":len(data)})
                        continue
                    if not content_type.lower().startswith("image/"):
                        downloads.append({"index":index,"url":url,"status":"skipped_not_image","content_type":content_type})
                        continue
                    ext = {"image/jpeg":".jpg","image/png":".png","image/webp":".webp","image/gif":".gif","image/avif":".avif"}.get(content_type.split(";")[0].lower(),".img")
                    filename = f"legacy-gallery-{len(downloads)+1:02d}{ext}"
                    (out/filename).write_bytes(data)
                    downloads.append({
                        "index":index,"url":url,"filename":filename,"status":"downloaded",
                        "bytes":len(data),"content_type":content_type,
                        "alt":img.attrs.get("alt","")
                    })
            except Exception as exc:
                downloads.append({"index":index,"url":url,"status":"download_failed","error":type(exc).__name__})

    report = {
        "status":"success",
        "legacy_source_url":source_url,
        "legacy_http_status":source_status,
        "heading_found":True,
        "heading_text":re.sub(r"\s+"," ",heading.text()),
        "ancestor_candidates":ancestor_reports,
        "selected_collection_level": candidate_reports_level(ancestor_reports,candidate) if candidate is not None else None,
        "downloaded_images":downloads,
        "site_preflight":preflight,
        "site_files_modified":False,
        "database_modified":False
    }
    (out/"legacy-gallery-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("LEGACY_GALLERY_AUDIT=SUCCESS")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0

def candidate_reports_level(reports, candidate):
    for item in reports:
        if item["tag"] == candidate.tag and item["img_count"] == len(list(candidate.descendants("img"))) and item["attrs"] == {k:v for k,v in candidate.attrs.items() if k in {"id","class","data-id","data-elementor-type","role"}}:
            return item["level"]
    return None

if __name__=="__main__":
    raise SystemExit(main())
