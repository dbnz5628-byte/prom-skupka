import os,sys,json,hashlib,urllib.request,urllib.error,concurrent.futures,xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
data=json.loads(api.read_bytes("app/config/city-seo-content.json").decode("utf-8-sig"))
template=api.read_bytes("app/views/city-page.php").decode("utf-8-sig")
if len(data)!=75: raise RuntimeError("City content count is not 75.")
if "$relatedCities = is_array" not in template: raise RuntimeError("Related links variable missing.")

class P(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True); self.meta=[]; self.links=[]; self.anchors=[]; self.headings=[]; self.forms=[]; self.scripts=[]; self.classes={}; self.title=""; self.mode=None; self.buf=[]; self.stype=""; self.current=None
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  for c in a.get("class","").split(): self.classes[c]=self.classes.get(c,0)+1
  if t=="meta": self.meta.append(a)
  elif t=="link": self.links.append(a)
  elif t=="a": self.anchors.append(a)
  elif t=="title": self.mode="title"; self.buf=[]
  elif t in ("h1","h2","h3","h4"): self.mode=t; self.buf=[]
  elif t=="script": self.mode="script"; self.buf=[]; self.stype=a.get("type","")
  elif t=="form": self.forms.append({"attrs":a,"controls":[]}); self.current=len(self.forms)-1
  elif t in ("input","textarea","select","button") and self.current is not None: self.forms[self.current]["controls"].append({"tag":t,**a})
 def handle_endtag(self,t):
  if self.mode and ((self.mode=="title" and t=="title") or (self.mode in ("h1","h2","h3","h4") and t==self.mode) or (self.mode=="script" and t=="script")):
   s=" ".join("".join(self.buf).split())
   if self.mode=="title": self.title=s
   elif self.mode=="script": self.scripts.append({"type":self.stype,"text":s})
   else: self.headings.append({"level":self.mode,"text":s})
   self.mode=None; self.buf=[]
  if t=="form": self.current=None
 def handle_data(self,d):
  if self.mode: self.buf.append(d)

def get(url):
 req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; SEO-City-Review/1.0)"})
 try:
  with urllib.request.urlopen(req,timeout=30) as r: return {"status":r.status,"url":r.geturl(),"text":r.read(6*1024*1024).decode("utf-8-sig","replace")}
 except urllib.error.HTTPError as e: return {"status":e.code,"url":e.geturl(),"text":e.read(1024*1024).decode("utf-8","replace")}
 except Exception as e: return {"status":None,"error":type(e).__name__+": "+str(e),"text":""}

slugs=list(data)
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex: raw=list(ex.map(lambda s:(s,get("https://prom-skupka.ru/"+s+"/")),slugs))
rows=[]
for slug,res in raw:
 expected=data[slug]; p=P(); p.feed(res["text"])
 meta={}
 for a in p.meta:
  k=a.get("name") or a.get("property")
  if k: meta.setdefault(k,[]).append(a.get("content",""))
 canonical=[a.get("href") for a in p.links if "canonical" in (a.get("rel") or "").lower()]
 schema_types=[]; schema=[]; parse_errors=[]
 for sc in p.scripts:
  if "ld+json" in (sc.get("type") or "").lower():
   try:
    v=json.loads(sc["text"]); schema.append(v); nodes=v.get("@graph",[v]) if isinstance(v,dict) else []
    if not isinstance(nodes,list): nodes=[nodes]
    for node in nodes:
     if isinstance(node,dict):
      t=node.get("@type",[])
      schema_types.extend(t if isinstance(t,list) else [t] if t else [])
   except Exception as e: parse_errors.append(str(e))
 service_nodes=[]
 for obj in schema:
  nodes=obj.get("@graph",[obj]) if isinstance(obj,dict) else []
  if not isinstance(nodes,list): nodes=[nodes]
  service_nodes.extend(x for x in nodes if isinstance(x,dict) and x.get("@type")=="Service")
 form=next((x for x in p.forms if "equipment_quote" in [y.get("value") for y in x["controls"]]),None)
 controls=form["controls"] if form else []
 city_val=next((x.get("value") for x in controls if x.get("name")=="city"),None)
 source_val=next((x.get("value") for x in controls if x.get("name")=="source_page"),None)
 expected_url="https://prom-skupka.ru/"+slug+"/"
 area=service_nodes[0].get("areaServed",{}) if service_nodes else {}
 related_match=re.search(r'<nav class="electro-nearby-links"[^>]*>(.*?)</nav>',res["text"],re.S)
 related_count=len(re.findall(r'<a\\s+href=',related_match.group(1))) if related_match else 0
 checks={
  "http_200":res["status"]==200,
  "title_exact":p.title==expected["title"],
  "description_exact":meta.get("description")==[expected["description"]],
  "h1_exact":sum(1 for h in p.headings if h["level"]=="h1")==1 and any(h["level"]=="h1" and h["text"]==expected["h1"] for h in p.headings),
  "canonical":canonical==[expected_url],
  "index_follow":meta.get("robots")==["index,follow"],
  "social_meta":all(meta.get(k) for k in ("og:title","og:description","og:image","twitter:card")),
  "schema_types":all(k in schema_types for k in ("Service","WebPage","BreadcrumbList","FAQPage","Organization")),
  "schema_parse":not parse_errors and len(schema)>=2,
  "area_served_matches":area.get("name")==expected["geo_name"],
  "six_equipment_cards":p.classes.get("electro-equipment-card",0)==6,
  "eight_gallery_cards":p.classes.get("electro-gallery-card",0)==8,
  "four_faqs":p.classes.get("electro-faq-item",0)==4,
  "76_city_links":sum(1 for a in p.anchors if "area-city-link" in (a.get("class") or ""))==76,
  "six_other_city_links":related_count==6,
  "form_action":bool(form and form["attrs"].get("action")=="/send-mail.php"),
  "form_city":city_val==expected["place_name"],
  "form_source":source_val=="/"+slug+"/",
  "no_cta_block":"electro-final-cta" not in res["text"],
  "no_php_error":not any(x in res["text"].lower() for x in ("fatal error","parse error","warning:","uncaught error"))
 }
 rows.append({"slug":slug,"city":expected["place_name"],"status":res["status"],"title":p.title,"description":meta.get("description",[""])[0],"checks":checks,"failed":[k for k,v in checks.items() if not v]})

titles=[r["title"] for r in rows]; descriptions=[r["description"] for r in rows]
robots=get("https://prom-skupka.ru/robots.txt")
sitemap=get("https://prom-skupka.ru/sitemap.xml")
urls=[]
try:
 root=ET.fromstring(sitemap["text"]); urls=[n.text.strip() for n in root.iter() if n.tag.endswith("loc") and n.text]
except Exception: pass

electro=get("https://prom-skupka.ru/elektrostal/")
ep=P(); ep.feed(electro["text"])
electro_checks={
 "http_200":electro["status"]==200,
 "canonical":any(a.get("href")=="https://prom-skupka.ru/elektrostal/" for a in ep.links),
 "one_h1":sum(1 for h in ep.headings if h["level"]=="h1")==1,
 "cta_absent":"electro-final-cta" not in electro["text"],
 "directory_76":sum(1 for a in ep.anchors if "area-city-link" in (a.get("class") or ""))==76,
 "not_generic": "city-landing-page" not in electro["text"]
}
overall={
 "total_city_pages":len(rows),
 "http_200":sum(1 for r in rows if r["status"]==200),
 "all_city_checks_pass":all(not r["failed"] for r in rows),
 "passed_city_pages":sum(1 for r in rows if not r["failed"]),
 "failed_city_pages":[{"slug":r["slug"],"failed":r["failed"]} for r in rows if r["failed"]],
 "unique_live_titles":len(set(titles))==75,
 "unique_live_descriptions":len(set(descriptions))==75,
 "title_count":len(set(titles)),
 "description_count":len(set(descriptions)),
 "robots":{"status":robots["status"],"has_sitemap": "Sitemap: https://prom-skupka.ru/sitemap.xml" in robots["text"]},
 "sitemap":{"status":sitemap["status"],"url_count":len(urls),"all_city_urls_present":all("https://prom-skupka.ru/"+s+"/" in urls for s in slugs)},
 "elektrostal_exemplar":electro_checks,
 "template_hash":hashlib.sha256(api.read_bytes("app/views/city-page.php")).hexdigest(),
 "content_hash":hashlib.sha256(api.read_bytes("app/config/city-seo-content.json")).hexdigest(),
 "css_hash":hashlib.sha256(api.read_bytes("assets/css/city-landing.css")).hexdigest(),
 "database_modified":False
}
report={"overall":overall,"pages":rows}
(out/"final-75-city-seo-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
(out/"final-75-city-seo-summary.json").write_text(json.dumps(overall,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(overall,ensure_ascii=False,indent=2))
if not overall["all_city_checks_pass"] or not overall["unique_live_titles"] or not overall["unique_live_descriptions"] or not overall["sitemap"]["all_city_urls_present"] or not all(electro_checks.values()):
 raise RuntimeError("One or more final city SEO checks failed.")
