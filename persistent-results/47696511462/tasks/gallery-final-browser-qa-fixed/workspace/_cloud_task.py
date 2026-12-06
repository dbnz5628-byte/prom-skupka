from __future__ import annotations
import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

EXPECTED_CITIES = [
"Балашиха","Химки","Подольск","Королёв","Люберцы","Мытищи","Электросталь","Коломна","Одинцово","Железнодорожный","Серпухов","Красногорск","Орехово-Зуево","Щёлково","Сергиев Посад","Жуковский","Пушкино","Ногинск","Домодедово",
"Раменское","Долгопрудный","Воскресенск","Реутов","Клин","Лобня","Дубна","Егорьевск","Ступино","Павловский Посад","Наро-Фоминск","Дмитров","Чехов","Ивантеевка","Видное","Климовск","Фрязино","Лыткарино","Солнечногорск",
"Дзержинский","Троицк","Кашира","Протвино","Краснознаменск","Котельники","Истра","Щербинка","Юбилейный","Шатура","Можайск","Ликино-Дулёво","Луховицы","Дедовск","Красноармейск","Озёры","Зарайск","Лосино-Петровский","Волоколамск","Электрогорск","Кубинка","Старая Купавна","Куровское","Хотьково","Бронницы","Черноголовка","Рошаль","Пущино","Электроугли","Апрелевка","Московский","Голицыно","Звенигород","Пересвет","Руза","Талдом","Краснозаводск","Яхрома"
]

def main():
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    viewports = {
        "desktop": {"width": 1440, "height": 1100},
        "tablet": {"width": 820, "height": 1100},
        "mobile": {"width": 390, "height": 844},
    }
    report = {
        "status": "passed",
        "expected_gallery_photos": 18,
        "expected_city_names": 76,
        "viewports": {},
    }
    with sync_playwright() as p:
        chrome_path = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Google", "Chrome", "Application", "chrome.exe")
        browser = p.chromium.launch(executable_path=chrome_path, headless=True)
        for name, vp in viewports.items():
            page = browser.new_page(viewport=vp, device_scale_factor=1)
            page_errors = []
            console_errors = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            response = page.goto("https://prom-skupka.ru/?gallery-final-qa=20261206c", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#equipment-gallery .gallery-slide", timeout=30000)
            page.wait_for_timeout(250)
            image_loads = page.evaluate("""async () => {
              const images=[...document.querySelectorAll('#equipment-gallery .gallery-slide img')];
              images.forEach(img=>img.loading='eager');
              await Promise.all(images.map(img=>img.decode().catch(()=>null)));
              return images.map(img=>({src:img.getAttribute('src'),complete:img.complete,width:img.naturalWidth,height:img.naturalHeight}));
            }""")
            layout = page.evaluate("""() => {
              const gallery=document.querySelector('#equipment-gallery');
              const slides=[...gallery.querySelectorAll('.gallery-slide')];
              const links=[...document.querySelectorAll('#geography .area-city-link')];
              const first=slides[0];
              return {
                title:gallery.querySelector('h2')?.textContent.trim(),
                photoCount:slides.length,
                loadedPreviewCount:slides.filter(s=>s.querySelector('img').complete&&s.querySelector('img').naturalWidth>0).length,
                visiblePerView:innerWidth<=620?1:(innerWidth<=900?2:3),
                cityCount:links.length,
                uniqueCityCount:new Set(links.map(a=>a.textContent.trim())).size,
                cityNames:links.map(a=>a.textContent.trim()),
                cityFontSizes:[...new Set(links.map(a=>getComputedStyle(a).fontSize))],
                cityPlaceholders:links.every(a=>a.getAttribute('href')==='#geography'&&a.getAttribute('aria-disabled')==='true'&&!!a.dataset.city),
                mainSliderBoxShadow:getComputedStyle(first).boxShadow,
                thumbBoxShadow:getComputedStyle(first.querySelector('img')).boxShadow,
                mainArrowBoxShadow:getComputedStyle(gallery.querySelector('.gallery-next')).boxShadow,
                lightboxBoxShadow:getComputedStyle(document.querySelector('.gallery-lightbox-image')).boxShadow,
                sectionOrder:!!((gallery.compareDocumentPosition(document.querySelector('#nomenclature'))&Node.DOCUMENT_POSITION_FOLLOWING)&&(document.querySelector('#nomenclature').compareDocumentPosition(document.querySelector('#geography'))&Node.DOCUMENT_POSITION_FOLLOWING)),
                horizontalOverflow:document.documentElement.scrollWidth>innerWidth,
                scrollWidth:document.documentElement.scrollWidth,
                viewportWidth:innerWidth
              };
            }""")
            issues = []
            if response is None or response.status != 200: issues.append("HTTP status is not 200")
            if layout["photoCount"] != 18 or layout["loadedPreviewCount"] != 18: issues.append("Not all 18 preview images loaded")
            if len(image_loads) != 18 or any(not item["complete"] or item["width"] <= 0 for item in image_loads): issues.append("Image decoding failed")
            if layout["cityCount"] != 76 or layout["uniqueCityCount"] != 76 or set(layout["cityNames"]) != set(EXPECTED_CITIES): issues.append("City list integrity failed")
            if not layout["cityPlaceholders"]: issues.append("City links are not disabled placeholders")
            if any(float(size.replace("px","")) < 12.5 for size in layout["cityFontSizes"]): issues.append("City font size is too small")
            if not layout["sectionOrder"]: issues.append("Gallery section order is incorrect")
            if layout["horizontalOverflow"]: issues.append("Horizontal overflow")
            shadows = [layout["mainSliderBoxShadow"],layout["thumbBoxShadow"],layout["mainArrowBoxShadow"],layout["lightboxBoxShadow"]]
            if any(shadow != "none" for shadow in shadows): issues.append("Gallery shadows are not fully removed")

            screenshot = out / f"gallery-final-{name}.png"
            page.screenshot(path=str(screenshot), full_page=True, animations="disabled")

            # Click an image: modal should open with a full-size original.
            page.locator("#equipment-gallery .gallery-slide").first.click(timeout=7000)
            page.wait_for_function("() => {const m=document.querySelector('#gallery-lightbox');return m && !m.hidden && getComputedStyle(m).display!=='none';}", timeout=7000)
            modal_initial = page.locator(".gallery-lightbox-counter").inner_text()
            modal_source = page.locator(".gallery-lightbox-image").get_attribute("src")
            modal_image_loaded = page.locator(".gallery-lightbox-image").evaluate("(img)=>img.complete && img.naturalWidth>0")
            page.locator(".gallery-lightbox-next").click()
            page.wait_for_timeout(350)
            modal_after_arrow = page.locator(".gallery-lightbox-counter").inner_text()
            stage = page.locator(".gallery-lightbox-stage").bounding_box()
            mx = stage["x"] + stage["width"] * .72
            my = stage["y"] + stage["height"] * .5
            page.mouse.move(mx,my)
            page.mouse.down()
            page.mouse.move(mx-min(190,stage["width"]*.42),my,steps=8)
            page.mouse.up()
            page.wait_for_timeout(420)
            modal_after_drag = page.locator(".gallery-lightbox-counter").inner_text()
            if modal_initial != "01 / 18" or modal_after_arrow != "02 / 18" or modal_after_drag != "03 / 18": issues.append("Lightbox arrow/drag navigation failed")
            if not modal_source or not modal_source.endswith("-full.jpg") or not modal_image_loaded: issues.append("Lightbox did not load a full-size image")
            page.locator(".gallery-lightbox-close").click()
            if page.locator("#gallery-lightbox").is_visible(): issues.append("Lightbox close button failed")

            # Main carousel arrow and horizontal drag.
            page.locator("#equipment-gallery .gallery-next").click()
            page.wait_for_timeout(500)
            main_after_arrow = page.locator("#equipment-gallery .gallery-current").inner_text()
            track_box = page.locator("#equipment-gallery .gallery-viewport").bounding_box()
            sx = track_box["x"] + track_box["width"]*.72
            sy = track_box["y"] + track_box["height"]*.5
            page.mouse.move(sx,sy)
            page.mouse.down()
            page.mouse.move(sx-min(150,track_box["width"]*.45),sy,steps=8)
            page.mouse.up()
            page.wait_for_timeout(500)
            main_after_drag = page.locator("#equipment-gallery .gallery-current").inner_text()
            if main_after_arrow != "02 / 18" or main_after_drag != "03 / 18": issues.append("Main carousel arrow/drag navigation failed")

            # City link is present but does not navigate while destination pages are placeholders.
            current_url = page.url
            page.locator("#geography .area-city-link").first.click(force=True)
            if page.url != current_url: issues.append("City placeholder link navigated before its page exists")
            if page_errors: issues.append("JavaScript page errors: " + str(page_errors[:4]))
            if console_errors: issues.append("Console errors: " + str(console_errors[:4]))

            report["viewports"][name] = {
                "httpStatus": response.status if response else None,
                "layout": layout,
                "previewImagesLoaded": len([item for item in image_loads if item["complete"] and item["width"] > 0]),
                "lightboxInitial": modal_initial,
                "lightboxArrow": modal_after_arrow,
                "lightboxDrag": modal_after_drag,
                "lightboxOriginal": modal_source,
                "lightboxImageLoaded": modal_image_loaded,
                "mainCarouselArrow": main_after_arrow,
                "mainCarouselDrag": main_after_drag,
                "pageErrors": page_errors,
                "consoleErrors": console_errors,
                "issues": issues,
                "screenshot": screenshot.name
            }
            page.close()
        browser.close()
    failed = [name for name,item in report["viewports"].items() if item["issues"]]
    if failed:
        report["status"] = "needs_review"
        report["failed_viewports"] = failed
    (out / "gallery-final-browser-qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("GALLERY_FINAL_BROWSER_QA=" + report["status"].upper())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
