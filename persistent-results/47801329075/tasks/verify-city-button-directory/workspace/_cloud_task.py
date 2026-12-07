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
edge=next((p for p in edge_candidates if p and Path(p).exists()),None)
if not edge: raise RuntimeError("Microsoft Edge unavailable.")
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,executable_path=edge)
 for width in [390,1440]:
  page=browser.new_page(viewport={"width":width,"height":1000},device_scale_factor=1)
  response=page.goto("https://prom-skupka.ru/elektrostal/",wait_until="networkidle",timeout=60000)
  if response is None: raise RuntimeError("No HTTP response from Elektrostal.")
  data=page.evaluate("""() => {
   const b=document.querySelector('.electro-city-form .site-quote-submit');
   const i=b?.querySelector('svg');
   const area=document.querySelector('#legacy-home-content .service-area');
   const footer=document.querySelector('.site-footer');
   const cta=document.querySelector('.electro-final-cta');
   const css=Array.from(document.styleSheets).map(s=>s.href||'').filter(h=>h.includes('homepage-legacy.css')||h.includes('elektrostal-city.css'));
   const r=b?.getBoundingClientRect();
   const ar=area?.getBoundingClientRect();
   return {
    httpStatus:document.readyState,
    viewport:window.innerWidth,documentWidth:document.documentElement.scrollWidth,
    horizontalOverflow:document.documentElement.scrollWidth>window.innerWidth,
    buttonHeight:r?Math.round(r.height*100)/100:null,
    buttonWidth:r?Math.round(r.width):null,
    buttonSvgWidth:i?getComputedStyle(i).width:null,
    buttonSvgHeight:i?getComputedStyle(i).height:null,
    cityBlockPresent:!!area,
    cityLinkCount:area?.querySelectorAll('a.area-city-link').length||0,
    cityAnchorCount:area?.querySelectorAll('a[href]').length||0,
    currentCityMarked:area?.querySelector('a[href="/elektrostal/"]')?.getAttribute('aria-current')==='page',
    blockAfterCta:!!(area&&cta&&(cta.compareDocumentPosition(area)&Node.DOCUMENT_POSITION_FOLLOWING)),
    blockBeforeFooter:!!(area&&footer&&(area.compareDocumentPosition(footer)&Node.DOCUMENT_POSITION_FOLLOWING)),
    blockTop:ar?Math.round(ar.top+window.scrollY):null,
    footerTop:footer?Math.round(footer.getBoundingClientRect().top+window.scrollY):null,
    blockPaddingTop:area?getComputedStyle(area).paddingTop:null,
    blockBackground:area?getComputedStyle(area).backgroundImage:null,
    loadedStylesheets:css,
    equipmentCards:document.querySelectorAll('.electro-equipment-card').length,
    galleryCards:document.querySelectorAll('.electro-gallery-card').length
   };
  }""")
  data["httpStatus"]=response.status
  result[f"browser_{width}"]=data
  if response.status!=200: raise RuntimeError(f"HTTP {response.status}")
  if data["buttonHeight"] is None or not 44<=data["buttonHeight"]<=48: raise RuntimeError(f"Button height is wrong: {data['buttonHeight']}")
  if data["buttonSvgWidth"]!="18px" or data["buttonSvgHeight"]!="18px": raise RuntimeError("Button SVG is not 18 x 18.")
  if not data["cityBlockPresent"] or data["cityLinkCount"]!=76: raise RuntimeError(f"Expected 76 city links, got {data['cityLinkCount']}")
  if data["cityAnchorCount"]<76: raise RuntimeError("Unexpected city block anchor count.")
  if not data["currentCityMarked"] or not data["blockAfterCta"] or not data["blockBeforeFooter"]: raise RuntimeError("City block placement/current city marker is incorrect.")
  if data["horizontalOverflow"]: raise RuntimeError(f"Horizontal overflow at {width}px")
  if data["equipmentCards"]!=6 or data["galleryCards"]!=8: raise RuntimeError("Core page sections are missing.")
  if not any("homepage-legacy.css" in x for x in data["loadedStylesheets"]): raise RuntimeError("Legacy stylesheet import was not loaded.")
  page.close()
 browser.close()
result["checks_passed"]=True
result["database_modified"]=False
result["mail_sent"]=False
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"elektrostal-button-city-directory-verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
print("TASK_FINISHED")
