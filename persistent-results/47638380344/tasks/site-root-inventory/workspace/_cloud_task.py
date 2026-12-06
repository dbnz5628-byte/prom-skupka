from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
root = api.list_dir("", limit=250)
items = root.get("items", [])
safe_items = []
for item in items:
    if isinstance(item, dict):
        safe_items.append({
            "name": item.get("name"),
            "path": item.get("path"),
            "type": item.get("type") or item.get("kind"),
            "size": item.get("size"),
        })

candidates = {}
for path in ["index.html", "index.htm", "index.php", "default.html", "default.php"]:
    try:
        candidates[path] = api.stat(path)
    except Exception as exc:
        candidates[path] = {"exists": False, "error_type": type(exc).__name__}

backup_info = None
try:
    b = api.backup_list(limit=10)
    backup_info = {
        "items": b.get("items", [])[:10],
        "has_more": b.get("has_more"),
    }
except Exception as exc:
    backup_info = {"error_type": type(exc).__name__, "message": str(exc)[:300]}

result = {
    "status": "success",
    "root_items": safe_items,
    "root_has_more": root.get("has_more"),
    "candidate_index_files": candidates,
    "recent_site_backups": backup_info,
    "site_files_modified": False,
    "database_modified": False,
    "credentials_emitted": False,
}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "site-root-inventory.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("SITE_ROOT_INVENTORY=SUCCESS")
print(json.dumps(result, ensure_ascii=False, indent=2))
