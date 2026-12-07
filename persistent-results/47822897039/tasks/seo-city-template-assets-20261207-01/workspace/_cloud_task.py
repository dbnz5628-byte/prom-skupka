from __future__ import annotations
import json, os, sys, urllib.request, urllib.error
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
paths=[
 "app/views/city-page.php","app/views/city-pages/elektrostal.php",
 "app/views/header.php","app/views/footer.php","app/views/content-page.php",
 "index.php","assets/event-6-hero-4k.png","assets/prom-skupka-logo-47706179164-47707262061.png",
 "assets/favicon.svg","favicon.ico","assets/css/site.css"
]
out={}
for p in paths:
 try:
  b=api.read_bytes(p)
  if p.lower().endswith((".php",".css",".svg")):
   out[p]={"size":len(b),"text":b.decode("utf-8-sig",errors="replace")[:50000]}
  else:
   out[p]={"size":len(b),"signature_hex":b[:24].hex()}
 except Exception as e: out[p]={"error":type(e).__name__+": "+str(e)[:250]}
http={}
for p in ["/assets/event-6-hero-4k.png","/assets/prom-skupka-logo-47706179164-47707262061.png","/assets/favicon.svg","/favicon.ico","/assets/favicon-32-47707262061.png","/assets/apple-touch-icon-47707262061.png"]:
 try:
  req=urllib.request.Request("https://prom-skupka.ru"+p,headers={"User-Agent":"PromSkupka-SEO-Audit/1.0"})
  with urllib.request.urlopen(req,timeout=20) as r:
   b=r.read(128)
   http[p]={"status":r.status,"content_type":r.headers.get("Content-Type"),"first_bytes":b[:24].hex()}
 except urllib.error.HTTPError as e: http[p]={"status":e.code,"content_type":e.headers.get("Content-Type")}
 except Exception as e: http[p]={"error":type(e).__name__+": "+str(e)[:200]}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
(art/"seo-city-template-and-assets.json").write_text(json.dumps({"files":out,"http":http},ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"files":{p:({"size":v.get("size"),"error":v.get("error")} if "text" not in v else {"size":v["size"],"text_excerpt":v["text"][:1500]}) for p,v in out.items()},"http":http},ensure_ascii=False,indent=2))
