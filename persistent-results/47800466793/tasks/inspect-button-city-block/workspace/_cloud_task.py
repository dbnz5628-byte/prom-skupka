from __future__ import annotations
import json, os, sys, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
result={}
for path in ["app/views/partials/service-area.php","assets/css/elektrostal-city.css","assets/css/site-expansion.css","app/views/city-pages/elektrostal.php"]:
 result[path]=api.read_bytes(path).decode("utf-8-sig",errors="replace")
edge_candidates=[
 os.environ.get("PROGRAMFILES(X86)","") + r"\\Microsoft\\Edge\\Application\\msedge.exe",
 os.environ.get("PROGRAMFILES","") + r"\\Microsoft\\Edge\\Application\\msedge.exe",
 r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
 r"C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
]
from pathlib import Path
edge=next((x for x in edge_candidates if x and Path(x).exists()),None)
if not edge: raise RuntimeError("Microsoft Edge executable not available for current page measurement")
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,executable_path=edge)
 for width in [390,1440]:
  page=browser.new_page(viewport={"width":width,"height":1000},device_scale_factor=1)
  page.goto("https://prom-skupka.ru/elektrostal/",wait_until="networkidle",timeout=60000)
  result[f"browser_{width}"]=page.evaluate("""() => {
   const b=document.querySelector('.electro-city-form .site-quote-submit');
   const cs=getComputedStyle(b), r=b.getBoundingClientRect();
   const section=document.querySelector('.service-area');
   return {
    buttonRect:{width:r.width,height:r.height},
    buttonStyle:{minHeight:cs.minHeight,height:cs.height,padding:cs.padding,fontSize:cs.fontSize,lineHeight:cs.lineHeight,display:cs.display,alignItems:cs.alignItems},
    serviceAreaPresent:!!section,
    serviceAreaText:section?section.innerText.slice(0,700):null,
    serviceAreaLinks:section?section.querySelectorAll('a[href]').length:0,
    serviceAreaBottom:section?Math.round(section.getBoundingClientRect().bottom+window.scrollY):null,
    pageHeight:document.documentElement.scrollHeight
   };
  }""")
  page.close()
 browser.close()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"button-and-city-block-inspection.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
for k,v in result.items():
 if k.startswith("browser_"): print(k,json.dumps(v,ensure_ascii=False))
print("TASK_FINISHED")
