from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)

caps = api.capabilities(refresh=True)
root = api.list_dir("", limit=1000)
items = root.get("items", [])
root_entries = []
for item in items:
    if isinstance(item, dict):
        root_entries.append({
            "name": item.get("name"),
            "path": item.get("path"),
            "type": item.get("type") or item.get("kind"),
            "size": item.get("size"),
        })

selected = {}
for path in ("index.html", "index.php", ".htaccess"):
    try:
        if api.exists(path):
            stat = api.stat(path)
            fp = api.hash(path)
            selected[path] = {
                "exists": True,
                "size": stat.get("size"),
                "sha256": fp.get("sha256"),
                "type": stat.get("type") or stat.get("kind"),
            }
        else:
            selected[path] = {"exists": False}
    except Exception as exc:
        selected[path] = {"check_error": type(exc).__name__}

protected = {}
for path in ("cloud-agent/handler.php", "cloud-agent/handler_security.php", "cloud-agent/updater.php"):
    try:
        if api.exists(path):
            stat = api.stat(path)
            fp = api.hash(path)
            protected[path] = {
                "exists": True,
                "size": stat.get("size"),
                "sha256": fp.get("sha256"),
            }
        else:
            protected[path] = {"exists": False}
    except Exception as exc:
        protected[path] = {"check_error": type(exc).__name__}

report = {
    "status": "success",
    "handler_version": caps.get("handler_version") or caps.get("version"),
    "site_files_api_reachable": True,
    "features": caps.get("features"),
    "root_entries": root_entries,
    "root_selected_files": selected,
    "protected_handler_fingerprints": protected,
    "php_preview_target": "php-site-preview/",
    "protected_paths_will_not_be_written": [
        "/cloud-agent/",
        "/config/",
        "/",
        "/index.html",
        "/index.php",
        "/.htaccess"
    ],
    "database_modified": False,
    "site_files_modified": False,
    "credentials_emitted": False
}
(artifacts / "php-site-preflight.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("PHP_SITE_PREFLIGHT=SUCCESS")
print(json.dumps(report, ensure_ascii=False, indent=2))
