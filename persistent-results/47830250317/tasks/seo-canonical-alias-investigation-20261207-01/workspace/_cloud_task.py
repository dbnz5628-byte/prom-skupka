from __future__ import annotations
import json, os, urllib.request, urllib.error
from pathlib import Path
from html.parser import HTMLParser
import sys
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
root=api.list_dir("",limit=1000)
items=root.get("items",[])
root_names=[]
for x in items:
    if isinstance(x,dict):
        root_names.append({k:x.get(k) for k in ("name","path","type","size","size_bytes","modified_at") if x.get(k) is not None})
    else:
        root_names.append(str(x))
candidate_names=[".htaccess",".htaccess0",".ht.access0","htaccess0","ht.access0"]
candidate_files={}
for name in candidate_names:
    try:
        exists=api.exists(name)
        entry={"exists":exists}
        if exists:
            st=api.stat(name)
            entry["stat"]={k:st.get(k) for k in ("type","size","size_bytes","sha256","modified_at") if st.get(k) is not None}
            if name in (".htaccess0",".ht.access0","htaccess0","ht.access0") and (entry["stat"].get("size_bytes",entry["stat"].get("size",0)) or 0)<=32768:
                raw=api.read_bytes(name)
                entry["content_utf8"]=raw.decode("utf-8-sig",errors="replace")[:16000]
        candidate_files[name]=entry
    except Exception as e:
        candidate_files[name]={"error":type(e).__name__+": "+str(e)[:250]}

class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.canonical=[]; self.title=[]; self.cur=None; self.robots=""
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t=="title": self.cur="title"
        if t=="link" and "canonical" in (a.get("rel") or "").lower().split(): self.canonical.append(a.get("href",""))
        if t=="meta" and (a.get("name") or "").lower()=="robots": self.robots=a.get("content","")
    def handle_endtag(self,t):
        if t=="title" and self.cur=="title": self.cur=None
    def handle_data(self,d):
        if self.cur=="title": self.title.append(d)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl): return None
opener=urllib.request.build_opener(NoRedirect)
aliases=["https://prom-skupka.ru/","http://prom-skupka.ru/","https://www.prom-skupka.ru/","http://www.prom-skupka.ru/","https://prom-skupka.ru/index.html","https://prom-skupka.ru/index.php"]
alias_meta={}
for url in aliases:
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"PromSkupka-Canonical-Alias-Check/1.0"})
        with opener.open(req,timeout=25) as r:
            body=r.read(800000)
            p=P(); p.feed(body.decode("utf-8-sig",errors="replace"))
            alias_meta[url]={"status":r.status,"final_url":r.geturl(),"canonical":p.canonical,"robots":p.robots,"title":" ".join("".join(p.title).split())}
    except urllib.error.HTTPError as e:
        alias_meta[url]={"status":e.code,"location":e.headers.get("Location")}
    except Exception as e: alias_meta[url]={"error":type(e).__name__+": "+str(e)[:220]}

robots=api.read_bytes("robots.txt").decode("utf-8-sig",errors="replace")
summary={
 "root_listing":root_names,
 "htaccess_candidates":candidate_files,
 "alias_canonical_metadata":alias_meta,
 "robots_txt":robots[:12000],
 "database_modified":False,
 "site_files_modified":False
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"seo-canonical-alias-investigation.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
