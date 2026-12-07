from __future__ import annotations
import json, os, sys, re, urllib.request, urllib.error, xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
items = api.walk_all("", limit=500, max_depth=12, max_entries=100000, include_hidden=True)

def getpath(x):
    for k in ("path","relative_path","name"):
        v=x.get(k) if isinstance(x,dict) else None
        if isinstance(v,str): return v.replace("\\","/")
    return ""

def gettype(x):
    if not isinstance(x,dict): return ""
    return str(x.get("type") or x.get("kind") or x.get("entry_type") or "")

paths = [getpath(x) for x in items if getpath(x)]
root_items = [x for x in items if "/" not in getpath(x)]
wanted = {
 "robots.txt","sitemap.xml","sitemap_index.xml","sitemap-index.xml","sitemap.html",
 "sitemap.htm","sitemap.php","sitemap.xml.gz","favicon.ico","favicon.svg",
 "site.webmanifest","manifest.json","browserconfig.xml","humans.txt","security.txt",
 "ads.txt",".htaccess","web.config"
}
matched = [x for x in items if getpath(x).split("/")[-1].lower() in wanted]
inventory = {
 "count":len(items),
 "root_entries":items and root_items,
 "matched_seo_and_root_files":matched,
 "all_paths":paths
}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
(art/"site-file-inventory.json").write_text(json.dumps(inventory,ensure_ascii=False,indent=2),encoding="utf-8")

# Read the current contents of top-level SEO/control files and the website entrypoint.
contents={}
for x in matched:
    p=getpath(x)
    if p in contents: continue
    try:
        raw=api.read_bytes(p)
        if len(raw) <= 2*1024*1024:
            contents[p]={"size_bytes":len(raw),"text":raw.decode("utf-8-sig",errors="replace")[:200000]}
        else:
            contents[p]={"size_bytes":len(raw),"text":"[omitted: file over 2 MiB]"}
    except Exception as e:
        contents[p]={"read_error":type(e).__name__+": "+str(e)[:300]}
(art/"seo-file-contents.json").write_text(json.dumps(contents,ensure_ascii=False,indent=2),encoding="utf-8")

# Public HTTP checks (GET, not HEAD), with compact bodies and XML URL counts.
urls = [
 "/", "/robots.txt", "/sitemap.xml", "/sitemap_index.xml", "/sitemap-index.xml",
 "/sitemap.html", "/sitemap.htm", "/sitemap.php", "/sitemap.xml.gz",
 "/favicon.ico", "/favicon.svg", "/site.webmanifest", "/manifest.json",
 "/browserconfig.xml", "/humans.txt", "/.well-known/security.txt", "/ads.txt",
 "/elektrostal/", "/balashiha/", "/equipment/", "/services/", "/contacts/"
]
http={}
for path in urls:
    url="https://prom-skupka.ru"+path
    req=urllib.request.Request(url,headers={"User-Agent":"PromSkupka-SEO-Audit/1.0"})
    try:
        with urllib.request.urlopen(req,timeout=25) as r:
            body=r.read(3*1024*1024)
            entry={"status":r.status,"final_url":r.geturl(),"content_type":r.headers.get("Content-Type"),
                   "cache_control":r.headers.get("Cache-Control"),"bytes":len(body)}
    except urllib.error.HTTPError as e:
        body=e.read(50000)
        entry={"status":e.code,"final_url":e.geturl(),"content_type":e.headers.get("Content-Type"),
               "bytes":len(body),"error_body":body[:1000].decode("utf-8",errors="replace")}
    except Exception as e:
        body=b""
        entry={"error":type(e).__name__+": "+str(e)[:300]}
    if path.endswith(".xml") or "sitemap" in path:
        try:
            root=ET.fromstring(body)
            entry["xml_root"]=root.tag
            entry["loc_count"]=sum(1 for n in root.iter() if n.tag.split("}")[-1]=="loc")
            entry["first_locs"]=[n.text for n in root.iter() if n.tag.split("}")[-1]=="loc"][:12]
        except Exception as e:
            entry["xml_parse_error"]=type(e).__name__+": "+str(e)[:200]
    if path in ("/robots.txt","/sitemap.html","/"):
        entry["body_excerpt"]=body[:18000].decode("utf-8",errors="replace")
    http[path]=entry
(art/"public-seo-endpoints.json").write_text(json.dumps(http,ensure_ascii=False,indent=2),encoding="utf-8")

summary={
 "inventory_count":len(items),
 "root_entries":[{"path":getpath(x),"type":gettype(x),"size":x.get("size") or x.get("size_bytes")} for x in root_items[:200] if isinstance(x,dict)],
 "matched_paths":[getpath(x) for x in matched],
 "http":http,
 "site_files_api_read_only":True
}
(art/"seo-inventory-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({
 "inventory_count":len(items),
 "root_entry_count":len(root_items),
 "root_entries":[getpath(x) for x in root_items[:120]],
 "matched_paths":[getpath(x) for x in matched],
 "http_statuses":{k:v.get("status",v.get("error")) for k,v in http.items()},
 "sitemap_results":{k:{kk:v.get(kk) for kk in ("status","content_type","bytes","xml_root","loc_count","xml_parse_error")} for k,v in http.items() if "sitemap" in k}
},ensure_ascii=False,indent=2))
