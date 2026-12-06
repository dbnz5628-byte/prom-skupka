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
      page_errors=[];console_errors=[];failed_requests=[]
      page.on("pageerror",lambda e:page_errors.append(str(e)))
      page.on("console",lambda msg:console_errors.append(msg.text) if msg.type=="error" else None)
      page.on("requestfailed",lambda req:failed_requests.append({"url":req.url,"failure":req.failure}))
      response=page.goto("https://prom-skupka.ru/?footer-contact-qa-animated=20261206",wait_until="domcontentloaded",timeout=60000)
      page.wait_for_selector("#site-footer .footer-nav a",timeout=30000)
      icon_loads=page.evaluate("""async()=>{
        const imgs=[...document.querySelectorAll('#site-header .header-social img,#site-footer .footer-socials img,.drawer-social img,.floating-action img')];
        await Promise.all(imgs.map(async img=>{
          if(!img.complete){await new Promise(resolve=>{img.addEventListener('load',resolve,{once:true});img.addEventListener('error',resolve,{once:true});setTimeout(resolve,3000);});}
          try{await img.decode();}catch(e){}
        }));
        return imgs.map(i=>({src:i.getAttribute('src'),complete:i.complete,naturalWidth:i.naturalWidth,naturalHeight:i.naturalHeight}));
      }""")
      info=page.evaluate("""()=>{
        const h=document.querySelector('#site-header'),f=document.querySelector('#site-footer');
        const mobile=h.querySelector('.mobile'),summary=mobile.querySelector('summary'),floating=document.querySelector('.floating-actions'),r=floating.getBoundingClientRect();
        const expected=['#equipment','#equipment-gallery','#nomenclature','#geography','#process','#advantages','#contacts'];
        return {
          footerLinks:[...f.querySelectorAll('.footer-nav a')].map(a=>a.getAttribute('href')),
          footerTargets:expected.map(x=>({href:x,exists:!!document.querySelector(x)})),
          headerNav:getComputedStyle(h.querySelector('.nav')).display,
          mobileMenu:getComputedStyle(mobile).display,
          mobileMenuPosition:getComputedStyle(mobile).position,
          summaryWidth:summary.getBoundingClientRect().width,
          floating:{right:Math.round(innerWidth-r.right),bottom:Math.round(innerHeight-r.bottom),count:floating.querySelectorAll('.floating-action').length,items:[...floating.querySelectorAll('.floating-action')].map(a=>({cls:a.className,visible:a.getBoundingClientRect().width>0,href:a.getAttribute('href')}))},
          phoneTriggerCount:document.querySelectorAll('#site-header .header-contact-trigger').length,
          footerPhone:f.querySelector('.footer-phone')?.getAttribute('href'),
          footerEmail:f.querySelector('.footer-email')?.getAttribute('href'),
          overflow:document.documentElement.scrollWidth>innerWidth,
          viewport:innerWidth,scrollWidth:document.documentElement.scrollWidth
        };
      }""")
      issues=[]
      if response is None or response.status!=200:issues.append("HTTP status not 200")
      if info["footerLinks"]!=ANCHORS or any(not x["exists"] for x in info["footerTargets"]):issues.append("Footer menu missing anchor")
      if info["phoneTriggerCount"]!=1:issues.append("Header phone trigger count incorrect")
      if info["footerPhone"]!=PHONE or info["footerEmail"]!=EMAIL:issues.append("Footer contacts incorrect")
      if len(icon_loads)!=8 or any(x["naturalWidth"]==0 for x in icon_loads):issues.append("Messenger icons did not decode")
      if info["floating"]["count"]!=4 or any(not x["visible"] for x in info["floating"]["items"][:3]):issues.append("Floating actions missing")
      if info["overflow"]:issues.append("Horizontal overflow")
      if label=="desktop" and info["headerNav"]=="none":issues.append("Desktop nav hidden")
      if label!="desktop" and info["mobileMenu"]=="none":issues.append("Mobile nav hidden")
      page.screenshot(path=str(out/f"footer-ui-{label}.png"),full_page=True,animations="disabled")

      # Scroll direction must hide and reveal the smart sticky header.
      page.evaluate("window.scrollTo(0,260)");page.wait_for_timeout(450)
      down=page.locator("#site-header").get_attribute("class") or ""
      page.evaluate("window.scrollTo(0,170)");page.wait_for_timeout(450)
      up=page.locator("#site-header").get_attribute("class") or ""
      if "is-hidden" not in down:issues.append("Smart header did not hide while scrolling down")
      if "is-hidden" in up or "is-scrolled" not in up:issues.append("Smart header did not reappear while scrolling up")

      # Header phone opens right drawer; wait for its CSS transition to finish.
      page.locator("#site-header .header-contact-trigger").click(timeout=5000)
      page.wait_for_function("""()=>{
        const d=document.querySelector('#contact-drawer');
        return d&&d.classList.contains('is-open')&&d.getAttribute('aria-hidden')==='false'&&Math.abs(d.getBoundingClientRect().right-window.innerWidth)<1;
      }""",timeout=3000)
      drawer=page.evaluate("""()=>{
        const d=document.querySelector('#contact-drawer'),r=d.getBoundingClientRect();
        return {aria:d.getAttribute('aria-hidden'),right:Math.round(innerWidth-r.right),width:Math.round(r.width),
          phone:d.querySelector('.drawer-phone')?.getAttribute('href'),email:d.querySelector('.drawer-contact-row')?.getAttribute('href'),
          links:[...d.querySelectorAll('.drawer-social')].map(a=>a.getAttribute('href'))};
      }""")
      if abs(drawer["right"])>1 or drawer["aria"]!="false":issues.append("Right contact drawer did not open")
      if drawer["phone"]!=PHONE or drawer["email"]!=EMAIL or WA not in drawer["links"] or MAX not in drawer["links"]:issues.append("Drawer contact links incorrect")
      page.screenshot(path=str(out/f"footer-drawer-{label}.png"),full_page=False,animations="disabled")
      page.keyboard.press("Escape");page.wait_for_timeout(250)
      if page.locator("#contact-drawer").get_attribute("aria-hidden")!="true":issues.append("Escape close failed")

      # Floating phone and backdrop.
      page.locator(".floating-phone").click(timeout=5000)
      page.wait_for_function("()=>document.querySelector('#contact-drawer')?.classList.contains('is-open')&&Math.abs(document.querySelector('#contact-drawer').getBoundingClientRect().right-window.innerWidth)<1",timeout=4000)
      drawer_box=page.locator("#contact-drawer").bounding_box()
      if label!="mobile" and drawer_box and drawer_box["x"]>24:
        # Click the visible dimmed area just outside the drawer.
        outside_x=max(12,drawer_box["x"]-16)
        page.mouse.click(outside_x, min(120, vp["height"]-20))
        page.wait_for_function("()=>document.querySelector('#contact-drawer')?.getAttribute('aria-hidden')==='true'",timeout=3000)
        if page.locator("#contact-drawer").get_attribute("aria-hidden")!="true":issues.append("Backdrop click did not close the drawer")
      else:
        page.locator(".drawer-close").click()
        page.wait_for_function("()=>document.querySelector('#contact-drawer')?.getAttribute('aria-hidden')==='true'",timeout=3000)
        if page.locator("#contact-drawer").get_attribute("aria-hidden")!="true":issues.append("Drawer close button did not close the panel")

      # Open mobile dropdown and verify scroll doesn't hide it.
      mobile_menu=None
      if label!="desktop":
        page.locator("#site-header .mobile summary").click()
        page.wait_for_timeout(150)
        mobile_menu=page.evaluate("""()=>{
          const d=document.querySelector('#site-header .mobile'),m=d.querySelector('.mobile-links'),r=m.getBoundingClientRect();
          return {open:d.open,links:m.querySelectorAll('a').length,display:getComputedStyle(m).display,insideViewport:r.left>=0&&r.right<=innerWidth};
        }""")
        if not mobile_menu["open"] or mobile_menu["links"]!=7 or mobile_menu["display"]=="none" or not mobile_menu["insideViewport"]:issues.append("Mobile menu dropdown not correctly visible")
        page.evaluate("window.scrollTo(0,280)");page.wait_for_timeout(250)
        if "is-hidden" in (page.locator("#site-header").get_attribute("class") or ""):issues.append("Smart header hid while mobile menu was open")
        page.locator("#site-header .mobile summary").click()

      page.evaluate("window.scrollTo(0,680)");page.wait_for_timeout(350)
      top="is-visible" in (page.locator(".floating-top").get_attribute("class") or "")
      if not top:issues.append("Back-to-top does not appear")
      if page_errors:issues.append("JavaScript errors: "+str(page_errors[:4]))
      if console_errors:issues.append("Console errors: "+str(console_errors[:4]))
      report["viewports"][label]={"httpStatus":response.status if response else None,"layout":info,"iconLoads":icon_loads,"headerDown":down,"headerUp":up,"drawer":drawer,"mobileMenu":mobile_menu,"topButtonVisible":top,"pageErrors":page_errors,"consoleErrors":console_errors,"failedRequests":failed_requests[:12],"issues":issues}
      page.close()
    browser.close()
  failed=[k for k,v in report["viewports"].items() if v["issues"]]
  if failed:report["status"]="needs_review";report["failed_viewports"]=failed
  (out/"footer-contact-ui-browser-qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
  print("FOOTER_CONTACT_UI_FINAL_QA="+report["status"].upper())
  print(json.dumps(report,ensure_ascii=False,indent=2))
  return 0 if report["status"]=="passed" else 1

if __name__=="__main__":raise SystemExit(main())
