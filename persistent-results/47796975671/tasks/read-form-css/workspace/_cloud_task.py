from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
result={}
raw=api.read_bytes("send-mail.php").decode("utf-8-sig",errors="replace")
lines=raw.splitlines()
hits=[i for i,line in enumerate(lines) if any(s in line.lower() for s in ["form_type","equipment_quote","consent","attachments","company_website","source_page","city","model","condition"])]
keep=set()
for i in hits:
 keep.update(range(max(0,i-3),min(len(lines),i+5)))
result["send_mail_excerpt"]="\n".join(f"{i+1}: {lines[i]}" for i in sorted(keep))
result["css_files"]=api.list_dir("assets/css",limit=200,cursor=0)
result["views_entries"]=api.list_dir("app/views",limit=100,cursor=0)
result["old_index_sha256"]=api.hash("elektrostal/index.php")
result["old_index_text"]=api.read_bytes("elektrostal/index.php").decode("utf-8-sig",errors="replace")
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"form-and-css-inspection.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2)[:25000])
print("TASK_FINISHED")
