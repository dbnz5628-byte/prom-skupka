from __future__ import annotations
import hashlib, json, os, re, sys, urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

class AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.anchors=[]
        self.stack=[]
        self.elements=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="a":
            self.stack.append({"href":a.get("href"),"class":a.get("class",""),"id":a.get("id",""),"title":a.get("title",""),"aria":a.get("aria-label",""),"text":[]})
        self.elements.append({"tag":tag,**{k:a.get(k) for k in ("id","class","href","title","aria-label","data-target","data-bs-target") if a.get(k) is not None}})
    def handle_endtag(self,tag):
        if tag=="a" and self.stack:
            item=self.stack.pop()
            item["text"]=" ".join(x for x in item["text"] if x)
            self.anchors.append(item)
    def handle_data(self,data):
        t=data.strip()
        if t:
            for a in self.stack:a["text"].append(t)

def get_url(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"})
    with urllib.request.urlopen(req,timeout=45) as r:
        data=r.read(15*1024*1024+1)
        if len(data)>15*1024*1024: raise RuntimeError("HTML exceeds 15 MiB")
        return data, r.status, r.geturl(), r.headers.get("Content-Type","")

def main():
    out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True,exist_ok=True)
    api=SiteFilesApiClient.from_environment()
    handler=api.handler_capabilities()
    ping=api.ping()
    caps=api.capabilities(refresh=True)
    features=caps.get("features",{}) if isinstance(caps,dict) else {}
    current=api.read_bytes("index.html")
    current_sha=hashlib.sha256(current).hexdigest()
    current_html=current.decode("utf-8-sig",errors="replace")
    (out/"prom-skupka-current.html").write_bytes(current)
    (out/"handler-preflight.json").write_text(json.dumps({
        "handler_version":handler.get("capabilities",{}).get("handler",{}).get("version") if isinstance(handler,dict) else None,
        "site_files_api_reachable":isinstance(ping,dict),
        "available_features":sorted(k for k,v in features.items() if v is True) if isinstance(features,dict) else [],
        "database_configured":features.get("database") is True if isinstance(features,dict) else False,
        "database_modified":False,
        "site_files_modified":False
    },ensure_ascii=False,indent=2),encoding="utf-8")
    own=AnchorParser(); own.feed(current_html)
    own_anchor=[a for a in own.anchors if a.get("href")]
    navs=[a for a in own_anchor if a.get("href","").startswith("#") or "menu" in a.get("class","").lower()]
    contacts=[a for a in own_anchor if a.get("href","").startswith(("tel:","mailto:","https://wa.me","https://api.whatsapp","https://max.ru","https://t.me"))]
    own_report={
        "live_index_bytes":len(current),"live_index_sha256":current_sha,
        "title_match":re.findall(r"<title[^>]*>(.*?)</title>",current_html,re.I|re.S)[:1],
        "nav_links":[{"text":a["text"],"href":a["href"]} for a in navs[:50]],
        "existing_contact_links":[{"text":a["text"],"href":a["href"],"class":a["class"]} for a in contacts],
        "footer_present":bool(re.search(r"<footer\b",current_html,re.I)),
        "footer_excerpt":(current_html[current_html.lower().rfind("<footer"):current_html.lower().rfind("</footer>")+9] if "<footer" in current_html.lower() and "</footer>" in current_html.lower() else ""),
        "phone_numbers":sorted(set(re.findall(r"(?:\+7|8)[\s\-\(\)]*\d(?:[\s\-\(\)]*\d){9,}",current_html))),
        "mail_addresses":sorted(set(re.findall(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}",current_html,re.I)))
    }
    (out/"prom-skupka-current-audit.json").write_text(json.dumps(own_report,ensure_ascii=False,indent=2),encoding="utf-8")

    old_data,old_status,old_url,old_type=get_url("https://servis-remstroi.ru/")
    old_html=old_data.decode("utf-8",errors="replace")
    (out/"servis-remstroi-source.html").write_text(old_html,encoding="utf-8")
    old=AnchorParser(); old.feed(old_html)
    old_anchors=[a for a in old.anchors if a.get("href")]
    messenger=[a for a in old_anchors if re.search(r"wa\.me|whatsapp|api\.whatsapp|chat\.whatsapp|^https?://max\.ru|^https?://.*max\.ru",a["href"],re.I)]
    tel=[a for a in old_anchors if a["href"].lower().startswith("tel:")]
    keyword=re.compile(r"max|whatsapp|wa\.me|телефон|контакт|позвон|phone|contact|float|fixed|popup|slide|side|right|messenger",re.I)
    relevant_elements=[e for e in old.elements if keyword.search(" ".join(str(e.get(k,"")) for k in ("id","class","href","title","aria-label","data-target","data-bs-target")))]
    source_context=[]
    for pattern in [r"max\.ru",r"wa\.me",r"whatsapp",r"tel:",r"phone",r"contact",r"fixed",r"popup",r"slide"]:
        m=re.search(pattern,old_html,re.I)
        if m:
            source_context.append({"pattern":pattern,"excerpt":re.sub(r"\s+"," ",old_html[max(0,m.start()-350):min(len(old_html),m.end()+700)])[:1100]})
    old_report={
      "source_url":old_url,"http_status":old_status,"content_type":old_type,"html_bytes":len(old_data),
      "title":re.findall(r"<title[^>]*>(.*?)</title>",old_html,re.I|re.S)[:1],
      "meta_description":re.findall(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)',old_html,re.I)[:1],
      "messenger_links":[{"text":a["text"],"href":a["href"],"class":a["class"],"title":a["title"],"aria":a["aria"]} for a in messenger],
      "telephone_links":[{"text":a["text"],"href":a["href"],"class":a["class"],"title":a["title"],"aria":a["aria"]} for a in tel],
      "relevant_elements":relevant_elements[:220],
      "source_context":source_context,
      "footer_present":bool(re.search(r"<footer\b",old_html,re.I))
    }
    (out/"servis-remstroi-source-audit.json").write_text(json.dumps(old_report,ensure_ascii=False,indent=2),encoding="utf-8")

    from playwright.sync_api import sync_playwright
    browser_report={"status":"success","sites":{}}
    with sync_playwright() as p:
      chrome=os.path.join(os.environ.get("ProgramFiles",r"C:\Program Files"),"Google","Chrome","Application","chrome.exe")
      browser=p.chromium.launch(executable_path=chrome,headless=True)
      for site_name,url in [("servis-remstroi","https://servis-remstroi.ru/"),("prom-skupka","https://prom-skupka.ru/")]:
        site_item={"viewports":{}}
        for label,vp in [("desktop",{"width":1440,"height":1050}),("mobile",{"width":390,"height":844})]:
          page=browser.new_page(viewport=vp)
          errors=[]
          page.on("pageerror",lambda e:errors.append(str(e)))
          response=page.goto(url+"?sandbox-ui-audit=20261206",wait_until="domcontentloaded",timeout=60000)
          page.wait_for_timeout(900)
          dom=page.evaluate("""() => {
            const vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden';};
            const norm=e=>(e.innerText||e.getAttribute('aria-label')||e.getAttribute('title')||'').trim().replace(/\\s+/g,' ').slice(0,180);
            const all=[...document.querySelectorAll('body *')];
            const fixed=all.filter(e=>getComputedStyle(e).position==='fixed'&&vis(e)).map(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {tag:e.tagName,id:e.id,cls:String(e.className||'').slice(0,220),text:norm(e),aria:e.getAttribute('aria-label'),title:e.getAttribute('title'),href:e.getAttribute('href'),top:Math.round(r.top),left:Math.round(r.left),width:Math.round(r.width),height:Math.round(r.height),right:Math.round(innerWidth-r.right),bottom:Math.round(innerHeight-r.bottom),zIndex:s.zIndex,background:s.backgroundColor,children:[...e.querySelectorAll('a,button')].slice(0,12).map(x=>({tag:x.tagName,text:norm(x),href:x.getAttribute('href'),cls:String(x.className||'').slice(0,100),title:x.title,aria:x.getAttribute('aria-label')}))};}).sort((a,b)=>(parseInt(b.zIndex)||0)-(parseInt(a.zIndex)||0)).slice(0,80);
            const links=[...document.querySelectorAll('a[href],button,[role=button]')].filter(vis).map(e=>({tag:e.tagName,text:norm(e),href:e.getAttribute('href'),cls:String(e.className||'').slice(0,180),id:e.id,title:e.getAttribute('title'),aria:e.getAttribute('aria-label')})).filter(x=>/tel:|whatsapp|max\\.ru|wa\\.me|телефон|контакт|позвон|menu|меню|мессендж|звон/i.test([x.text,x.href,x.cls,x.id,x.title,x.aria].join(' '))).slice(0,140);
            const headings=[...document.querySelectorAll('h1,h2,h3,footer')].filter(vis).map(e=>({tag:e.tagName,text:norm(e),cls:String(e.className||'').slice(0,120),id:e.id})).slice(-45);
            return {title:document.title,bodyWidth:document.body.scrollWidth,viewportWidth:innerWidth,headings,fixed,links,footerPresent:!!document.querySelector('footer')};
          }""")
          screenshot=Path(out/f"{site_name}-{label}.png")
          page.screenshot(path=str(screenshot),full_page=(label=="desktop"),animations="disabled")
          clicked=[]
          if site_name=="servis-remstroi" and label=="desktop":
            candidates=page.locator("a,button,[role=button]").all()
            # Try visible non-navigation controls explicitly labelled as phone/contact, but never activate tel:/messenger external links.
            for loc in candidates:
              try:
                if not loc.is_visible(): continue
                tag=loc.evaluate("(e)=>e.tagName")
                href=loc.get_attribute("href") or ""
                cls=loc.get_attribute("class") or ""
                attrs=" ".join([loc.inner_text(timeout=500).strip(),loc.get_attribute("aria-label") or "",loc.get_attribute("title") or "",cls])
                if href.lower().startswith(("tel:","mailto:","http://","https://")): continue
                if not re.search(r"телефон|контакт|позвон|phone|contact|call|tel",attrs,re.I): continue
                before=page.evaluate("""()=>[...document.querySelectorAll('body *')].filter(e=>getComputedStyle(e).position==='fixed'&&e.getBoundingClientRect().width>0).map(e=>e.id+' '+String(e.className||'').slice(0,80))""")
                await_click=False
                loc.click(timeout=1500)
                page.wait_for_timeout(350)
                after=page.evaluate("""()=>[...document.querySelectorAll('body *')].filter(e=>getComputedStyle(e).position==='fixed'&&e.getBoundingClientRect().width>0).map(e=>({id:e.id,cls:String(e.className||'').slice(0,100),text:(e.innerText||'').trim().replace(/\\s+/g,' ').slice(0,120),width:Math.round(e.getBoundingClientRect().width),right:Math.round(innerWidth-e.getBoundingClientRect().right)}))""")
                if after!=before:
                  shot2=Path(out/"servis-remstroi-phone-panel-open.png")
                  page.screenshot(path=str(shot2),full_page=False,animations="disabled")
                  clicked.append({"candidate":attrs[:150],"tag":tag,"before":before[:15],"after":after[:30],"screenshot":shot2.name})
                  break
              except Exception:
                continue
          site_item["viewports"][label]={"http_status":response.status if response else None,"dom":dom,"page_errors":errors,"screenshot":screenshot.name,"phone_panel_click_observations":clicked}
          page.close()
        browser_report["sites"][site_name]=site_item
      browser.close()
    (out/"browser-audit.json").write_text(json.dumps(browser_report,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"audit-summary.json").write_text(json.dumps({
      "status":"success","preflight":{"handler_version":own_report and "see handler-preflight.json","site_files_modified":False,"database_modified":False},
      "target_index_sha256":current_sha,"reference_site_http":old_status,
      "reference_messenger_links":len(messenger),"reference_telephone_links":len(tel),
      "target_existing_footer":own_report["footer_present"]
    },ensure_ascii=False,indent=2),encoding="utf-8")
    print("READ_ONLY_UI_AUDIT=SUCCESS")
    print(json.dumps({"preflight":json.loads((out/"handler-preflight.json").read_text(encoding="utf-8")),"target":own_report,"reference":old_report,"browser":browser_report},ensure_ascii=False,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
