from __future__ import annotations
import hashlib, json, os, struct, sys, urllib.request
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
entries = api.walk_all("", max_depth=4, max_entries=5000, include_hidden=False)
normal = []
for item in entries:
    if isinstance(item, dict):
        path = item.get("path") or item.get("name")
        if isinstance(path, str):
            normal.append({
                "path": path,
                "type": item.get("type"),
                "is_dir": item.get("is_dir"),
                "size": item.get("size")
            })
live_index = api.read_bytes("index.html")
live_hash = hashlib.sha256(live_index).hexdigest()

def jpeg_size(data: bytes):
    if not data.startswith(b"\xff\xd8"):
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xff:
            i += 1
            continue
        while i < len(data) and data[i] == 0xff:
            i += 1
        if i >= len(data):
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            continue
        if i + 2 > len(data):
            break
        length = int.from_bytes(data[i:i+2], "big")
        if marker in (0xC0,0xC1,0xC2,0xC3,0xC5,0xC6,0xC7,0xC9,0xCA,0xCB,0xCD,0xCE,0xCF):
            if i + 7 <= len(data):
                h = int.from_bytes(data[i+3:i+5], "big")
                w = int.from_bytes(data[i+5:i+7], "big")
                return [w,h]
        if length < 2:
            break
        i += length
    return None

art = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
img_dir = art / "legacy-equipment"
img_dir.mkdir(parents=True, exist_ok=True)
images = []
for n in range(1,7):
    url = f"https://promskupka.ru/images/event_{n}.jpg"
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; CloudSandbox/1.0)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
        content_type = resp.headers.get("Content-Type","")
        status = resp.status
    if status != 200 or not content_type.lower().startswith("image/jpeg") or not data.startswith(b"\xff\xd8") or len(data) < 5000:
        raise RuntimeError(f"Unexpected legacy image response for event_{n}: status={status}, type={content_type}, bytes={len(data)}")
    name = f"equipment-{n:02d}.jpg"
    (img_dir / name).write_bytes(data)
    images.append({
        "source_url": url,
        "saved_as": name,
        "http_status": status,
        "content_type": content_type,
        "bytes": len(data),
        "dimensions": jpeg_size(data),
        "sha256": hashlib.sha256(data).hexdigest()
    })

report = {
    "status":"success",
    "handler_version":"2.5.0",
    "site_files_api_reachable":True,
    "database_modified":False,
    "site_files_modified":False,
    "live_index":{"path":"index.html","bytes":len(live_index),"sha256":live_hash},
    "site_entries":normal,
    "legacy_image_downloads":images
}
(art / "catalog-source-audit.json").write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
print("CATALOG_SOURCE_AUDIT=SUCCESS")
print(json.dumps(report,ensure_ascii=True,indent=2))
