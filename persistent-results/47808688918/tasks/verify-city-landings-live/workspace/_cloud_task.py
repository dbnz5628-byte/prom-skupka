import os,sys,json,re,urllib.request,urllib.error,concurrent.futures,hashlib
from pathlib import Path
from html.parser import HTMLParser
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
data=json.loads(api.read_bytes("app/config/city-seo-content.json").decode("utf-8-sig"))
template=api.read_bytes("app/views/city-page.php").decode("utf-8-sig")
elektrostal=api.read_bytes("app/views/city-pages/elektrostal.php").decode("utf-8-sig")
if len(data)!=75: raise RuntimeError(f"Expected 75 city SEO records, got {len(data)}")
if "$relatedCities = is_array" not in template: raise RuntimeError("Related city links are not initialized in the generic template.")
if "citySlug === 'elektrostal'" not in template: raise RuntimeError("Generic renderer does not explicitly exclude the Elektrostal exemplar.")

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts=[]; self.title=""
        self.meta=[]; self.links=[]; self.headings=[]; self.forms=[]
        self.anchors=[]; self.cards=0; self.gallery=0; self.faq=0; self.images=[]
        self.scripts=[]; self.mode=None; self.buffer=[]; self.script_type=""
        self.current_form=None; self.form_idx=None; self.classes={}
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        cls=a.get("class","").split()
        for c in cls: self.classes[c]=self.classes.get(c,0)+1
        if tag=="title": self.mode="title"; self.buffer=[]
        elif tag=="meta": self.meta.append(a)
        elif tag=="link": self.links.append(a)
        elif tag=="a":
            self.anchors.append(a)
        elif tag in ("h1","h2","h3","h4"): self.mode=tag; self.buffer=[]
        elif tag=="script":
            self.mode="script"; self.buffer=[]; self.script_type=a.get("type","")
        elif tag=="form":
            self.forms.append({"attrs":a,"controls":[]}); self.current_form=len(self.forms)-1
        elif tag in ("input","textarea","select","button") and self.current_form is not None:
            self.forms[self.current_form]["controls"].append({"tag":tag,**a})
        elif tag=="img": self.images.append(a)
    def handle_endtag(self,tag):
        if self.mode and ((self.mode=="title" and tag=="title") or (self.mode in ("h1","h2","h3","h4") and tag==self.mode) or (self.mode=="script" and tag=="script")):
            value=" ".join("".join(self.buffer).split())
            if self.mode=="title": self.title=value
            elif self.mode=="script": self.scripts.append({"type":self.script_type,"text":value})
            else: self.headings.append({"level":self.mode,"text":value})
            self.mode=None; self.buffer=[]
        if tag=="form": self.current_form=None
    def handle_data(self,data):
        if self.mode: self.buffer.append(data)

def fetch(slug):
    url="https://prom-skupka.ru/"+slug+"/"
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; CityLandingAudit/1.0)"})
    try:
        with urllib.request.urlopen(req,timeout=35) as res:
            raw=res.read(6*1024*1024)
            return {"slug":slug,"url":url,"status":res.status,"final_url":res.geturl(),"content_type":res.headers.get("Content-Type",""),"html":raw.decode("utf-8-sig","replace")}
    except urllib.error.HTTPError as e:
        raw=e.read(512*1024)
        return {"slug":slug,"url":url,"status":e.code,"final_url":e.geturl(),"content_type":e.headers.get("Content-Type",""),"html":raw.decode("utf-8","replace")}
    except Exception as e:
        return {"slug":slug,"url":url,"status":None,"error":type(e).__name__+": "+str(e),"html":""}

slugs=list(data.keys())
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    pages=list(pool.map(fetch,slugs))

results=[]
for item in pages:
    slug=item["slug"]; expected=data[slug]
    parser=Parser(); parser.feed(item["html"])
    meta={}
    for m in parser.meta:
        key=m.get("name") or m.get("property")
        if key: meta.setdefault(key,[]).append(m.get("content",""))
    canonical=[x.get("href") for x in parser.links if "canonical" in (x.get("rel") or "").lower()]
    jsonld=[]; schema_types=[]; schema_errors=[]
    for script in parser.scripts:
        if "ld+json" in (script.get("type") or "").lower():
            try:
                value=json.loads(script["text"])
                jsonld.append(value)
                if isinstance(value,dict):
                    nodes=value.get("@graph",[value])
                    if not isinstance(nodes,list): nodes=[nodes]
                    for node in nodes:
                        if isinstance(node,dict):
                            typ=node.get("@type")
                            if isinstance(typ,list): schema_types.extend(typ)
                            elif typ: schema_types.append(typ)
            except Exception as e: schema_errors.append(str(e))
    form=next((x for x in parser.forms if "equipment_quote" in [c.get("value") for c in x["controls"]]),None)
    controls=form["controls"] if form else []
    city_field=next((c.get("value") for c in controls if c.get("name")=="city"),None)
    source_field=next((c.get("value") for c in controls if c.get("name")=="source_page"),None)
    area_links=[a for a in parser.anchors if "area-city-link" in (a.get("class") or "")]
    link_errors=[]
    expected_canonical="https://prom-skupka.ru/"+slug+"/"
    checks={
        "http_200":item.get("status")==200,
        "correct_final_url":item.get("final_url")==expected_canonical,
        "title_matches_profile":parser.title==expected["title"],
        "description_matches_profile":meta.get("description")==[expected["description"]],
        "one_h1":sum(1 for h in parser.headings if h["level"]=="h1")==1,
        "h1_matches_profile":any(h["level"]=="h1" and h["text"]==expected["h1"] for h in parser.headings),
        "canonical_correct":canonical==[expected_canonical],
        "index_follow":meta.get("robots")==["index,follow"],
        "og_tags_present":all(meta.get(k) for k in ("og:title","og:description","og:url","og:image")),
        "twitter_card_present":meta.get("twitter:card")==["summary_large_image"],
        "service_schema_present":"Service" in schema_types,
        "breadcrumb_schema_present":"BreadcrumbList" in schema_types,
        "faq_schema_present":"FAQPage" in schema_types,
        "schema_json_parses":len(schema_errors)==0 and len(jsonld)>=2,
        "six_equipment_cards":parser.classes.get("electro-equipment-card",0)==6,
        "eight_gallery_cards":parser.classes.get("electro-gallery-card",0)==8,
        "four_faq_items":parser.classes.get("electro-faq-item",0)==4,
        "city_directory_76_links":len(area_links)==76,
        "related_cities_present":parser.classes.get("electro-nearby-links",0)>=1 and len([a for a in parser.anchors if "/"+a.get("href","").strip("/").split("/")[0]+"/"==a.get("href") and a.get("href","").startswith("/")])>=5,
        "form_present":form is not None and form["attrs"].get("action")=="/send-mail.php",
        "form_city_correct":city_field==expected["place_name"],
        "form_source_correct":source_field=="/"+slug+"/",
        "no_cta_exemplar_block":"electro-final-cta" not in item["html"],
        "no_php_error_text":not any(x in item["html"].lower() for x in ("fatal error","parse error","warning:","uncaught error")),
        "h1_city_specific":expected["place_name"].lower() in expected["h1"].lower() or expected["geo_name"].split(",")[0].lower() in expected["h1"].lower()
    }
    results.append({
        "slug":slug,"name":expected["place_name"],"status":item.get("status"),
        "title":parser.title,"description":meta.get("description",[""])[0],
        "canonical":canonical,"schema_types":schema_types,"city_field":city_field,
        "area_city_links":len(area_links),"nearby_links":len([a for a in parser.anchors if a.get("href","").startswith("/") and a.get("href","").count("/")>=2]),
        "checks":checks,"failed_checks":[k for k,v in checks.items() if not v],
        "error":item.get("error")
    })

# Unique metadata check from the actual live page source, not just the data file.
live_titles=[r["title"] for r in results]
live_descriptions=[r["description"] for r in results]
metadata_uniqueness={
 "unique_titles":len(set(live_titles))==75,
 "unique_descriptions":len(set(live_descriptions))==75,
 "title_count":len(set(live_titles)),
 "description_count":len(set(live_descriptions))
}

# The Elektrostal exemplar remains isolated and its published custom page is not the generic renderer.
def simple_fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; CityLandingAudit/1.0)"})
    try:
        with urllib.request.urlopen(req,timeout=30) as r:
            return {"status":r.status,"html":r.read(6*1024*1024).decode("utf-8-sig","replace")}
    except Exception as e:
        return {"status":getattr(e,"code",None),"error":type(e).__name__+": "+str(e),"html":""}
electro_live=simple_fetch("https://prom-skupka.ru/elektrostal/")
ep=Parser(); ep.feed(electro_live.get("html",""))
electro_checks={
 "http_200":electro_live.get("status")==200,
 "custom_title":"Электростали" in ep.title,
 "cta_absent":"electro-final-cta" not in electro_live.get("html",""),
 "single_h1":sum(1 for h in ep.headings if h["level"]=="h1")==1,
 "city_directory_76_links":sum(1 for a in ep.anchors if "area-city-link" in (a.get("class") or ""))==76,
 "not_generic_template": "Выкуп промышленного холодильного оборудования в Электростали" in electro_live.get("html","")
}

# Browser QA: five representative city pages at mobile and desktop widths.
browser_report={"available":False,"error":None,"checks":[]}
try:
    from playwright.sync_api import sync_playwright
    samples=["balashiha","podolsk","troitsk","zheleznodorozhnyy","yahroma"]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True)
        for slug in samples:
            page=browser.new_page(viewport={"width":390,"height":844})
            for width in (390,1440):
                page.set_viewport_size({"width":width,"height":900})
                page.goto("https://prom-skupka.ru/"+slug+"/",wait_until="networkidle",timeout=60000)
                values=page.evaluate("""() => ({
                    width:innerWidth, documentWidth:document.documentElement.scrollWidth,
                    h1Count:document.querySelectorAll('main h1').length,
                    equipmentCards:document.querySelectorAll('.electro-equipment-card').length,
                    galleryCards:document.querySelectorAll('.electro-gallery-card').length,
                    faqItems:document.querySelectorAll('.electro-faq-item').length,
                    cityLinks:document.querySelectorAll('a.area-city-link').length,
                    relatedLinks:document.querySelectorAll('.electro-nearby-links a').length,
                    submitHeight:document.querySelector('.electro-city-form .site-quote-submit')?.getBoundingClientRect().height ?? null,
                    formCity:document.querySelector('form.site-contact-form input[name=city]')?.value ?? null,
                    ctaCount:document.querySelectorAll('.electro-final-cta').length
                })""")
                browser_report["checks"].append({"slug":slug,**values,"noOverflow":values["documentWidth"]==width})
            page.close()
        browser.close()
    browser_report["available"]=True
except Exception as e:
    browser_report["error"]=type(e).__name__+": "+str(e)

overall={
 "total":len(results),
 "http_200_count":sum(1 for r in results if r["status"]==200),
 "pages_with_all_checks":sum(1 for r in results if not r["failed_checks"]),
 "failed_page_count":sum(1 for r in results if r["failed_checks"]),
 "metadata_uniqueness":metadata_uniqueness,
 "elektrostal_checks":electro_checks,
 "browser":browser_report,
 "failed_pages":[{"slug":r["slug"],"status":r["status"],"failed_checks":r["failed_checks"],"error":r["error"]} for r in results if r["failed_checks"]],
 "all_urls_http_200":all(r["status"]==200 for r in results),
 "all_city_checks_pass":all(not r["failed_checks"] for r in results),
 "database_modified":False
}
report={"overall":overall,"pages":results}
(out/"all-city-pages-live-verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
(out/"city-page-verification-summary.json").write_text(json.dumps(overall,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(overall,ensure_ascii=False,indent=2))
if not overall["all_urls_http_200"] or not overall["all_city_checks_pass"] or not all(electro_checks.values()):
    raise RuntimeError("City page live verification has one or more failed checks.")
