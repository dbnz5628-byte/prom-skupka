from __future__ import annotations
import json, os, shutil, urllib.request, urllib.error
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE="https://prom-skupka.ru"
urls=[
 "http://prom-skupka.ru/","https://www.prom-skupka.ru/","http://www.prom-skupka.ru/",
 BASE+"/index.html",BASE+"/index.php",BASE+"/services/index.php",
 BASE+"/php-site-preview/",BASE+"/app/bootstrap.php",BASE+"/app/config/pages.php",
 BASE+"/config/site.php",BASE+"/storage/backups/seo-technical-files-20261207/app__views__header.php.bak",
]
redirects={}
for url in urls:
 req=urllib.request.Request(url,headers={"User-Agent":"PromSkupka-Canonical-Audit/1.0"})
 try:
  with urllib.request.urlopen(req,timeout=25) as r:
   b=r.read(100000)
   redirects[url]={"status":r.status,"final_url":r.geturl(),"content_type":r.headers.get("Content-Type"),
                  "x_robots_tag":r.headers.get("X-Robots-Tag"),"meta_noindex":b"noindex" in b.lower()[:20000]}
 except urllib.error.HTTPError as e:
  redirects[url]={"status":e.code,"final_url":e.geturl(),"content_type":e.headers.get("Content-Type")}
 except Exception as e:
  redirects[url]={"error":type(e).__name__+": "+str(e)[:200]}

browser_result={"status":"not_run"}
candidates=[
 r"C:\Program Files\Google\Chrome\Application\chrome.exe",
 r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
 r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
installed=[p for p in candidates if Path(p).exists()]
if installed:
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(headless=True,executable_path=installed[0])
   checks={}
   for path in ["/sitemap.html","/"]:
    page=browser.new_page(viewport={"width":390,"height":844})
    page.route("https://mc.yandex.ru/**",lambda route: route.abort())
    response=page.goto(BASE+path,wait_until="domcontentloaded",timeout=45000)
    mobile=page.evaluate("({w:innerWidth,sw:document.documentElement.scrollWidth})")
    page.set_viewport_size({"width":1440,"height":900})
    desktop=page.evaluate("({w:innerWidth,sw:document.documentElement.scrollWidth})")
    checks[path]={"status":response.status if response else None,"mobile":mobile,"desktop":desktop,
                  "no_horizontal_overflow":mobile["sw"]<=mobile["w"] and desktop["sw"]<=desktop["w"]}
    page.close()
   browser.close()
  browser_result={"status":"success","executable":installed[0],"checks":checks}
 except Exception as e:
  browser_result={"status":"unavailable","installed_candidates":installed,"error":type(e).__name__+": "+str(e)[:350]}
else:
 browser_result={"status":"not_run","reason":"No system Chrome or Edge executable is present in this runner."}
summary={"domain_variants_and_private_paths":redirects,"browser_responsive_check":browser_result}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
(art/"seo-canonical-and-security-check.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
