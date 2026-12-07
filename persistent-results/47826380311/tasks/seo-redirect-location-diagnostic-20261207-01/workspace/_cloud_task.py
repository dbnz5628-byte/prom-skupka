from __future__ import annotations
import json, urllib.request, urllib.error
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
opener=urllib.request.build_opener(NoRedirect)
urls=[
 "https://prom-skupka.ru/",
 "https://prom-skupka.ru/cloud-agent/handler.php",
 "http://prom-skupka.ru/",
 "https://www.prom-skupka.ru/",
]
out={}
for url in urls:
    req=urllib.request.Request(url,headers={"User-Agent":"CloudSandbox-Redirect-Probe/1.0"})
    try:
        with opener.open(req,timeout=20) as r:
            out[url]={"status":r.status,"final_url":r.geturl(),"location":r.headers.get("Location"),"server":r.headers.get("Server")}
    except urllib.error.HTTPError as e:
        out[url]={"status":e.code,"location":e.headers.get("Location"),"server":e.headers.get("Server"),
                  "content_type":e.headers.get("Content-Type"),"body":e.read(500).decode("utf-8",errors="replace")}
    except Exception as e: out[url]={"error":type(e).__name__+": "+str(e)[:250]}
print(json.dumps(out,ensure_ascii=False,indent=2))
