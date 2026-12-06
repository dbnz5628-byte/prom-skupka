
from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
root = api.list_dir("", limit=300)
items = root.get("items", [])
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "root-inventory.json").write_text(json.dumps(root, ensure_ascii=False, indent=2), encoding="utf-8")
candidates = []
for item in items:
    if isinstance(item, dict):
        p = item.get("path") or item.get("name")
        if isinstance(p, str):
            candidates.append(p)
selected = None
for name in ("index.html", "index.php", "index.htm"):
    for path in candidates:
        if path == name or path.endswith("/" + name):
            selected = path
            break
    if selected:
        break
if not selected:
    raise RuntimeError("No index document found in the site root inventory.")
raw = api.read_bytes(selected)
(out / "site-index-source.html").write_bytes(raw)
report = {
    "status": "success",
    "root_items_count": len(items),
    "selected_index_path": selected,
    "index_bytes": len(raw),
    "root_has_more": root.get("has_more"),
    "site_files_modified": False,
    "database_modified": False
}
(out / "site-inspection.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("SITE_INSPECTION=SUCCESS")
print(json.dumps(report, indent=2))
