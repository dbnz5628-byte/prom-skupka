import os,sys,json,re
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
paths=["","app","app/views","app/views/city-pages","app/config","app/controllers","balashiha","noginsk","podolsk","elektrostal","geography","config"]
listing={}
for path in paths:
    try:
        listing[path]=api.list_dir(path,limit=500)
    except Exception as e:
        listing[path]={"error":type(e).__name__+": "+str(e)}
candidate_files=[
 "app/config/cities.php","app/views/city-pages/default.php","app/views/city-pages/city.php",
 "app/views/city-pages/generic.php","app/views/city-pages/index.php",
 "app/views/city-pages/elektrostal.php","app/views/content-page.php",
 "app/views/partials/service-area.php","app/views/header.php",
 "index.php","balashiha/index.php","noginsk/index.php","podolsk/index.php",
 "elektrostal/index.php","geography/index.php","config/cities.php"
]
files={}
for path in candidate_files:
    try:
        b=api.read_bytes(path)
        s=b.decode("utf-8-sig")
        files[path]={"bytes":len(b),"text":s}
        (out/(path.replace("/","__")+".txt")).write_text(s,encoding="utf-8")
    except Exception as e:
        files[path]={"error":type(e).__name__+": "+str(e)}
report={"listing":listing,"files":files}
(out/"city-pages-architecture.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
# Print inventories, city count and files content summaries only.
for path,data in listing.items():
    items=data.get("items",[]) if isinstance(data,dict) else []
    print("DIR",path,"total",data.get("total"),"items",[(x.get("name"),x.get("type")) for x in items[:300]])
for path,data in files.items():
    if "text" in data:
        print("\nFILE",path,"bytes",data["bytes"],"\n",data["text"][:15000])
    else:
        print("FILE",path,"ERROR",data["error"])
