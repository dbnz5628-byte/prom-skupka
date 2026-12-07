from __future__ import annotations
import json, os, hashlib
from pathlib import Path
import sys
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
backup="storage/backups/seo-technical-files-20261207/root-htaccess-before-canonical-redirects.bak"
renamed=".htaccess0"
result={"backup_path":backup,"backup_exists":api.exists(backup),"renamed_file_exists":api.exists(renamed)}
if result["backup_exists"]:
    b=api.read_bytes(backup)
    result["backup_size"]=len(b)
    result["backup_sha256"]=hashlib.sha256(b).hexdigest()
    result["backup_content_utf8"]=b.decode("utf-8-sig",errors="replace")[:8000]
if result["renamed_file_exists"]:
    c=api.read_bytes(renamed)
    result["renamed_size"]=len(c)
    result["renamed_sha256"]=hashlib.sha256(c).hexdigest()
    result["renamed_matches_backup"]=result.get("backup_sha256")==result["renamed_sha256"]
result["database_modified"]=False
result["site_files_modified"]=False
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"original-htaccess-backup-check.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
