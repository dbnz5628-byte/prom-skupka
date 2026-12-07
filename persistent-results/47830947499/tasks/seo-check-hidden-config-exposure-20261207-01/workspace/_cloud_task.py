from __future__ import annotations
import json, os, urllib.request, urllib.error
from pathlib import Path
BASE="https://prom-skupka.ru"
paths=[
 "/.htaccess0",
 "/.htaccess",
 "/storage/backups/",
 "/storage/backups/seo-technical-files-20261207/root-htaccess-before-canonical-redirects.bak",
 "/config/",
 "/app/config/",
 "/php-site-preview/",
]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl): return None
opener=urllib.request.build_opener(NoRedirect)
results={}
for path in paths:
    url=BASE+path
    req=urllib.request.Request(url,headers={"User-Agent":"PromSkupka-PrivatePath-Audit/1.0"})
    try:
        with opener.open(req,timeout=20) as r:
            body=r.read(1200)
            results[path]={"status":r.status,"content_type":r.headers.get("Content-Type"),
                           "body_bytes_sampled":len(body),"location":r.headers.get("Location")}
    except urllib.error.HTTPError as e:
        body=e.read(1200)
        results[path]={"status":e.code,"content_type":e.headers.get("Content-Type"),
                       "body_bytes_sampled":len(body),"location":e.headers.get("Location")}
    except Exception as e:
        results[path]={"error":type(e).__name__+": "+str(e)[:200]}
summary={"paths":results,"database_modified":False,"site_files_modified":False}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"private-config-public-access-check.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
