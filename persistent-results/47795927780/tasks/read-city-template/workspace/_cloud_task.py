from __future__ import annotations
import json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
result={}
for path in ["app/views/city-page.php","app/config/cities.php","app/views/header.php","app/views/footer.php","app/views/partials/equipment-request-form.php"]:
    raw=api.read_bytes(path).decode("utf-8-sig",errors="replace")
    if path=="app/config/cities.php":
        lines=raw.splitlines()
        hits=[i for i,line in enumerate(lines) if "elektrostal" in line.lower() or "электросталь" in line.lower()]
        keep=set()
        for i in hits:
            keep.update(range(max(0,i-5),min(len(lines),i+14)))
        raw="\n".join(f"{i+1}: {lines[i]}" for i in sorted(keep))
    result[path]=raw
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"city-template-and-config.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
for k,v in result.items():
 print("\\n### "+k+"\\n"+v[:18000])
print("TASK_FINISHED")
