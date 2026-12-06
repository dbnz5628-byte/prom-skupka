from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
EXPECTED_PAGE_SHA = "7ddcd4150d3d78b9890a8358eb1b89f7c2a2a540a5c5fbe4484404e3014ddc40"
EXPECTED_IMAGES = {
    "assets/equipment-01.jpg": ("7c86f6ce11d40591b7c14d2fd3e45e62caadbb63b05717d1ff5014ea927554fb", 76744),
    "assets/equipment-02.jpg": ("43207c298778ad8ac9fb6c4c0a87ac5f8c8a9f5f570d66b5d78115b18709d471", 73891),
    "assets/equipment-03.jpg": ("299f1d9d8b91a0b2b33add09c82d7fac24c4b945ac0780212df89ad6825e07b9", 70677),
    "assets/equipment-04.jpg": ("17d913a14c23acad25290abecc5360b8d7f6041ba94ca10d0fae8df17951a2b1", 58435),
    "assets/equipment-05.jpg": ("55169b9fcd395d74cf366362e9c2377edece5d66a78f5d6cb51a08c7afd386f5", 89419),
    "assets/equipment-06.jpg": ("980ae64dc428b10859dc6c7a7e38432fe6c6b080609a9963c65cdc2ce949aead", 54745),
}
page_bytes = api.read_bytes("index.html")
page_sha = hashlib.sha256(page_bytes).hexdigest()
if page_sha != EXPECTED_PAGE_SHA:
    raise RuntimeError("Published homepage SHA-256 differs from the deployment report.")
image_audit = []
for path, (expected_sha, expected_bytes) in EXPECTED_IMAGES.items():
    data = api.read_bytes(path)
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_sha or len(data) != expected_bytes or not data.startswith(b"\xff\xd8"):
        raise RuntimeError(f"Site asset verification failed: {path}")
    image_audit.append({"path":path,"bytes":len(data),"sha256":digest,"jpeg_header_verified":True})

out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
viewport_results = {}
with sync_playwright() as p:
    chrome_path = os.path.join(os.environ.get("ProgramFiles",r"C:\Program Files"),"Google","Chrome","Application","chrome.exe")
    browser = p.chromium.launch(executable_path=chrome_path,headless=True)
    for label,width,height,expected_columns in [
        ("desktop",1440,1000,3),
        ("tablet",820,1000,2),
        ("mobile",390,844,1)
    ]:
        page = browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
        response = page.goto("https://prom-skupka.ru/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_selector(".equipment-card",timeout=20000)
        images = page.evaluate("""async () => {
          const imgs = [...document.querySelectorAll('.equipment-card img')];
          for (const img of imgs) img.loading = 'eager';
          const decoded = await Promise.all(imgs.map(async img => {
            try { await img.decode(); return {src:img.getAttribute('src'),ok:img.naturalWidth >= 400 && img.naturalHeight >= 300,width:img.naturalWidth,height:img.naturalHeight,complete:img.complete}; }
            catch (e) { return {src:img.getAttribute('src'),ok:false,error:String(e)}; }
          }));
          return decoded;
        }""")
        measurements = page.evaluate("""() => {
          const grid = document.querySelector('.equipment-grid');
          const benefit = getComputedStyle(document.querySelector('.benefits'));
          const more = [...document.querySelectorAll('.equipment-more')];
          const offer = [...document.querySelectorAll('.equipment-offer')];
          return {
            cards:document.querySelectorAll('.equipment-card').length,
            columns:getComputedStyle(grid).gridTemplateColumns.split(' ').length,
            benefitsTop:parseFloat(benefit.paddingTop),
            benefitsBottom:parseFloat(benefit.paddingBottom),
            detailsLinks:more.length,
            offerButtons:offer.length,
            detailsHrefOk:more.every(x=>x.getAttribute('href') === '#contacts'),
            offerMailtoOk:offer.every(x=>x.getAttribute('href').startsWith('mailto:zakaz@promskupka.ru')),
            iconCount:document.querySelectorAll('.equipment-points svg').length,
            scrollWidth:document.documentElement.scrollWidth,
            viewportWidth:innerWidth
          };
        }""")
        page.hover(".equipment-offer")
        page.wait_for_timeout(700)
        shine = page.evaluate("""() => {
          const pseudo = getComputedStyle(document.querySelector('.equipment-offer'),'::after');
          return {content:pseudo.content,left:pseudo.left,backgroundImage:pseudo.backgroundImage};
        }""")
        if label == "desktop":
            page.screenshot(path=str(out / "catalog-desktop-verified.png"),full_page=True)
        if label == "mobile":
            page.screenshot(path=str(out / "catalog-mobile-verified.png"),full_page=True)
        viewport_results[label] = {
            "httpStatus":response.status if response else None,
            **measurements,
            "images":images,
            "hoverShine":shine
        }
        page.close()
    browser.close()

passed = True
for label, result in viewport_results.items():
    expected = {"desktop":3,"tablet":2,"mobile":1}[label]
    passed = passed and (
        result["httpStatus"] == 200 and result["cards"] == 6 and
        result["columns"] == expected and
        result["benefitsTop"] == result["benefitsBottom"] and
        result["detailsLinks"] == 6 and result["offerButtons"] == 6 and
        result["detailsHrefOk"] and result["offerMailtoOk"] and
        result["iconCount"] == 12 and result["scrollWidth"] <= result["viewportWidth"] and
        all(img["ok"] for img in result["images"]) and
        "linear-gradient" in result["hoverShine"]["backgroundImage"] and
        result["hoverShine"]["left"] not in ("-85%","-0px","0px")
    )

report = {
    "status":"passed" if passed else "needs_review",
    "page_sha256":page_sha,
    "database_modified":False,
    "site_files_modified":False,
    "verified_assets":image_audit,
    "viewports":viewport_results
}
(out / "catalog-final-qa.json").write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
print("CATALOG_FINAL_QA=" + report["status"])
print(json.dumps(report,ensure_ascii=True,indent=2))
if not passed:
    raise RuntimeError("One or more catalog browser verification checks did not pass.")
