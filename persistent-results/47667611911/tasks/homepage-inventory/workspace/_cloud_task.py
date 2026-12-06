from __future__ import annotations
import json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
entries = api.walk_all("", max_depth=5, max_entries=20000, include_hidden=False)
normal = []
for item in entries:
    if isinstance(item, dict):
        path = item.get("path") or item.get("name")
        if isinstance(path, str):
            normal.append({"path": path, "type": item.get("type"), "is_dir": item.get("is_dir"), "size": item.get("size")})
pages = [x["path"] for x in normal if x["path"].split("/")[-1].lower() in {"index.html","index.htm","index.php","index.shtml","default.html","default.php"}]
styles = [x["path"] for x in normal if x["path"].lower().endswith(".css") and not any(part in x["path"].lower().split("/") for part in ("vendor","node_modules","cache"))]
chosen = pages[:8] + styles[:24]
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
snapshot_dir = out / "site-snapshot"
snapshot_dir.mkdir(exist_ok=True)
snapshots = []
for path in chosen:
    try:
        data = api.read_bytes(path)
        if len(data) > 1024 * 1024:
            snapshots.append({"path": path, "status": "skipped_over_1MiB", "size": len(data)})
            continue
        page_text = data.decode("utf-8-sig")
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", path.replace("/", "__"))
        (snapshot_dir / safe).write_text(page_text, encoding="utf-8")
        snapshots.append({"path": path, "status": "read", "size": len(data), "artifact": "site-snapshot/" + safe})
    except Exception as exc:
        snapshots.append({"path": path, "status": "read_error", "error": type(exc).__name__ + ": " + str(exc)[:300]})
summary = {
    "status": "success",
    "features": sorted(k for k,v in features.items() if v is True) if isinstance(features, dict) else [],
    "entry_count": len(normal),
    "root_page_candidates": pages,
    "stylesheet_candidates": styles,
    "snapshots": snapshots,
    "site_modified": False,
    "database_modified": False,
}
(out / "site-inventory.json").write_text(json.dumps(summary, ensure_ascii=True, indent=2), encoding="utf-8")
print("SITE_INVENTORY=SUCCESS")
print(json.dumps(summary, ensure_ascii=True, indent=2))
