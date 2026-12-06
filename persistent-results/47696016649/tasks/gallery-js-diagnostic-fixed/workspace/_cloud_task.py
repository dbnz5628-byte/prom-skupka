from __future__ import annotations
import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

def main():
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    report = {"status": "diagnostic", "viewports": {}}
    with sync_playwright() as p:
        chrome_path = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Google", "Chrome", "Application", "chrome.exe")
        browser = p.chromium.launch(executable_path=chrome_path, headless=True)
        for name, vp in {
            "desktop": {"width": 1440, "height": 1100},
            "mobile": {"width": 390, "height": 844},
        }.items():
            page = browser.new_page(viewport=vp)
            errors = []
            console_errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            response = page.goto("https://prom-skupka.ru/?gallery-diagnostic=20261206b", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#equipment-gallery .gallery-slide", timeout=30000)
            before = page.evaluate("""() => {
              const root=document.querySelector('#equipment-gallery');
              const slide=root.querySelector('.gallery-slide');
              const rect=slide.getBoundingClientRect();
              const scripts=[...document.scripts].map(s=>s.textContent).filter(s=>s.includes("equipment-gallery"));
              let syntaxError=null;
              try { new Function(scripts[scripts.length-1]); } catch(e) { syntaxError=String(e); }
              const modal=document.querySelector('#gallery-lightbox');
              return {
                galleryExists:!!root, slideCount:root.querySelectorAll('.gallery-slide').length,
                slideRect:{x:rect.x,y:rect.y,width:rect.width,height:rect.height},
                slideDisplay:getComputedStyle(slide).display,
                slidePointerEvents:getComputedStyle(slide).pointerEvents,
                modalExists:!!modal, modalHidden:modal?.hidden,
                scriptCount:scripts.length, scriptLength:scripts[scripts.length-1]?.length,
                syntaxError,
                cityLinks:document.querySelectorAll('#geography .area-city-link').length,
                cityFont:getComputedStyle(document.querySelector('#geography .area-city-link')).fontSize
              };
            }""")
            page.evaluate("""() => {
              window.__galleryClickCaptured=0;
              document.querySelector('.gallery-slide').addEventListener('click',()=>window.__galleryClickCaptured++,true);
            }""")
            click_error = None
            try:
                page.locator("#equipment-gallery .gallery-slide").first.click(timeout=7000)
            except Exception as exc:
                click_error = str(exc)
            page.wait_for_timeout(300)
            after = page.evaluate("""() => {
              const modal=document.querySelector('#gallery-lightbox');
              return {
                captureCount:window.__galleryClickCaptured,
                modalHidden:modal?.hidden,
                modalDisplay:modal?getComputedStyle(modal).display:null,
                modalCounter:document.querySelector('.gallery-lightbox-counter')?.textContent,
                modalImage:document.querySelector('.gallery-lightbox-image')?.getAttribute('src'),
                activeElementClass:document.activeElement?.className
              };
            }""")
            screenshot_path = out / f"gallery-diagnostic-{name}.png"
            page.screenshot(path=str(screenshot_path), full_page=True, animations="disabled")
            report["viewports"][name] = {
                "httpStatus": response.status if response else None,
                "beforeClick": before,
                "afterClick": after,
                "clickError": click_error,
                "pageErrors": errors,
                "consoleErrors": console_errors,
                "screenshot": screenshot_path.name
            }
            page.close()
        browser.close()
    (out / "gallery-js-diagnostic.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
