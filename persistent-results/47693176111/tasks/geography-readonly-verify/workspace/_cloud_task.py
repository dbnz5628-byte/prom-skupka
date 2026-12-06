from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_NEW_SHA = "a13929af7001ee1458c643e21a89d95758179ca139175806351c7571729eb2d6"
EXPECTED_OLD_SHA = "384ed5f90ac35bff4caa136f599ef06850e1606524c557f2a44961ce556a2bf4"

def main():
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    api = SiteFilesApiClient.from_environment()
    handler = api.handler_capabilities()
    ping = api.ping()
    caps = api.capabilities(refresh=True)
    api_hash = api.hash("index.html")
    stat = api.stat("index.html")
    raw = api.read_bytes("index.html")
    raw_sha = hashlib.sha256(raw).hexdigest()
    text = raw.decode("utf-8-sig")
    (out / "index-current.html").write_bytes(raw)
    geography_start = text.find('<section class="service-area" id="geography"')
    geography_end = text.find("</section>", geography_start) if geography_start >= 0 else -1
    geography_html = text[geography_start:geography_end + 10] if geography_start >= 0 and geography_end >= 0 else ""
    city_count = geography_html.count('<li><span class="area-city-dot"')
    report = {
        "status": "read_only_diagnostic",
        "handler_version": handler.get("capabilities", {}).get("handler", {}).get("version") if isinstance(handler,dict) else None,
        "site_files_api_reachable": isinstance(ping,dict),
        "index_bytes": len(raw),
        "index_raw_sha256": raw_sha,
        "index_api_hash_response": api_hash,
        "index_stat_response": {k:v for k,v in stat.items() if k not in {"content","content_base64"}},
        "matches_expected_new_sha": raw_sha == EXPECTED_NEW_SHA,
        "matches_expected_old_sha": raw_sha == EXPECTED_OLD_SHA,
        "geography_section_present": geography_start >= 0,
        "geography_city_item_count": city_count,
        "database_configured": caps.get("features",{}).get("database") is True,
        "database_modified": False,
        "site_files_modified": False,
    }
    (out / "geography-readonly-diagnostic.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("READONLY_SITE_HASH_DIAGNOSTIC")
    print(json.dumps(report, ensure_ascii=False, indent=2))

    # Browser QA is read-only and runs only if the new section exists in the live file.
    if geography_start >= 0:
        from playwright.sync_api import sync_playwright
        qa = {"status":"passed","viewports":{}}
        viewports = {"desktop":{"width":1440,"height":1100},"tablet":{"width":820,"height":1180},"mobile":{"width":390,"height":844}}
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for name, vp in viewports.items():
                page = browser.new_page(viewport=vp)
                response = page.goto("https://prom-skupka.ru/?geo-readonly-qa=20261206", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#geography .area-city-list li", timeout=30000)
                page.wait_for_timeout(300)
                data = page.evaluate("""() => {
                  const s=document.querySelector('#geography');
                  const cities=[...s.querySelectorAll('.area-city-list li')].map(x=>x.textContent.trim());
                  const groups=[...s.querySelectorAll('.area-city-group')].map(x=>x.querySelectorAll('li').length);
                  return {title:s.querySelector('h2')?.textContent.trim(),cityCount:cities.length,uniqueCityCount:new Set(cities).size,groups,serviceCards:s.querySelectorAll('.area-service-card').length,mapVisible:s.querySelector('.area-map-visual').getBoundingClientRect().width>0,cta:s.querySelector('.area-bottom-button')?.getAttribute('href'),scrollWidth:document.documentElement.scrollWidth,viewportWidth:innerWidth,sectionBeforeProcess:s.compareDocumentPosition(document.querySelector('#process')) & Node.DOCUMENT_POSITION_FOLLOWING};
                }""")
                issues=[]
                if response is None or response.status!=200: issues.append("HTTP not 200")
                if data["cityCount"]!=76 or data["uniqueCityCount"]!=76: issues.append("city count")
                if data["groups"]!=[19,19,38]: issues.append("group sizes")
                if data["serviceCards"]!=3 or not data["mapVisible"]: issues.append("map/service cards")
                if not data["cta"].startswith("mailto:zakaz@promskupka.ru"): issues.append("CTA")
                if data["scrollWidth"]>data["viewportWidth"]: issues.append("horizontal overflow")
                if not data["sectionBeforeProcess"]: issues.append("position")
                page.screenshot(path=str(out/f"geography-check-{name}.png"),full_page=True,animations="disabled")
                qa["viewports"][name]={"httpStatus":response.status if response else None,"result":data,"issues":issues}
                page.close()
            browser.close()
        if any(v["issues"] for v in qa["viewports"].values()): qa["status"]="needs_review"
        report["browser_qa"]=qa
        (out/"geography-browser-readonly-qa.json").write_text(json.dumps(qa,ensure_ascii=False,indent=2),encoding="utf-8")
        print("READONLY_BROWSER_QA="+qa["status"])
        print(json.dumps(qa,ensure_ascii=False,indent=2))
    else:
        report["browser_qa"]={"status":"not_run","reason":"The geography section is absent from the live index.html."}
        (out/"geography-readonly-diagnostic.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
