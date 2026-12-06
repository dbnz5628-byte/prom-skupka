from __future__ import annotations
import hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

EXPECTED_SHA="e3f3823ca8f6bde0bdba66bc4653cd585998dfbbbf2bfbf31965729f9158d2e5"
EXPECTED_CITIES=[
"Балашиха","Химки","Подольск","Королёв","Люберцы","Мытищи","Электросталь","Коломна","Одинцово","Железнодорожный","Серпухов","Красногорск","Орехово-Зуево","Щёлково","Сергиев Посад","Жуковский","Пушкино","Ногинск","Домодедово",
"Раменское","Долгопрудный","Воскресенск","Реутов","Клин","Лобня","Дубна","Егорьевск","Ступино","Павловский Посад","Наро-Фоминск","Дмитров","Чехов","Ивантеевка","Видное","Климовск","Фрязино","Лыткарино","Солнечногорск",
"Дзержинский","Троицк","Кашира","Протвино","Краснознаменск","Котельники","Истра","Щербинка","Юбилейный","Шатура","Можайск","Ликино-Дулёво","Луховицы","Дедовск","Красноармейск","Озёры","Зарайск","Лосино-Петровский","Волоколамск","Электрогорск","Кубинка","Старая Купавна","Куровское","Хотьково","Бронницы","Черноголовка","Рошаль","Пущино","Электроугли","Апрелевка","Московский","Голицыно","Звенигород","Пересвет","Руза","Талдом","Краснозаводск","Яхрома"
]

def main():
    out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True,exist_ok=True)
    api=SiteFilesApiClient.from_environment()
    raw=api.read_bytes("index.html")
    live_sha=hashlib.sha256(raw).hexdigest()
    directory=api.list_dir("assets/equipment-gallery",limit=100)
    names=sorted(x.get("name") for x in directory.get("items",[]) if isinstance(x,dict))
    expected_files=sorted(f"equipment-{i:02d}-{kind}.jpg" for i in range(1,19) for kind in ("full","preview"))
    audit={
      "live_index_sha256":live_sha,
      "expected_index_sha256":EXPECTED_SHA,
      "index_hash_matches":live_sha==EXPECTED_SHA,
      "gallery_file_count":len(names),
      "gallery_assets_match":names==expected_files,
      "missing_assets":sorted(set(expected_files)-set(names)),
      "unexpected_assets":sorted(set(names)-set(expected_files)),
      "database_modified":False
    }
    (out/"live-site-audit.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")
    if live_sha!=EXPECTED_SHA or names!=expected_files:
        raise RuntimeError(f"Live site audit failed: {audit}")

    viewports={"desktop":{"width":1440,"height":1100},"tablet":{"width":768,"height":1100},"mobile":{"width":390,"height":844}}
    report={"status":"passed","live_index_sha256":live_sha,"gallery_asset_count":len(names),"viewports":{}}
    with sync_playwright() as p:
        chrome_path=os.path.join(os.environ.get("ProgramFiles",r"C:\Program Files"),"Google","Chrome","Application","chrome.exe")
        browser=p.chromium.launch(executable_path=chrome_path,headless=True)
        for label,vp in viewports.items():
            page=browser.new_page(viewport=vp,device_scale_factor=1)
            page_errors=[]
            console_errors=[]
            page.on("pageerror",lambda e:page_errors.append(str(e)))
            page.on("console",lambda msg:console_errors.append(msg.text) if msg.type=="error" else None)
            response=page.goto("https://prom-skupka.ru/?gallery-qa-passed=20261206",wait_until="domcontentloaded",timeout=60000)
            page.wait_for_selector("#equipment-gallery .gallery-slide",timeout=30000)
            preview_loads=page.evaluate("""async()=>{
              const imgs=[...document.querySelectorAll('#equipment-gallery .gallery-slide img')];
              imgs.forEach(img=>img.loading='eager');
              await Promise.all(imgs.map(img=>img.decode().catch(()=>null)));
              return imgs.map(img=>({complete:img.complete,width:img.naturalWidth,height:img.naturalHeight}));
            }""")
            layout=page.evaluate("""()=>{
              const g=document.querySelector('#equipment-gallery');
              const slides=[...g.querySelectorAll('.gallery-slide')];
              const links=[...document.querySelectorAll('#geography .area-city-link')];
              const first=slides[0];
              return {
                galleryPhotos:slides.length,
                loadedPreviews:slides.filter(s=>s.querySelector('img').complete&&s.querySelector('img').naturalWidth>0).length,
                cityCount:links.length,
                uniqueCities:new Set(links.map(a=>a.textContent.trim())).size,
                cityFontSizes:[...new Set(links.map(a=>getComputedStyle(a).fontSize))],
                cityLinksDisabled:links.every(a=>a.getAttribute('href')==='#geography'&&a.getAttribute('aria-disabled')==='true'&&!!a.dataset.city),
                galleryBeforeNomenclature:!!(g.compareDocumentPosition(document.querySelector('#nomenclature'))&Node.DOCUMENT_POSITION_FOLLOWING),
                nomenclatureBeforeGeography:!!(document.querySelector('#nomenclature').compareDocumentPosition(document.querySelector('#geography'))&Node.DOCUMENT_POSITION_FOLLOWING),
                shadows:[
                  getComputedStyle(first).boxShadow,
                  getComputedStyle(first.querySelector('img')).boxShadow,
                  getComputedStyle(g.querySelector('.gallery-next')).boxShadow,
                  getComputedStyle(document.querySelector('.gallery-lightbox-image')).boxShadow
                ],
                viewportWidth:innerWidth,
                scrollWidth:document.documentElement.scrollWidth,
                horizontalOverflow:document.documentElement.scrollWidth>innerWidth
              };
            }""")
            issues=[]
            if response is None or response.status!=200:issues.append("HTTP status is not 200")
            if layout["galleryPhotos"]!=18 or layout["loadedPreviews"]!=18 or len(preview_loads)!=18:issues.append("All 18 previews did not load")
            if layout["cityCount"]!=76 or layout["uniqueCities"]!=76 or not layout["cityLinksDisabled"]:issues.append("The 76 city placeholders are incorrect")
            min_font=15 if label=="desktop" else (14 if label in ("tablet","mobile") else 13)
            if any(float(size.replace("px",""))<min_font for size in layout["cityFontSizes"]):issues.append(f"City font below {min_font}px")
            if not layout["galleryBeforeNomenclature"] or not layout["nomenclatureBeforeGeography"]:issues.append("Section order is incorrect")
            if any(shadow!="none" for shadow in layout["shadows"]):issues.append("A gallery element has a shadow")
            if layout["horizontalOverflow"]:issues.append("Horizontal overflow")

            screenshot=out/f"gallery-final-{label}.png"
            page.screenshot(path=str(screenshot),full_page=True,animations="disabled")

            # Click an image and wait for the full-size original to finish loading.
            page.locator("#equipment-gallery .gallery-slide").first.click(timeout=7000)
            page.wait_for_function("""()=>{
              const m=document.querySelector('#gallery-lightbox');
              const img=document.querySelector('.gallery-lightbox-image');
              return m && !m.hidden && getComputedStyle(m).display!=='none' && img && img.complete && img.naturalWidth>0;
            }""",timeout=12000)
            modal_initial=page.locator(".gallery-lightbox-counter").inner_text()
            modal_source=page.locator(".gallery-lightbox-image").get_attribute("src")
            modal_loaded=page.locator(".gallery-lightbox-image").evaluate("(img)=>img.complete&&img.naturalWidth>0")
            page.locator(".gallery-lightbox-next").click()
            page.wait_for_timeout(300)
            modal_after_arrow=page.locator(".gallery-lightbox-counter").inner_text()
            stage=page.locator(".gallery-lightbox-stage").bounding_box()
            mx=stage["x"]+stage["width"]*.72
            my=stage["y"]+stage["height"]*.5
            page.mouse.move(mx,my)
            page.mouse.down()
            page.mouse.move(mx-min(190,stage["width"]*.42),my,steps=8)
            page.mouse.up()
            page.wait_for_timeout(400)
            modal_after_drag=page.locator(".gallery-lightbox-counter").inner_text()
            if modal_initial!="01 / 18" or modal_after_arrow!="02 / 18" or modal_after_drag!="03 / 18":issues.append("Lightbox arrow/drag navigation failed")
            if not modal_source or not modal_source.endswith("-full.jpg") or not modal_loaded:issues.append("Original full-size image did not load")
            page.locator(".gallery-lightbox-close").click()
            if page.locator("#gallery-lightbox").is_visible():issues.append("Lightbox close failed")

            # Main carousel arrow and drag.
            page.locator("#equipment-gallery .gallery-next").click()
            page.wait_for_timeout(500)
            main_arrow=page.locator("#equipment-gallery .gallery-current").inner_text()
            track=page.locator("#equipment-gallery .gallery-viewport").bounding_box()
            sx=track["x"]+track["width"]*.72
            sy=track["y"]+track["height"]*.5
            page.mouse.move(sx,sy)
            page.mouse.down()
            page.mouse.move(sx-min(150,track["width"]*.45),sy,steps=8)
            page.mouse.up()
            page.wait_for_timeout(500)
            main_drag=page.locator("#equipment-gallery .gallery-current").inner_text()
            if main_arrow!="02 / 18" or main_drag!="03 / 18":issues.append("Main carousel arrow/drag navigation failed")

            city_url=page.url
            page.locator("#geography .area-city-link").first.click(force=True)
            if page.url!=city_url:issues.append("City placeholder navigated")
            if page_errors:issues.append("JavaScript errors: "+str(page_errors[:4]))
            if console_errors:issues.append("Console errors: "+str(console_errors[:4]))
            report["viewports"][label]={
              "httpStatus":response.status if response else None,
              "layout":layout,
              "previewLoads":sum(1 for x in preview_loads if x["complete"] and x["width"]>0),
              "lightbox":{"initial":modal_initial,"arrow":modal_after_arrow,"drag":modal_after_drag,"original":modal_source,"loaded":modal_loaded},
              "mainCarousel":{"arrow":main_arrow,"drag":main_drag},
              "pageErrors":page_errors,
              "consoleErrors":console_errors,
              "issues":issues,
              "screenshot":screenshot.name
            }
            page.close()
        browser.close()
    failed=[name for name,item in report["viewports"].items() if item["issues"]]
    if failed:
        report["status"]="needs_review"
        report["failed_viewports"]=failed
    (out/"gallery-final-browser-qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("GALLERY_FINAL_BROWSER_QA="+report["status"].upper())
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report["status"]=="passed" else 1

if __name__=="__main__":
    raise SystemExit(main())
