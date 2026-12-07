import os, sys, json, re, hashlib, time
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()

# Fresh read-only preflight (same checks as the documented task).
handler=api.handler_capabilities()
ping=api.ping()
cap=api.capabilities(refresh=True)
features=cap.get("features",{}) if isinstance(cap,dict) else {}
if not isinstance(features,dict): features={}
nested=handler.get("capabilities",{}) if isinstance(handler,dict) else {}
meta=nested.get("handler",{}) if isinstance(nested,dict) else {}
preflight={
 "status":"success",
 "handler_version":meta.get("version") if isinstance(meta,dict) else None,
 "site_files_api_reachable":isinstance(ping,dict),
 "database_configured":features.get("database") is True,
 "features":sorted(k for k,v in features.items() if v is True),
 "credentials_emitted":False,
 "database_modified":False,
 "site_files_modified":False
}

paths=[
 "app/config/pages.php",
 "app/views/content-page.php",
 "app/views/city-page.php",
 "app/views/homepage-legacy-content.php",
 "app/views/homepage-legacy-scripts.php",
 "app/views/partials/service-area.php",
 "app/views/partials/geography-content.php",
 "app/views/partials/quote-modal.php",
 "app/views/footer.php",
 "app/views/header.php",
 "assets/css/site.css",
 "assets/css/homepage-legacy.css",
 "assets/css/components.css",
 "assets/css/responsive.css",
 "assets/js/site.js",
 "assets/js/mail-forms.js",
 "gallery/index.php",
 "prices/index.php",
 "services/index.php",
 "equipment/index.php"
]
files={}
missing=[]
for path in paths:
 try: files[path]=api.read_bytes(path).decode("utf-8-sig")
 except Exception as e: missing.append({"path":path,"error":type(e).__name__})

inventory={}
for path in ["uploads/gallery","uploads/equipment","assets/equipment-gallery","assets/images","assets"]:
 try:
  items=api.walk_all(path,limit=500,max_depth=4,max_entries=10000,include_hidden=False)
  inventory[path]=[
   {"path":x.get("path"),"type":x.get("type"),"size":x.get("size")}
   for x in items if x.get("type")=="file"
  ]
 except Exception as e:
  inventory[path]={"error":type(e).__name__}

# Extract the exact purchase/category block from the homepage without dumping its full source.
home=files.get("app/views/homepage-legacy-content.php","")
needles=["Готовы дорого купить","Готовы дорого","промышленные холодильные"]
matches=[]
for needle in needles:
 pos=home.lower().find(needle.lower())
 if pos>=0:
  matches.append({"needle":needle,"context":home[max(0,pos-2500):min(len(home),pos+10000)]})
links=[{"href":m.group(1),"label":re.sub(r"<[^>]+>","",m.group(2)).strip()}
       for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',home,re.I|re.S)]
equipment_links=[x for x in links if "equipment" in x["href"].lower() or "выкуп" in x["label"].lower()]

browser_checks={}
with sync_playwright() as p:
 browser=p.chromium.launch(channel="chrome",headless=True)
 page=browser.new_page(viewport={"width":1365,"height":900})
 routes=["/","/gallery/","/prices/","/services/","/equipment/","/contacts/","/geography/"]
 for route in routes:
  response=page.goto("https://prom-skupka.ru"+route+"?audit="+str(int(time.time()*1000)),wait_until="domcontentloaded",timeout=60000)
  browser_checks[route]={
   "http":response.status if response else None,
   "h1":page.locator("h1").all_text_contents()[:3],
   "forms":page.locator("form").count(),
   "tel_fields":page.locator('input[type="tel"],input[name*="phone" i]').count(),
   "phone_field_names":page.locator('input[type="tel"],input[name*="phone" i]').evaluate_all("(els)=>els.map(e=>({name:e.name,id:e.id,placeholder:e.placeholder,form:e.closest('form')?.getAttribute('class')}))"),
   "images":page.locator("main img").count(),
   "main_svg_icons":page.locator("main svg").count(),
   "service_area":page.locator("main .service-area").count(),
   "city_links":page.locator("main .area-city-link").count(),
   "quote_modal_forms":page.locator("#site-quote-modal form").count()
  }
 # Determine all indexed live city routes from root inventory.
 browser.close()

result={
 "status":"success",
 "preflight":preflight,
 "source_files":files,
 "missing_files":missing,
 "image_inventory":inventory,
 "homepage_target_matches":matches,
 "homepage_equipment_links":equipment_links[:100],
 "browser_checks":browser_checks
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"site-review-forms-gallery-services-equipment.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print("SITE_REVIEW=SUCCESS")
print(json.dumps({"preflight":preflight,"missing":missing,"inventory_counts":{k:(len(v) if isinstance(v,list) else v) for k,v in inventory.items()},"browser_checks":browser_checks,"homepage_equipment_links":equipment_links[:40],"homepage_matches":[{"needle":m["needle"],"excerpt":m["context"][:3000]} for m in matches]},ensure_ascii=False,indent=2))
