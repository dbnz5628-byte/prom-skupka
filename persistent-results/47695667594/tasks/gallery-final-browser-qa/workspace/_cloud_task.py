from __future__ import annotations
import hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_INDEX_SHA="0fb5e66bf6c8bcbffcc242cd4c3e9f3c830a43da36f2129c36e8d088eb5eee23"
EXPECTED_FILES=[f"equipment-{i:02d}-{kind}.jpg" for i in range(1,19) for kind in ("full","preview")]

def main():
  out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
  out.mkdir(parents=True,exist_ok=True)
  api=SiteFilesApiClient.from_environment()
  handler=api.handler_capabilities()
  ping=api.ping()
  caps=api.capabilities(refresh=True)
  raw=api.read_bytes("index.html")
  index_sha=hashlib.sha256(raw).hexdigest()
  listing=api.list_dir("assets/equipment-gallery",limit=100)
  actual=sorted(x.get("name") for x in listing.get("items",[]) if isinstance(x,dict))
  asset_report={
    "handler_version":handler.get("capabilities",{}).get("handler",{}).get("version") if isinstance(handler,dict) else None,
    "site_files_api_reachable":isinstance(ping,dict),
    "index_bytes":len(raw),
    "index_sha256":index_sha,
    "expected_index_sha256":EXPECTED_INDEX_SHA,
    "index_hash_matches":index_sha==EXPECTED_INDEX_SHA,
    "gallery_files_count":len(actual),
    "gallery_file_names_match":actual==sorted(EXPECTED_FILES),
    "missing_files":sorted(set(EXPECTED_FILES)-set(actual)),
    "unexpected_files":sorted(set(actual)-set(EXPECTED_FILES)),
    "database_configured":caps.get("features",{}).get("database") is True,
    "database_modified":False,
    "site_files_modified":False
  }
  if not asset_report["index_hash_matches"]:
    raise RuntimeError(f"Unexpected live index SHA-256: {index_sha}")
  if len(actual)!=36 or actual!=sorted(EXPECTED_FILES):
    raise RuntimeError("The live gallery directory does not contain the expected 36 image assets.")
  (out/"live-gallery-audit.json").write_text(json.dumps(asset_report,ensure_ascii=False,indent=2),encoding="utf-8")

  from playwright.sync_api import sync_playwright
  viewports={"desktop":{"width":1440,"height":1100},"tablet":{"width":820,"height":1100},"mobile":{"width":390,"height":844}}
  report={"status":"passed","live_index_sha256":index_sha,"gallery_asset_count":len(actual),"expected_photos":18,"expected_city_links":76,"viewports":{}}
  with sync_playwright() as p:
    chrome_path=os.path.join(os.environ.get("ProgramFiles",r"C:\Program Files"),"Google","Chrome","Application","chrome.exe")
    browser=p.chromium.launch(executable_path=chrome_path,headless=True)
    for name,vp in viewports.items():
      page=browser.new_page(viewport=vp,device_scale_factor=1)
      page_errors=[]
      page.on("pageerror",lambda error:page_errors.append(str(error)))
      response=page.goto("https://prom-skupka.ru/?gallery-qa-final=20261206",wait_until="domcontentloaded",timeout=60000)
      page.wait_for_selector("#equipment-gallery .gallery-slide",timeout=30000)
      page.wait_for_timeout(250)
      image_loads=page.evaluate("""async () => {
        const imgs=[...document.querySelectorAll('#equipment-gallery .gallery-slide img')];
        imgs.forEach(img=>img.loading='eager');
        await Promise.all(imgs.map(img=>img.decode().catch(()=>null)));
        return imgs.map(img=>({src:img.getAttribute('src'),complete:img.complete,width:img.naturalWidth,height:img.naturalHeight}));
      }""")
      data=page.evaluate("""() => {
        const g=document.querySelector('#equipment-gallery');
        const slides=[...g.querySelectorAll('.gallery-slide')];
        const cityLinks=[...document.querySelectorAll('#geography .area-city-link')];
        const first=slides[0];
        return {
          photoCount:slides.length,
          loadedPreviewCount:slides.filter(s=>s.querySelector('img').complete&&s.querySelector('img').naturalWidth>0).length,
          cityLinkCount:cityLinks.length,
          uniqueCityNames:new Set(cityLinks.map(x=>x.textContent.trim())).size,
          cityFontSizes:[...new Set(cityLinks.map(x=>getComputedStyle(x).fontSize))],
          cityLinksArePlaceholders:cityLinks.every(a=>a.getAttribute('href')==='#geography'&&a.getAttribute('aria-disabled')==='true'&&!!a.dataset.city),
          cityLinksVisible:cityLinks.every(a=>a.getBoundingClientRect().width>0),
          sectionOrder:!!((g.compareDocumentPosition(document.querySelector('#nomenclature'))&Node.DOCUMENT_POSITION_FOLLOWING)&&(document.querySelector('#nomenclature').compareDocumentPosition(document.querySelector('#geography'))&Node.DOCUMENT_POSITION_FOLLOWING)),
          perView:innerWidth<=620?1:(innerWidth<=900?2:3),
          viewportWidth:g.querySelector('.gallery-viewport').getBoundingClientRect().width,
          slideWidth:first.getBoundingClientRect().width,
          sliderBoxShadow:getComputedStyle(first).boxShadow,
          previewBoxShadow:getComputedStyle(first.querySelector('img')).boxShadow,
          mainArrowBoxShadow:getComputedStyle(g.querySelector('.gallery-next')).boxShadow,
          horizontalOverflow:document.documentElement.scrollWidth>innerWidth,
          scrollWidth:document.documentElement.scrollWidth,
          viewport:innerWidth
        };
      }""")
      issues=[]
      if response is None or response.status!=200:issues.append("HTTP status is not 200")
      if data["photoCount"]!=18 or data["loadedPreviewCount"]!=18:issues.append("Not all 18 previews load")
      if len(image_loads)!=18 or any(not x["complete"] or x["width"]<=0 for x in image_loads):issues.append("Image decode verification failed")
      if data["cityLinkCount"]!=76 or data["uniqueCityNames"]!=76 or not data["cityLinksArePlaceholders"]:issues.append("City links/unique values incorrect")
      if any(float(x.replace("px",""))<12.5 for x in data["cityFontSizes"]):issues.append("City text font too small")
      if not data["sectionOrder"]:issues.append("Gallery section order is incorrect")
      if data["horizontalOverflow"]:issues.append("Horizontal overflow")
      if any(x!="none" for x in [data["sliderBoxShadow"],data["previewBoxShadow"],data["mainArrowBoxShadow"]]):issues.append("Carousel has box shadows")
      shot=out/f"gallery-final-{name}.png"
      page.screenshot(path=str(shot),full_page=True,animations="disabled")

      # Enlarged image: click, arrow navigation, then pointer drag.
      page.locator("#equipment-gallery .gallery-slide").first.click()
      page.wait_for_selector("#gallery-lightbox:not([hidden])",timeout=5000)
      modal_initial=page.locator(".gallery-lightbox-counter").inner_text()
      modal_src=page.locator(".gallery-lightbox-image").get_attribute("src")
      modal_shadow=page.locator(".gallery-lightbox-image").evaluate("(el)=>getComputedStyle(el).boxShadow")
      page.locator(".gallery-lightbox-next").click()
      page.wait_for_timeout(350)
      modal_after_arrow=page.locator(".gallery-lightbox-counter").inner_text()
      stage=page.locator(".gallery-lightbox-stage").bounding_box()
      mx=stage["x"]+stage["width"]*.72
      my=stage["y"]+stage["height"]*.5
      page.mouse.move(mx,my)
      page.mouse.down()
      page.mouse.move(mx-min(190,stage["width"]*.42),my,steps=8)
      page.mouse.up()
      page.wait_for_timeout(380)
      modal_after_drag=page.locator(".gallery-lightbox-counter").inner_text()
      if modal_initial!="01 / 18" or modal_after_arrow!="02 / 18" or modal_after_drag!="03 / 18":issues.append("Lightbox arrow/drag navigation failed")
      if not modal_src or not modal_src.endswith("-full.jpg"):issues.append("Lightbox did not load original full image")
      if modal_shadow!="none":issues.append("Lightbox image has a shadow")
      page.locator(".gallery-lightbox-close").click()
      if page.locator("#gallery-lightbox").is_visible():issues.append("Lightbox did not close")

      # Main track: arrow and drag advance one item each.
      page.locator("#equipment-gallery .gallery-next").click()
      page.wait_for_timeout(520)
      main_after_arrow=page.locator("#equipment-gallery .gallery-current").inner_text()
      rect=page.locator("#equipment-gallery .gallery-viewport").bounding_box()
      sx=rect["x"]+rect["width"]*.72
      sy=rect["y"]+rect["height"]*.5
      page.mouse.move(sx,sy)
      page.mouse.down()
      page.mouse.move(sx-min(150,rect["width"]*.45),sy,steps=8)
      page.mouse.up()
      page.wait_for_timeout(520)
      main_after_drag=page.locator("#equipment-gallery .gallery-current").inner_text()
      if main_after_arrow!="02 / 18" or main_after_drag!="03 / 18":issues.append("Main carousel arrow/drag navigation failed")

      # City placeholders should not navigate yet.
      current_url=page.url
      page.locator("#geography .area-city-link").first.click(force=True)
      if page.url!=current_url:issues.append("City placeholder unexpectedly navigated")
      if page_errors:issues.append("JavaScript page errors: "+str(page_errors[:4]))
      report["viewports"][name]={
        "httpStatus":response.status if response else None,
        "layout":data,
        "imageLoads":image_loads,
        "lightboxInitial":modal_initial,
        "lightboxArrow":modal_after_arrow,
        "lightboxDrag":modal_after_drag,
        "lightboxSource":modal_src,
        "lightboxBoxShadow":modal_shadow,
        "mainArrow":main_after_arrow,
        "mainDrag":main_after_drag,
        "pageErrors":page_errors,
        "issues":issues,
        "screenshot":shot.name
      }
      page.close()
    browser.close()
  failed=[k for k,v in report["viewports"].items() if v["issues"]]
  if failed:
    report["status"]="needs_review"
    report["failed_viewports"]=failed
  (out/"gallery-final-browser-qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
  print("GALLERY_FINAL_BROWSER_QA="+report["status"].upper())
  print(json.dumps(report,ensure_ascii=False,indent=2))
  return 0 if report["status"]=="passed" else 1

if __name__=="__main__": raise SystemExit(main())
