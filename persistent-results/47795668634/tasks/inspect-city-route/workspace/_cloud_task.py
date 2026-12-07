from __future__ import annotations
import json, os, sys, urllib.request, urllib.error
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
result = {}
for path in ["elektrostal/index.php","aprelevka/index.php","index.php"]:
    raw = api.read_bytes(path)
    result[path] = raw.decode("utf-8-sig", errors="replace")
result["app_tree"] = api.walk("app", limit=300, max_depth=4, max_entries=1500, include_hidden=False)
try:
    req = urllib.request.Request("https://prom-skupka.ru/elektrostal/", headers={"User-Agent":"Mozilla/5.0 (compatible; CloudSandboxCheck/1.0)"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        body=resp.read(1_000_000).decode("utf-8", errors="replace")
        result["live_http"]={"status":resp.status,"final_url":resp.geturl(),"content_type":resp.headers.get("Content-Type"),"html_sample":body[:12000]}
except Exception as exc:
    result["live_http"]={"error":type(exc).__name__,"detail":str(exc)[:300]}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"city-entry-and-app-structure.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2)[:25000])
print("TASK_FINISHED")
