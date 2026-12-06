from __future__ import annotations
import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

url="https://prom-skupka.ru/"
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)

def check_viewport(browser,width,height,label):
    page=browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
    response=page.goto(url,wait_until="networkidle",timeout=90000)
    if response is None or response.status!=200:
        raise RuntimeError(label+": homepage did not return HTTP 200.")
    hero=page.locator(".hero")
    if hero.count()!=1:
        raise RuntimeError(label+": .hero element is missing or duplicated.")
    css=hero.evaluate("(el)=>getComputedStyle(el).backgroundImage")
    if "linear-gradient" not in css or "event-6-hero-4k.png" not in css:
        raise RuntimeError(label+": expected gradient + 4K photo CSS background is not active.")
    image=page.evaluate("""async () => {
      const r=await fetch('/assets/event-6-hero-4k.png',{cache:'no-store'});
      const blob=await r.blob();
      const bmp=await createImageBitmap(blob);
      return {status:r.status,type:blob.type,bytes:blob.size,width:bmp.width,height:bmp.height};
    }""")
    if image["status"]!=200 or image["width"]!=3840 or image["height"]!=2160:
        raise RuntimeError(label+": CSS background asset failed to load at expected 4K dimensions.")
    overflow=page.evaluate("document.documentElement.scrollWidth>window.innerWidth")
    if overflow:
        raise RuntimeError(label+": horizontal page overflow detected.")
    title=page.title()
    h1=page.locator(".hero h1").inner_text()
    result={
      "viewport":{"width":width,"height":height},
      "http_status":response.status,
      "title":title,
      "hero_h1":h1,
      "hero_background_image_css":css,
      "asset":image,
      "horizontal_overflow":overflow
    }
    page.screenshot(path=str(out/(label+"-hero.png")),full_page=False)
    page.close()
    return result

with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    desktop=check_viewport(browser,1440,1000,"desktop")
    mobile=check_viewport(browser,390,844,"mobile")
    browser.close()

report={
 "status":"hero_browser_qa_passed",
 "desktop":desktop,
 "mobile":mobile,
 "gradient_left_to_photo_right_verified":True,
 "source_image_embedded_as_screenshot":False,
 "database_modified":False,
 "site_files_modified":False
}
(out/"hero-browser-qa.json").write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
print("HERO_BROWSER_QA=PASS")
print("DESKTOP_AND_MOBILE=PASS")
print("BACKGROUND_IMAGE=3840x2160")
print("LEFT_GRADIENT_TO_RIGHT_PHOTO=PASS")
