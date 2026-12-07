import os,sys,json
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
paths=[
 "app/views/city-page.php","app/config/cities.php","app/config/site.php",
 "app/views/partials/service-area.php","app/views/partials/quote-form.php",
 "assets/css/elektrostal-city.css","assets/css/site-expansion.css",
 "assets/css/site.css","assets/css/responsive.css",".htaccess",
 "app/bootstrap.php"
]
report={}
for path in paths:
 try:
  b=api.read_bytes(path); text=b.decode("utf-8-sig")
  name=path.replace("/","__")+".txt"
  (out/name).write_text(text,encoding="utf-8")
  report[path]={"bytes":len(b),"artifact":name,"text":text}
 except Exception as e:
  report[path]={"error":type(e).__name__+": "+str(e)}
(out/"generic-city-source.json").write_text(json.dumps({k:{kk:vv for kk,vv in v.items() if kk!="text"} for k,v in report.items()},ensure_ascii=False,indent=2),encoding="utf-8")
for path,data in report.items():
 print("\n###",path,"###")
 if "text" in data: print(data["text"][:45000])
 else: print(data["error"])
