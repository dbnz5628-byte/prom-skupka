from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
items = api.walk_all("", limit=250, max_depth=5, max_entries=10000, include_hidden=False)
visible = []
for item in items:
    if not isinstance(item, dict):
        continue
    path = item.get("path") or ""
    if path == "config" or path.startswith("config/"):
        continue
    visible.append({
        "path": path,
        "type": item.get("type") or item.get("kind"),
        "size": item.get("size"),
    })
result = {"status":"success","visible_tree_without_config":visible,"entry_count":len(visible),"site_files_modified":False,"database_modified":False,"credentials_emitted":False}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out/"document-root-discovery.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print("DOCUMENT_ROOT_DISCOVERY=SUCCESS")
print(json.dumps(result,ensure_ascii=False,indent=2))
