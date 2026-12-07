from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
result={}
for path in ["send-mail.php","app/bootstrap.php","assets/css/responsive.css"]:
    raw=api.read_bytes(path).decode("utf-8-sig",errors="replace")
    if path=="send-mail.php":
        lines=raw.splitlines()
        hits=[i for i,line in enumerate(lines) if any(s in line.lower() for s in ["form_type","equipment_quote","consent","attachments","company_website","source_page","city","model","condition"])]
        keep=set()
        for i in hits:
            keep.update(range(max(0,i-3),min(len(lines),i+5)))
        raw="\n".join(f"{i+1}: {lines[i]}" for i in sorted(keep))
    elif path=="app/bootstrap.php":
        lines=raw.splitlines()
        hits=[i for i,line in enumerate(lines) if "function h" in line or "function preview_url" in line or "PROM_PREVIEW_BOOTSTRAPPED" in line]
        keep=set()
        for i in hits:
            keep.update(range(max(0,i-3),min(len(lines),i+12)))
        raw="\n".join(f"{i+1}: {lines[i]}" for i in sorted(keep))
    else:
        raw=raw[:10000]
    result[path]=raw
result["target_file_exists"]={
  "city_template":api.exists("app/views/city-pages/elektrostal.php"),
  "city_stylesheet":api.exists("assets/css/elektrostal-city.css"),
  "city_index":api.exists("elektrostal/index.php"),
}
result["city_index_sha256"]=api.hash("elektrostal/index.php")
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"mail-handler-and-target-check.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
for k,v in result.items():
 print("\\n### "+k+"\\n"+(json.dumps(v,ensure_ascii=False,indent=2) if isinstance(v,dict) else v))
print("TASK_FINISHED")
