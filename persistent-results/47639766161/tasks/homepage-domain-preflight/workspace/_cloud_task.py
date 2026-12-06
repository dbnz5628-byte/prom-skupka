from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
root = api.list_dir("", limit=500)
items = api.walk_all("", limit=500, max_depth=1, max_entries=5000, include_hidden=True)
root_files = []
for item in items:
    if not isinstance(item, dict):
        continue
    path = item.get("path") or ""
    if not path or "/" in path or path in {"config", "cloud-agent"}:
        continue
    typ = item.get("type") or item.get("kind")
    if typ == "file":
        root_files.append({"path": path, "size": item.get("size"), "modified_at": item.get("modified_at")})

special = {}
for path in [".htaccess", "web.config"]:
    try:
        data = api.read_bytes(path)
        # These are routing-only files; limit report output and do not read config/ or application secrets.
        text = data[:12000].decode("utf-8", errors="replace")
        special[path] = {"exists": True, "size": len(data), "text": text}
    except Exception as exc:
        special[path] = {"exists": False, "error_type": type(exc).__name__}

indexes = {}
for path in ["index.html", "index.htm", "index.php", "default.html", "default.php"]:
    try:
        stat = api.stat(path)
        indexes[path] = {"exists": True, "size": stat.get("size"), "sha256": stat.get("sha256")}
    except Exception as exc:
        indexes[path] = {"exists": False, "error_type": type(exc).__name__}

result = {
    "status": "success",
    "site_domain": "prom-skupka.ru",
    "root_directories": [{"name": i.get("name"), "path": i.get("path"), "type": i.get("type")} for i in root.get("items", []) if isinstance(i, dict)],
    "root_files": root_files,
    "routing_files": special,
    "index_candidates": indexes,
    "site_files_modified": False,
    "database_modified": False,
    "credentials_emitted": False,
}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "homepage-domain-preflight.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("HOMEPAGE_DOMAIN_PREFLIGHT=SUCCESS")
print(json.dumps(result, ensure_ascii=False, indent=2))
