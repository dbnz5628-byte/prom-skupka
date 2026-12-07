import os,sys,json,urllib.request,urllib.error,re
from pathlib import Path
from html.parser import HTMLParser
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
urls=["https://prom-skupka.ru/","https://prom-skupka.ru/elektrostal/","https://prom-skupka.ru/balashiha/","https://prom-skupka.ru/equipment/"]
def fetch(url):
 req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; MetrikaInstallCheck/1.0)"})
 try:
  with urllib.request.urlopen(req,timeout=30) as r: return {"url":url,"status":r.status,"html":r.read(5*1024*1024).decode("utf-8-sig","replace")}
 except Exception as e: return {"url":url,"status":getattr(e,"code",None),"error":type(e).__name__+": "+str(e),"html":""}
class P(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=False); self.in_head=False; self.in_body=False; self.noscript=0; self.noscript_before_header=False; self.noscript_src=[]; self.seen_header=False
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t=="head": self.in_head=True
  if t=="body": self.in_body=True
  if t=="noscript" and self.in_body and not self.seen_header:
   self.noscript+=1; self.noscript_before_header=True
  if t=="img" and a.get("src","").endswith("/watch/114928292"): self.noscript_src.append(a.get("src"))
  if t=="header": self.seen_header=True
 def handle_endtag(self,t):
  if t=="head": self.in_head=False
  if t=="body": self.in_body=False
results=[]
for item in map(fetch,urls):
 p=P(); p.feed(item["html"])
 head=item["html"].split("</head>",1)[0] if "</head>" in item["html"] else ""
 body=item["html"].split("<body>",1)[1] if "<body>" in item["html"] else ""
 checks={
  "http_200":item["status"]==200,
  "script_loader_once_in_head":head.count("https://mc.yandex.ru/metrika/tag.js?id=114928292")==1,
  "init_call_once_in_head":len(re.findall(r"ym\(114928292,\s*'init'",head))==1,
  "noscript_after_body_before_header":p.noscript==1 and p.noscript_before_header and body.find("/watch/114928292")>=0 and body.find("/watch/114928292")<body.find("<header"),
  "noscript_pixel_once":len(p.noscript_src)==1 and p.noscript_src[0]=="https://mc.yandex.ru/watch/114928292",
  "no_duplicate_loader":item["html"].count("https://mc.yandex.ru/metrika/tag.js?id=114928292")==1
 }
 results.append({"url":item["url"],"status":item["status"],"checks":checks,"passed":all(checks.values())})
# Verify that Yandex's public loader endpoint itself answers without sending a page-view beacon.
try:
 req=urllib.request.Request("https://mc.yandex.ru/metrika/tag.js?id=114928292",headers={"User-Agent":"Mozilla/5.0"})
 with urllib.request.urlopen(req,timeout=25) as r:
  remote_loader={"status":r.status,"content_type":r.headers.get("Content-Type",""),"bytes_read":len(r.read(1024))}
except Exception as e: remote_loader={"status":None,"error":type(e).__name__+": "+str(e)}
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
      counterLoaderElements:[...document.head.querySelectorAll('script[src]')].filter(s=>s.src.includes('mc.yandex.ru/metrika/tag.js?id=114928292')).length,
      initCount:(document.head.innerHTML.match(/ym\\(114928292,\\s*'init'/g)||[]).length,
      noscriptPixelCount:(document.body.innerHTML.match(/mc\\.yandex\\.ru\\/watch\\/114928292/g)||[]).length,
      firstBodyChild:document.body.firstElementChild?.outerHTML.slice(0,200) ?? null,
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
 "yandex_loader_endpoint":remote_loader,
 "browser":browser,
 "database_modified":False
}
(out/"metrika-live-verification-corrected.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
if not summary["all_http_200"] or not summary["all_server_html_checks_pass"] or remote_loader.get("status")!=200 or not browser.get("available") or not all(x.get("noOverflow") and x.get("counterLoaderElements")==1 and x.get("initCount")==1 and x.get("noscriptPixelCount")==1 for x in browser["checks"]):
 raise RuntimeError("Corrected live page verification for Yandex Metrika did not pass.")
