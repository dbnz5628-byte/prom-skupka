import os,sys,json,urllib.request,urllib.error,re,concurrent.futures
from pathlib import Path
from html.parser import HTMLParser
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
urls=["https://prom-skupka.ru/","https://prom-skupka.ru/elektrostal/","https://prom-skupka.ru/balashiha/","https://prom-skupka.ru/equipment/"]
def fetch(url):
 req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; MetrikaInstallCheck/1.0)"})
 try:
  with urllib.request.urlopen(req,timeout=30) as r:
   return {"url":url,"status":r.status,"html":r.read(5*1024*1024).decode("utf-8-sig","replace")}
 except Exception as e:
  return {"url":url,"status":getattr(e,"code",None),"error":type(e).__name__+": "+str(e),"html":""}
class P(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=False); self.in_head=False; self.in_body=False; self.head_scripts=[]; self.body_noscript=0; self.noscript_before_header=False; self.scripts=[]; self.noscript_src=[]; self.seen_header=False
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t=="head": self.in_head=True
  if t=="body": self.in_body=True
  if t=="script":
   if self.in_head: self.head_scripts.append(a)
   self.scripts.append(a)
  if t=="noscript" and self.in_body and not self.seen_header: self.body_noscript+=1; self.noscript_before_header=True
  if t=="img" and a.get("src","").endswith("/watch/114928292"): self.noscript_src.append(a.get("src"))
  if t=="header": self.seen_header=True
 def handle_endtag(self,t):
  if t=="head": self.in_head=False
  if t=="body": self.in_body=False
results=[]
for item in map(fetch,urls):
 p=P(); p.feed(item["html"])
 counter_scripts=[s for s in p.head_scripts if s.get("src","").startswith("https://mc.yandex.ru/metrika/tag.js?id=114928292")]
 inline=[s for s in p.head_scripts if "ym(114928292, 'init'" in item["html"]]
 # Position ordering based on the raw source.
 checks={
  "http_200":item["status"]==200,
  "one_counter_external_script_in_head":len(counter_scripts)==1,
  "init_call_once_in_head":len(re.findall(r"ym\(114928292,\s*'init'",item["html"]))==1,
  "noscript_after_body_before_header":p.body_noscript==1 and p.noscript_before_header,
  "noscript_pixel_once":len(p.noscript_src)==1,
  "counter_id_not_duplicated_in_body_script":sum(1 for s in p.scripts if s.get("src","").startswith("https://mc.yandex.ru/metrika/"))==1
 }
 results.append({"url":item["url"],"status":item["status"],"checks":checks,"passed":all(checks.values())})
# Browser test, with Metrika remote JS and pixel blocked to avoid generating artificial page views.
browser={"available":False,"error":None,"checks":[]}
try:
 from playwright.sync_api import sync_playwright
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel="msedge",headless=True)
  for url in urls[:3]:
   p=b.new_page(viewport={"width":390,"height":844})
   p.route("https://mc.yandex.ru/**",lambda route:route.abort())
   for w in (390,1440):
    p.set_viewport_size({"width":w,"height":900})
    p.goto(url,wait_until="domcontentloaded",timeout=60000)
    vals=p.evaluate("""() => ({
      width:innerWidth,documentWidth:document.documentElement.scrollWidth,
      headCounterScripts:[...document.head.querySelectorAll('script[src]')].filter(s=>s.src.includes('mc.yandex.ru/metrika/tag.js?id=114928292')).length,
      initCount:(document.head.innerHTML.match(/ym\\(114928292,\\s*'init'/g)||[]).length,
      noscriptCount:document.body.innerHTML.includes('/watch/114928292')?1:0,
      bodyStart:document.body.firstElementChild?.outerHTML.slice(0,200) ?? null,
      noOverflow:document.documentElement.scrollWidth===innerWidth
    })""")
    browser["checks"].append({"url":url,"viewport":w,**vals})
   p.close()
  b.close()
 browser["available"]=True
except Exception as e: browser["error"]=type(e).__name__+": "+str(e)
summary={
 "pages_checked":len(results),
 "all_http_200":all(x["status"]==200 for x in results),
 "all_server_html_checks_pass":all(x["passed"] for x in results),
 "server_results":results,
 "browser":browser,
 "database_modified":False
}
(out/"metrika-live-verification.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
if not summary["all_http_200"] or not summary["all_server_html_checks_pass"] or not browser.get("available") or not all(x.get("noOverflow") and x.get("headCounterScripts")==1 and x.get("initCount")==1 and x.get("noscriptCount")==1 for x in browser["checks"]):
 raise RuntimeError("Live page verification for Yandex Metrika did not pass.")
