from __future__ import annotations
import hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright

EXPECTED_SHA="6310d894dfe75adc7860fa7a76114f1b03eef501f7cc858889fbffd7c614a74c"
EXPECTED_FILES=["max.svg","whatsapp.svg"]
ANCHORS=["#equipment","#equipment-gallery","#nomenclature","#geography","#process","#advantages","#contacts"]
PHONE="tel:+79152925564"
EMAIL="mailto:zakaz@promskupka.ru"
WA="https://wa.me/79152925564"
MAX="https://max.ru/"

def main():
  out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
  out.mkdir(parents=True,exist_ok=True)
  api=SiteFilesApiClient.from_environment()
  raw=api.read_bytes("index.html")
  sha=hashlib.sha256(raw).hexdigest()
  listing=api.list_dir("assets/contact-ui",limit=100)
  names=sorted(x.get("name") for x in listing.get("items",[]) if isinstance(x,dict))
  audit={"index_sha256":sha,"expected_index_sha256":EXPECTED_SHA,"index_hash_matches":sha==EXPECTED_SHA,"contact_assets":names,"contact_assets_match":names==EXPECTED_FILES,"database_modified":False,"site_files_modified":False}
  (out/"live-audit.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")
  if sha!=EXPECTED_SHA or names!=EXPECTED_FILES:raise RuntimeError(f"Live site audit failed: {audit}")

  viewports={"desktop":{"width":1440,"height":1050},"tablet":{"width":900,"height":1000},"mobile":{"width":390,"height":844}}
  report={"status":"passed","viewports":{}}
  with sync_playwright() as p:
    chrome=os.path.join(os.environ.get("ProgramFiles",r"C:\Program Files"),"Google","Chrome","Application","chrome.exe")
    browser=p.chromium.launch(executable_path=chrome,headless=True)
    for label,vp in viewports.items():
      page=browser.new_page(viewport=vp,device_scale_factor=1)
      page_errors=[];console_errors=[]
      page.on("pageerror",lambda e:page_errors.append(str(e)))
      page.on("console",lambda msg:console_errors.append(msg.text) if msg.type=="error" else None)
      response=page.goto("https://prom-skupka.ru/?footer-contact-qa-final=20261206",wait_until="domcontentloaded",timeout=60000)
      page.wait_for_selector("#site-footer .footer-nav a",timeout=30000)
      page.wait_for_timeout(200)
      info=page.evaluate("""()=>{
        const header=document.querySelector('#site-header'),footer=document.querySelector('#site-footer');
        const mobile=header.querySelector('.mobile'),summary=mobile.querySelector('summary');
        const floating=document.querySelector('.floating-actions'),fr=floating.getBoundingClientRect();
        const expected=['#equipment','#equipment-gallery','#nomenclature','#geography','#process','#advantages','#contacts'];
        return {
          footerLinks:[...footer.querySelectorAll('.footer-nav a')].map(a=>a.getAttribute('href')),
          footerTargets:expected.map(h=>({href:h,exists:!!document.querySelector(h)})),
          headerNavDisplay:getComputedStyle(header.querySelector('.nav')).display,
          mobileMenuDisplay:getComputedStyle(mobile).display,
          mobileMenuParentPosition:getComputedStyle(mobile).position,
          summaryRect:(()=>{const r=summary.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width}})(),
          floatingRect:{right:Math.round(innerWidth-fr.right),bottom:Math.round(innerHeight-fr.bottom),width:Math.round(fr.width),height:Math.round(fr.height)},
          floatingItems:[...floating.querySelectorAll('.floating-action')].map(x=>({cls:x.className,visible:x.getBoundingClientRect().width>0,href:x.getAttribute('href'),aria:x.getAttribute('aria-label')})),
          contactButtonCount:document.querySelectorAll('#site-header .header-contact-trigger').length,
          footerPhone:footer.querySelector('.footer-phone')?.getAttribute('href'),
          footerEmail:footer.querySelector('.footer-email')?.getAttribute('href'),
          messengerLinks:[...document.querySelectorAll('a[href*="wa.me"],a[href="https://max.ru/"]')].map(a=>a.getAttribute('href')),
          icons:[...document.querySelectorAll('#site-header .header-social img,#site-footer .footer-socials img,.drawer-social img,.floating-action img')].map(i=>({src:i.getAttribute('src'),complete:i.complete,naturalWidth:i.naturalWidth})),
          overflow:document.documentElement.scrollWidth>innerWidth,
          viewport:innerWidth,scrollWidth:document.documentElement.scrollWidth
        };
      }""")
      issues=[]
      if response is None or response.status!=200:issues.append("HTTP status not 200")
      if info["footerLinks"]!=ANCHORS or any(not t["exists"] for t in info["footerTargets"]):issues.append("Footer links or anchor targets invalid")
      if info["contactButtonCount"]!=1:issues.append("Header phone drawer trigger count is not one")
      if info["footerPhone"]!=PHONE or info["footerEmail"]!=EMAIL:issues.append("Footer phone/email incorrect")
      if WA not in info["messengerLinks"] or MAX not in info["messengerLinks"]:issues.append("WhatsApp or MAX links missing")
      if any(not i["complete"] or i["naturalWidth"]==0 for i in info["icons"]):issues.append("Messenger logo failed to load")
      if len(info["floatingItems"])!=4 or any(not x["visible"] for x in info["floatingItems"][:3]):issues.append("Floating actions missing")
      if info["overflow"]:issues.append("Horizontal overflow")
      if label=="desktop" and info["headerNavDisplay"]=="none":issues.append("Desktop main navigation hidden")
      if label!="desktop" and info["mobileMenuDisplay"]=="none":issues.append("Mobile/tablet menu hidden")

      page.screenshot(path=str(out/f"footer-ui-{label}.png"),full_page=True,animations="disabled")

      # Smart header: hide on downward scroll, reveal on upward scroll.
      page.evaluate("window.scrollTo(0,260)")
      page.wait_for_timeout(450)
      header_down=page.locator("#site-header").get_attribute("class") or ""
      page.evaluate("window.scrollTo(0,170)")
      page.wait_for_timeout(450)
      header_up=page.locator("#site-header").get_attribute("class") or ""
      if "is-hidden" not in header_down:issues.append("Header not hidden on down-scroll")
      if "is-hidden" in header_up or "is-scrolled" not in header_up:issues.append("Header not revealed on up-scroll")

      # Open via the one header trigger, check the panel actually slides to the right edge.
      page.locator("#site-header .header-contact-trigger").click(timeout=5000)
      page.wait_for_function("()=>document.querySelector('#contact-drawer')?.classList.contains('is-open')",timeout=5000)
      drawer=page.evaluate("""()=>{
        const d=document.querySelector('#contact-drawer'),r=d.getBoundingClientRect();
        return {aria:d.getAttribute('aria-hidden'),right:Math.round(innerWidth-r.right),width:Math.round(r.width),
          phone:d.querySelector('.drawer-phone')?.getAttribute('href'),
          email:d.querySelector('.drawer-contact-row')?.getAttribute('href'),
          links:[...d.querySelectorAll('.drawer-social')].map(a=>a.getAttribute('href')),
          title:d.querySelector('h2')?.textContent.trim()};
      }""")
      if drawer["aria"]!="false" or drawer["right"]!=0:issues.append("Drawer did not slide in from right")
      if drawer["phone"]!=PHONE or drawer["email"]!=EMAIL:issues.append("Drawer phone/email incorrect")
      if WA not in drawer["links"] or MAX not in drawer["links"]:issues.append("Drawer messenger links incorrect")
      page.screenshot(path=str(out/f"footer-drawer-{label}.png"),full_page=False,animations="disabled")
      page.keyboard.press("Escape");page.wait_for_timeout(200)
      if page.locator("#contact-drawer").get_attribute("aria-hidden")!="true":issues.append("Escape did not close the drawer")

      # Floating phone opens same drawer; backdrop closes it.
      page.locator(".floating-phone").click(timeout=5000)
      page.wait_for_function("()=>document.querySelector('#contact-drawer')?.classList.contains('is-open')",timeout=5000)
      page.locator(".contact-backdrop").click(position={"x":10,"y":10})
      page.wait_for_timeout(200)
      if page.locator("#contact-drawer").get_attribute("aria-hidden")!="true":issues.append("Backdrop did not close the drawer")

      mobile_menu=None
      if label!="desktop":
        page.locator("#site-header .mobile summary").click()
        page.wait_for_timeout(100)
        mobile_menu=page.evaluate("""()=>{
          const d=document.querySelector('#site-header .mobile'),m=d.querySelector('.mobile-links'),r=m.getBoundingClientRect(),s=d.querySelector('summary').getBoundingClientRect();
          return {open:d.open,links:m.querySelectorAll('a').length,display:getComputedStyle(m).display,menuRect:{left:r.left,right:r.right,top:r.top,bottom:r.bottom},summaryRect:{left:s.left,right:s.right,bottom:s.bottom},insideViewport:r.left>=0&&r.right<=innerWidth};
        }""")
        if not mobile_menu["open"] or mobile_menu["links"]!=7 or mobile_menu["display"]=="none" or not mobile_menu["insideViewport"]:issues.append("Mobile/tablet dropdown menu is not positioned or visible correctly")
        page.evaluate("window.scrollTo(0,260)");page.wait_for_timeout(200)
        if "is-hidden" in (page.locator("#site-header").get_attribute("class") or ""):issues.append("Smart header hid while mobile menu was open")
        page.locator("#site-header .mobile summary").click()

      page.evaluate("window.scrollTo(0,680)");page.wait_for_timeout(300)
      top_visible="is-visible" in (page.locator(".floating-top").get_attribute("class") or "")
      if not top_visible:issues.append("Back-to-top button did not appear")
      if page_errors:issues.append("Page errors: "+str(page_errors[:4]))
      if console_errors:issues.append("Console errors: "+str(console_errors[:4]))
      report["viewports"][label]={"httpStatus":response.status if response else None,"layout":info,"headerDown":header_down,"headerUp":header_up,"drawer":drawer,"mobileMenu":mobile_menu,"topButtonVisible":top_visible,"pageErrors":page_errors,"consoleErrors":console_errors,"issues":issues}
      page.close()
    browser.close()
  failed=[k for k,v in report["viewports"].items() if v["issues"]]
  if failed:report["status"]="needs_review";report["failed_viewports"]=failed
  (out/"footer-contact-ui-browser-qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
  print("FOOTER_CONTACT_UI_FINAL_QA="+report["status"].upper())
  print(json.dumps(report,ensure_ascii=False,indent=2))
  return 0 if report["status"]=="passed" else 1

if __name__=="__main__":raise SystemExit(main())
