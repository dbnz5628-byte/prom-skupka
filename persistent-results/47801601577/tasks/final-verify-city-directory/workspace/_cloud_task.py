from __future__ import annotations
import json, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
result={
 "backup_template":api.hash("storage/backups/elektrostal-city-followup-20261207/elektrostal.php"),
 "backup_css":api.hash("storage/backups/elektrostal-city-followup-20261207/elektrostal-city.css"),
 "live_template":api.hash("app/views/city-pages/elektrostal.php"),
 "live_css":api.hash("assets/css/elektrostal-city.css"),
}
edge_candidates=[
 os.environ.get("PROGRAMFILES(X86)","") + r"\\Microsoft\\Edge\\Application\\msedge.exe",
 os.environ.get("PROGRAMFILES","") + r"\\Microsoft\\Edge\\Application\\msedge.exe",
 r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
 r"C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
]
edge=next((x for x in edge_candidates if x and Path(x).exists()),None)
if not edge: raise RuntimeError("Microsoft Edge unavailable.")
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,executable_path=edge)
 for width in [390,1440]:
  page=browser.new_page(viewport={"width":width,"height":1000},device_scale_factor=1)
  response=page.goto("https://prom-skupka.ru/elektrostal/",wait_until="networkidle",timeout=60000)
  data=page.evaluate("""() => {
   const b=document.querySelector('.electro-city-form .site-quote-submit');
   const i=b?.querySelector('svg');
   const area=document.querySelector('#legacy-home-content .service-area');
   const footer=document.querySelector('.site-footer');
   const cta=document.querySelector('.electro-final-cta');
   const rect=b?.getBoundingClientRect();
   const cssImports=[];
   for (const sheet of Array.from(document.styleSheets)) {
     try {
       for (const rule of Array.from(sheet.cssRules||[])) {
         if (rule.type===CSSRule.IMPORT_RULE) cssImports.push(rule.href);
       }
     } catch (_) {}
   }
   return {
    viewport:window.innerWidth,documentWidth:document.documentElement.scrollWidth,
    horizontalOverflow:document.documentElement.scrollWidth>window.innerWidth,
    buttonHeight:rect?Math.round(rect.height*100)/100:null,
    buttonWidth:rect?Math.round(rect.width):null,
    buttonSvgWidth:i?getComputedStyle(i).width:null,
    buttonSvgHeight:i?getComputedStyle(i).height:null,
    cityBlockPresent:!!area,
    cityLinkCount:area?.querySelectorAll('a.area-city-link').length||0,
    cityAnchorCount:area?.querySelectorAll('a[href]').length||0,
    currentCityMarked:area?.querySelector('a[href="/elektrostal/"]')?.getAttribute('aria-current')==='page',
    blockAfterCta:!!(area&&cta&&(cta.compareDocumentPosition(area)&Node.DOCUMENT_POSITION_FOLLOWING)),
    blockBeforeFooter:!!(area&&footer&&(area.compareDocumentPosition(footer)&Node.DOCUMENT_POSITION_FOLLOWING)),
    blockPaddingTop:area?getComputedStyle(area).paddingTop:null,
    blockBackground:area?getComputedStyle(area).backgroundImage:null,
    cssImports:cssImports,
    equipmentCards:document.querySelectorAll('.electro-equipment-card').length,
    galleryCards:document.querySelectorAll('.electro-gallery-card').length
   };
  }""")
  data["httpStatus"]=response.status if response else None
  result[f"browser_{width}"]=data
  if data["httpStatus"]!=200: raise RuntimeError(f"Bad HTTP status at {width}px")
  if data["buttonHeight"] is None or not 44<=data["buttonHeight"]<=48: raise RuntimeError(f"Bad button height at {width}px: {data['buttonHeight']}")
  if data["buttonSvgWidth"]!="18px" or data["buttonSvgHeight"]!="18px": raise RuntimeError("SVG icon is not 18 x 18.")
  if not data["cityBlockPresent"] or data["cityLinkCount"]!=76: raise RuntimeError(f"Expected 76 city links, got {data['cityLinkCount']}")
  if not data["currentCityMarked"] or not data["blockAfterCta"] or not data["blockBeforeFooter"]: raise RuntimeError("City block placement/current city marker is incorrect.")
  if data["horizontalOverflow"]: raise RuntimeError(f"Horizontal overflow at {width}px")
  if data["equipmentCards"]!=6 or data["galleryCards"]!=8: raise RuntimeError("City equipment or gallery sections missing.")
  if not any("homepage-legacy.css" in x for x in data["cssImports"]): raise RuntimeError(f"homepage-legacy.css import not found in CSSOM at {width}px: {data['cssImports']}")
  if not data["blockBackground"] or data["blockBackground"]=="none": raise RuntimeError("City directory visual background styling is not applied.")
  page.close()
 browser.close()
result["checks_passed"]=True
result["database_modified"]=False
result["mail_sent"]=False
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"elektrostal-button-city-directory-final-verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
print("TASK_FINISHED")
