from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
result={}
for path in ["app/views/partials/gallery-content.php","assets/js/gallery-lightbox.js","assets/css/site.css","assets/css/homepage-legacy.css","sitemap.xml"]:
    raw=api.read_bytes(path).decode("utf-8-sig",errors="replace")
    if path.endswith("site.css"):
        lines=raw.splitlines()
        result[path]="\n".join(lines[:240])
    elif path.endswith("homepage-legacy.css"):
        lines=raw.splitlines()
        hits=[i for i,line in enumerate(lines) if ".city-page-" in line or ".city-equipment" in line or ":root" in line or ".container" in line]
        keep=set()
        for i in hits:
            keep.update(range(max(0,i-2),min(len(lines),i+10)))
        result[path]="\n".join(lines[i] for i in sorted(keep))
    elif path=="sitemap.xml":
        result[path]="\n".join(line for line in raw.splitlines() if "elektrostal" in line.lower() or "sitemap" in line.lower())
    else:
        result[path]=raw
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"gallery-and-style-reference.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
for k,v in result.items():
 print("\\n### "+k+"\\n"+v[:16000])
print("TASK_FINISHED")
