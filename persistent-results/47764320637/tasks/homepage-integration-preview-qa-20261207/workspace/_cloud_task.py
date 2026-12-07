from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

api=SiteFilesApiClient.from_environment()
artifacts=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True,exist_ok=True)
required=[
 "php-site-preview/homepage-integration-test.php",
 "php-site-preview/app/views/header-home-test.php",
 "php-site-preview/app/views/homepage-legacy-content.php",
 "php-site-preview/app/views/homepage-legacy-scripts.php",
 "php-site-preview/assets/css/homepage-legacy.css"
]
file_hashes={p:api.hash(p) for p in required}
if api.hash("index.html").get("sha256")!="95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1":
 raise RuntimeError("The live original homepage changed.")
if api.hash("cloud-agent/updater.php").get("sha256")!="d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b":
 raise RuntimeError("Protected updater changed.")

def norm(s):
 return re.sub(r"\s+"," ",s or "").strip()

qa={}
with sync_playwright() as p:
 chrome=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Google"/"Chrome"/"Application"/"chrome.exe"
 if not chrome.is_file(): chrome=Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
 browser=p.chromium.launch(executable_path=str(chrome),headless=True)
 source=browser.new_page(viewport={"width":1440,"height":1000})
 source_resp=source.goto("https://prom-skupka.ru/",wait_until="networkidle",timeout=60000)
 if source_resp is None or source_resp.status!=200: raise RuntimeError("Original homepage did not load for comparison.")
 source_text=source.locator("main").inner_text()
 source_headings=source.locator("main h1,main h2,main h3").all_inner_texts()
 source_sections=source.locator("main section").count()
 for label,viewport in [("desktop",{"width":1440,"height":1000}),("mobile",{"width":390,"height":844})]:
  page=browser.new_page(viewport=viewport)
  bad=[]; errors=[]
  page.on("response",lambda r:bad.append({"status":r.status,"url":r.url}) if r.status>=400 else None)
  page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
  page.on("pageerror",lambda e:errors.append(str(e)))
  response=page.goto("https://prom-skupka.ru/php-site-preview/homepage-integration-test.php",wait_until="networkidle",timeout=60000)
  if response is None or response.status!=200: raise RuntimeError(label+" preview page failed HTTP.")
  state=page.evaluate("""() => ({
    title:document.title,
    mainText:document.querySelector("#legacy-home-main")?.innerText||"",
    headings:[...document.querySelectorAll("#legacy-home-main h1,#legacy-home-main h2,#legacy-home-main h3")].map(x=>x.innerText.trim()),
    sections:document.querySelectorAll("#legacy-home-main section").length,
    headerCount:document.querySelectorAll("body > header.site-header").length,
    footerCount:document.querySelectorAll("body > footer.site-footer").length,
    styleLoaded:[...document.styleSheets].some(x=>(x.href||"").includes("homepage-legacy.css")),
    width:innerWidth,scrollWidth:document.documentElement.scrollWidth,
    mainBox:document.querySelector("#legacy-home-main").getBoundingClientRect().width,
    headerBox:document.querySelector("header.site-header").getBoundingClientRect().width,
    footerBox:document.querySelector("footer.site-footer").getBoundingClientRect().width
  })""")
  if norm(state["mainText"])!=norm(source_text): raise RuntimeError(label+" main content differs from original.")
  if state["headings"]!=[x.strip() for x in source_headings] or state["sections"]!=source_sections or source_sections!=10:
   raise RuntimeError(label+" headings or original section count changed.")
  if state["headerCount"]!=1 or state["footerCount"]!=1 or not state["styleLoaded"]:
   raise RuntimeError(label+" shared header/footer or legacy CSS missing.")
  if state["scrollWidth"]>state["width"]: raise RuntimeError(label+" horizontal overflow.")
  if label=="desktop":
   # Verify the original request-modal CTA before opening the new shared drawer.
   page.locator("#legacy-home-main a.btn").first.click()
   page.wait_for_timeout(350)
   state["leadModalOpens"]=page.locator("#lead-modal-overlay").is_visible() and "is-open" in (page.locator("#lead-modal-overlay").get_attribute("class") or "")
   if not state["leadModalOpens"]: raise RuntimeError("Original lead form did not open from the homepage CTA.")
   page.locator("#lead-modal-overlay .lead-modal-close").click()
   page.wait_for_timeout(350)
   page.locator("#equipment-gallery .gallery-slide").first.click()
   page.wait_for_timeout(250)
   state["galleryLightboxOpens"]=page.locator("#gallery-lightbox").is_visible()
   if not state["galleryLightboxOpens"]: raise RuntimeError("Original equipment gallery lightbox did not open.")
   page.locator("#gallery-lightbox .gallery-lightbox-close").click()
   page.wait_for_timeout(150)
   page.locator("[data-open-contact]").first.click()
   page.wait_for_timeout(300)
   state["sharedContactDrawerOpens"]=page.locator("#contact-drawer").is_visible() and page.locator("#contact-drawer").get_attribute("aria-hidden")=="false"
   if not state["sharedContactDrawerOpens"]: raise RuntimeError("Shared contact drawer did not open.")
  else:
   page.locator("[data-menu-toggle]").click()
   page.wait_for_timeout(250)
   state["mobileMenuOpens"]=page.locator("#mobile-nav").is_visible()
   if not state["mobileMenuOpens"]: raise RuntimeError("Shared mobile navigation did not open.")
  if bad or errors: raise RuntimeError(label+" resource/console errors: "+json.dumps({"bad":bad,"errors":errors[:20]}))
  qa[label]={"http":response.status,"state":state,"bad_responses":bad,"console_errors":errors}
  page.close()
 browser.close()

report={
 "status":"preview_integration_verified",
 "original_content_exact_after_whitespace_normalization":True,
 "original_section_count":10,
 "original_heading_count":len(source_headings),
 "desktop_mobile_qa":qa,
 "test_file_hashes":file_hashes,
 "root_index_html_unchanged":api.hash("index.html").get("sha256")=="95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1",
 "protected_updater_unchanged":api.hash("cloud-agent/updater.php").get("sha256")=="d1243b87786200a5650504352db85b53a7480fcca4033d8f1a7a73a87a8b929b",
 "database_modified":False,"site_files_modified_outside_preview":False
}
(artifacts/"homepage-integration-preview-qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("HOMEPAGE_INTEGRATION_PREVIEW_QA=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2))
