from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
root = api.list_dir("", limit=200)
stat = api.stat("index.html")
remote_hash = api.hash("index.html")
body = api.read_bytes("index.html")
local_hash = hashlib.sha256(body).hexdigest()
if local_hash != remote_hash.get("sha256"):
    raise RuntimeError("Live index.html does not match Site Files API SHA-256.")
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "existing-index.html").write_bytes(body)
report = {
    "site_domain": "prom-skupka.ru",
    "document_root_listing": root,
    "index_stat": stat,
    "index_sha256": local_hash,
    "index_bytes": len(body),
    "live_index_read_verified": True,
    "credentials_emitted": False,
    "database_modified": False,
    "site_files_modified": False
}
(out / "predeployment-inspection.json").write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
print("LIVE_SITE_INSPECTION=SUCCESS")
print(json.dumps({k:v for k,v in report.items() if k != "document_root_listing"}, ensure_ascii=True, indent=2))
