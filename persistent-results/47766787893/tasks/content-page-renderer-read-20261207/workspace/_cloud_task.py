from __future__ import annotations
import hashlib,json,os
from pathlib import Path
import sys
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
paths=["app/views/content-page.php","app/views/header.php","app/views/footer.php","app/bootstrap.php","app/config/pages.php","app/views/homepage-legacy-content.php","app/views/homepage-legacy-scripts.php"]
meta={}
for path in paths:
 data=api.read_bytes(path)
 name=path.replace("/","__")+".txt"
 (out/name).write_bytes(data)
 text=data.decode("utf-8-sig","replace")
 meta[path]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"artifact":name,"source":text}
report={"status":"success","files":meta,"site_files_modified":False,"database_modified":False,"credentials_emitted":False}
(out/"content-page-renderer-readonly.json").write_text(json.dumps({k:{kk:vv for kk,vv in v.items() if kk!="source"} for k,v in meta.items()},ensure_ascii=False,indent=2),encoding="utf-8")
for path,item in meta.items():
 print("\\n===== "+path+" =====")
 print(item["source"][:22000])
print("\\nCONTENT_PAGE_RENDERER_AUDIT=SUCCESS")
