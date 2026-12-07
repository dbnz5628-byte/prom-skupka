from __future__ import annotations
import json, os, sys
from pathlib import Path
from urllib.parse import urljoin
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
root=api.list_dir("",limit=1000)
def names(path):
    try:
        x=api.list_dir(path,limit=1000)
        return [{"name":i.get("name"),"path":i.get("path"),"type":i.get("type") or i.get("kind")} for i in x.get("items",[]) if isinstance(i,dict)]
    except Exception as e:
        return {"error":type(e).__name__}
preview_files=[]; queue=["php-site-preview"]; dirs=[]
while queue:
    d=queue.pop(0)
    for it in names(d):
        if isinstance(it,dict) and it.get("type")=="directory":
            dirs.append(it.get("path") or d+"/"+it.get("name")); queue.append(it.get("path") or d+"/"+it.get("name"))
        elif isinstance(it,dict):
            preview_files.append(it.get("path") or d+"/"+it.get("name"))
dest=[]
for p in preview_files:
    rel=p[len("php-site-preview/"):]
    dest.append({"preview":p,"destination":rel})
existing=set()
for item in root.get("items",[]):
    if isinstance(item,dict):
        existing.add(item.get("name") or item.get("path"))
checks={}
for d in ["assets","assets/css","assets/js","app","about","equipment","services","prices","gallery","geography","contacts","privacy-policy","personal-data-consent","site-owner-info","storage","uploads"]:
    checks[d]=names(d) if d in existing else {"exists":False}
hashes={}
for p in ["index.html","cloud-agent/updater.php"]:
    hashes[p]=api.hash(p)
caps=api.capabilities(refresh=True)
chrome=Path(os.environ.get("ProgramFiles",r"C:\\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
http={}
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=str(chrome),headless=True)
    page=browser.new_page()
    for u in ["https://prom-skupka.ru/","https://prom-skupka.ru/php-site-preview/"]:
        resp=page.goto(u,wait_until="domcontentloaded",timeout=45000)
        http[u]={"status":resp.status if resp else None,"title":page.title()}
    browser.close()
report={"status":"success","root_items":[{"name":i.get("name"),"path":i.get("path"),"type":i.get("type") or i.get("kind")} for i in root.get("items",[]) if isinstance(i,dict)],"root_has_more":root.get("has_more"),"preview_file_count":len(preview_files),"preview_directory_count":len(dirs),"preview_files":preview_files,"destination_root_collisions":sorted(set(p["destination"].split("/")[0] for p in dest)&existing),"target_dir_inventory":checks,"hashes":hashes,"capabilities":caps.get("features") or caps.get("available_features"),"http":http,"database_modified":False,"site_files_modified":False}
(art/"root-php-migration-readonly-inventory.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
