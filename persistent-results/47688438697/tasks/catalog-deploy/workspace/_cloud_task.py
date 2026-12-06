from __future__ import annotations
import hashlib, io, json, os, sys, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_INDEX_SHA256 = "3c1c210dc52b2580e7123b11c26924815f80823d659a01c168ddab00baa0ccf4"
SOURCE_SHA256 = {
    1: "7c86f6ce11d40591b7c14d2fd3e45e62caadbb63b05717d1ff5014ea927554fb",
    2: "43207c298778ad8ac9fb6c4c0a87ac5f8c8a9f5f570d66b5d78115b18709d471",
    3: "299f1d9d8b91a0b2b33add09c82d7fac24c4b945ac0780212df89ad6825e07b9",
    4: "17d913a14c23acad25290abecc5360b8d7f6041ba94ca10d0fae8df17951a2b1",
    5: "55169b9fcd395d74cf366362e9c2377edece5d66a78f5d6cb51a08c7afd386f5",
    6: "980ae64dc428b10859dc6c7a7e38432fe6c6b080609a9963c65cdc2ce949aead",
}
CATEGORIES = [
    {
        "title": "Холодильная машина",
        "alt": "Промышленная холодильная машина — фотография со старого сайта",
        "description": "Промышленные холодильные машины в рабочем и неисправном состоянии."
    },
    {
        "title": "Холодильные установки",
        "alt": "Промышленная холодильная установка — фотография со старого сайта",
        "description": "Комплектные холодильные установки и системы промышленного охлаждения."
    },
    {
        "title": "Компрессорные установки",
        "alt": "Компрессорная холодильная установка — фотография со старого сайта",
        "description": "Компрессорные станции, блоки и оборудование холодильных контуров."
    },
    {
        "title": "Холодильные агрегаты",
        "alt": "Холодильный агрегат — фотография со старого сайта",
        "description": "Холодильные агрегаты различной мощности и комплектации."
    },
    {
        "title": "Холодильные испарители",
        "alt": "Промышленный холодильный испаритель — фотография со старого сайта",
        "description": "Промышленные испарители и теплообменное оборудование."
    },
    {
        "title": "Промышленные компрессоры",
        "alt": "Промышленный компрессор — фотография со старого сайта",
        "description": "Промышленные компрессоры для холодильных систем и установок."
    }
]

api = SiteFilesApiClient.from_environment()
current_hash = api.hash("index.html")
if current_hash.get("sha256") != EXPECTED_INDEX_SHA256:
    raise RuntimeError("Guarded deployment stopped: index.html changed after the reviewed snapshot.")
before = api.read_bytes("index.html")
if hashlib.sha256(before).hexdigest() != EXPECTED_INDEX_SHA256:
    raise RuntimeError("Guarded deployment stopped: index.html SHA-256 does not match the reviewed snapshot.")
html = before.decode("utf-8-sig")

# Download and verify the exact six JPEGs linked by the previous website's equipment cards.
images = []
local_images = []
for number in range(1, 7):
    source_url = f"https://promskupka.ru/images/event_{number}.jpg"
    request = urllib.request.Request(
        source_url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; CloudSandbox/1.0)"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read()
        status = response.status
        content_type = response.headers.get("Content-Type", "")
    digest = hashlib.sha256(data).hexdigest()
    if status != 200 or not content_type.lower().startswith("image/jpeg"):
        raise RuntimeError(f"Legacy photo {number} did not return a valid JPEG response.")
    if not data.startswith(b"\xff\xd8") or digest != SOURCE_SHA256[number]:
        raise RuntimeError(f"Legacy photo {number} failed its source integrity check.")
    destination = f"assets/equipment-{number:02d}.jpg"
    if api.exists(destination):
        existing_hash = api.hash(destination).get("sha256")
        if existing_hash != digest:
            raise RuntimeError(f"Target asset already exists with different content: {destination}")
        local_images.append({"path": destination, "sha256": digest, "bytes": len(data), "existing": True})
    else:
        committed = api.upload_file(
            destination, io.BytesIO(data),
            overwrite=False, create_parents=False
        )
        verified = api.hash(destination)
        if verified.get("sha256") != digest:
            raise RuntimeError(f"Uploaded image failed SHA-256 verification: {destination}")
        local_images.append({
            "path": destination, "sha256": digest,
            "bytes": len(data), "existing": False,
            "upload": committed
        })
    images.append({
        "number": number,
        "source_url": source_url,
        "target_path": destination,
        "http_status": status,
        "content_type": content_type,
        "bytes": len(data),
        "sha256": digest
    })

# Update the benefits section so the vertical padding is exactly equal.
old_benefits = ".benefits{padding:20px 0 52px;background:#f7fbfe}"
new_benefits = ".benefits{padding:32px 0;background:#f7fbfe}"
if html.count(old_benefits) != 1:
    raise RuntimeError("Could not locate the reviewed desktop benefits padding rule exactly once.")
html = html.replace(old_benefits, new_benefits, 1)
old_mobile_benefits = ".benefits{padding:16px 0 32px}"
new_mobile_benefits = ".benefits{padding:22px 0}"
if html.count(old_mobile_benefits) != 1:
    raise RuntimeError("Could not locate the reviewed mobile benefits padding rule exactly once.")
html = html.replace(old_mobile_benefits, new_mobile_benefits, 1)

# Replace the old four-card catalog CSS with a six-card responsive grid.
old_css = ".equipment{display:grid;grid-template-columns:repeat(4,1fr);gap:17px}.card{overflow:hidden;border:1px solid #d5e8f4;border-radius:17px;background:#fff;box-shadow:0 7px 23px #0e56840c;transition:.2s}.card:hover{transform:translateY(-4px);box-shadow:var(--shadow)}.card img{width:100%;aspect-ratio:1.42;object-fit:cover;background:#e8f3fa}.card-body{padding:17px}.card h3{margin:0;color:var(--navy);font-size:16px;line-height:1.25}.card p{margin:8px 0 0;color:#627c91;font-size:12px;line-height:1.5}"
new_css = """.equipment-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px;align-items:stretch}.equipment-card{display:flex;flex-direction:column;min-width:0;overflow:hidden;border:1px solid #d5e8f4;border-radius:20px;background:#fff;box-shadow:0 10px 28px rgba(7,59,112,.07);transition:transform .22s ease,box-shadow .22s ease,border-color .22s ease}.equipment-card:hover{transform:translateY(-5px);border-color:#b8dcee;box-shadow:0 20px 42px rgba(7,59,112,.14)}.equipment-photo{position:relative;overflow:hidden;aspect-ratio:1.5;background:#e8f3fa}.equipment-photo:after{content:"";position:absolute;inset:45% 0 0;background:linear-gradient(180deg,transparent,rgba(4,39,70,.34));pointer-events:none}.equipment-photo img{width:100%;height:100%;object-fit:cover;transition:transform .45s ease}.equipment-card:hover .equipment-photo img{transform:scale(1.055)}.equipment-number{position:absolute;top:15px;left:15px;z-index:1;display:grid;place-items:center;min-width:38px;height:30px;padding:0 9px;border:1px solid #ffffff80;border-radius:30px;color:#fff;background:#073b70c9;font-size:11px;font-weight:850;letter-spacing:.7px;backdrop-filter:blur(8px)}.equipment-card-body{display:flex;flex:1;flex-direction:column;padding:20px 20px 18px}.equipment-card h3{margin:0;color:var(--navy);font-size:18px;line-height:1.22;letter-spacing:-.25px}.equipment-card p{min-height:42px;margin:9px 0 0;color:#627c91;font-size:12px;line-height:1.55}.equipment-points{display:grid;gap:8px;margin:15px 0 17px;padding:0;list-style:none}.equipment-points li{display:flex;align-items:flex-start;gap:8px;color:#315773;font-size:11px;font-weight:700;line-height:1.35}.equipment-points svg{width:15px;height:15px;flex:none;margin-top:0;color:#087fc3;stroke:currentColor;fill:none;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}.equipment-actions{display:flex;align-items:center;justify-content:space-between;gap:9px;margin-top:auto;padding-top:15px;border-top:1px solid #e3eff7}.equipment-more,.equipment-offer{position:relative;isolation:isolate;display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:41px;padding:10px 11px;overflow:hidden;border-radius:30px;text-decoration:none;white-space:nowrap;font-size:11px;font-weight:850;line-height:1;transition:transform .18s ease,background .18s ease,border-color .18s ease,box-shadow .18s ease}.equipment-more{border:1px solid #cfe5f3;color:#075b91;background:#f2f9fd}.equipment-offer{border:1px solid #ec8b12;color:#fff;background:linear-gradient(135deg,#ffad27,#ec7900);box-shadow:0 6px 15px rgba(242,138,10,.23)}.equipment-more svg,.equipment-offer svg{position:relative;z-index:2;width:14px;height:14px;flex:none;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}.equipment-more span,.equipment-offer span{position:relative;z-index:2}.equipment-more:after,.equipment-offer:after{content:"";position:absolute;z-index:1;top:-45%;left:-85%;width:43%;height:190%;transform:skewX(-23deg);background:linear-gradient(90deg,transparent,rgba(255,255,255,.8),transparent);transition:left .62s cubic-bezier(.2,.7,.25,1);pointer-events:none}.equipment-more:hover,.equipment-offer:hover{transform:translateY(-2px)}.equipment-more:hover{border-color:#8fc9e7;background:#e5f4fc;box-shadow:0 6px 14px rgba(7,59,112,.08)}.equipment-offer:hover{background:linear-gradient(135deg,#ffbb45,#f08308);box-shadow:0 9px 19px rgba(242,138,10,.34)}.equipment-more:hover:after,.equipment-offer:hover:after{left:145%}.equipment-more:focus-visible,.equipment-offer:focus-visible{outline:3px solid #5ec0ee;outline-offset:3px}"""
if html.count(old_css) != 1:
    raise RuntimeError("Could not locate the original four-card catalog CSS exactly once.")
html = html.replace(old_css, new_css, 1)

old_tablet = ".nav{gap:13px}.nav a{font-size:11px}.phone{font-size:15px}.equipment{grid-template-columns:repeat(2,1fr)}"
new_tablet = ".nav{gap:13px}.nav a{font-size:11px}.phone{font-size:15px}.equipment-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:17px}"
if html.count(old_tablet) != 1:
    raise RuntimeError("Could not locate the original tablet breakpoint catalog rule.")
html = html.replace(old_tablet, new_tablet, 1)

# On narrow mobile screens switch to one full-width card per row.
old_small = ".equipment{grid-template-columns:1fr;gap:12px}.card{display:grid;grid-template-columns:40% 1fr;align-items:stretch}.card img{height:100%;min-height:135px;aspect-ratio:auto}.card-body{display:flex;flex-direction:column;justify-content:center;padding:13px}.card h3{font-size:14px}.card p{font-size:11px}"
new_small = ".equipment-grid{grid-template-columns:1fr;gap:16px}.equipment-photo{aspect-ratio:1.58}.equipment-card-body{padding:18px}.equipment-card h3{font-size:17px}.equipment-card p{min-height:0}.equipment-actions{gap:12px}.equipment-more,.equipment-offer{min-height:43px;padding:11px 14px;font-size:12px}"
if html.count(old_small) != 1:
    raise RuntimeError("Could not locate the original narrow-screen catalog rules.")
html = html.replace(old_small, new_small, 1)

# Build the six catalog cards using the verified legacy pictures.
def svg(markup: str) -> str:
    return '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + markup + '</svg>'

eye = svg('<path d="M2.5 12s3.4-6 9.5-6 9.5 6 9.5 6-3.4 6-9.5 6-9.5-6-9.5-6z"/><circle cx="12" cy="12" r="2.6"/>')
truck = svg('<path d="M3 7h11v10H3z"/><path d="M14 10h3.2l3.3 3.2V17H14z"/><circle cx="7" cy="18" r="1.6"/><circle cx="17.5" cy="18" r="1.6"/>')
arrow = svg('<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>')
details = svg('<path d="M4 5h16M4 12h10M4 19h7"/>')

cards = []
for index, item in enumerate(CATEGORIES, start=1):
    image_path = f"/assets/equipment-{index:02d}.jpg"
    title = item["title"]
    desc = item["description"]
    cards.append(
        '<article class="equipment-card">'
        '<div class="equipment-photo">'
        f'<img src="{image_path}" alt="{item["alt"]}" width="500" height="400" loading="lazy" decoding="async">'
        f'<span class="equipment-number">{index:02d}</span>'
        '</div>'
        '<div class="equipment-card-body">'
        f'<h3>{title}</h3>'
        f'<p>{desc}</p>'
        '<ul class="equipment-points">'
        f'<li>{eye}Осмотр в день обращения</li>'
        f'<li>{truck}Демонтаж и самовывоз за наш счёт</li>'
        '</ul>'
        '<div class="equipment-actions">'
        f'<a class="equipment-more" href="#contacts"><span>Подробнее</span>{details}</a>'
        '<a class="equipment-offer" href="mailto:zakaz@promskupka.ru?subject=Предложение%20по%20выкупу%20оборудования"><span>Получить предложение</span>'
        f'{arrow}</a>'
        '</div></div></article>'
    )

new_section = (
    '<section class="section white" id="equipment"><div class="wrap">'
    '<div class="heading">'
    '<p class="kicker">Выкуп промышленного оборудования по России</p>'
    '<h2>Готовы дорого купить промышленное холодильное оборудование</h2>'
    '<p>Выкупаем холодильные машины, установки и агрегаты в рабочем и неисправном состоянии. Осмотр в день обращения, демонтаж и самовывоз за наш счёт — работаем в любом городе России.</p>'
    '</div>'
    '<div class="equipment-grid">'
    + ''.join(cards)
    + '</div></div></section>'
)
start = html.find('<section class="section white" id="equipment">')
if start < 0:
    raise RuntimeError("The original equipment section was not found.")
end = html.find('</section>', start)
if end < 0:
    raise RuntimeError("The original equipment section closing tag was not found.")
end += len('</section>')
old_section = html[start:end]
if old_section.count('<article class="card">') != 4:
    raise RuntimeError("The original equipment section no longer contains the expected four cards.")
html = html[:start] + new_section + html[end:]

# Structural invariants before any page write.
if html.count('<section class="benefits"') != 1:
    raise RuntimeError("Benefits section count changed unexpectedly.")
if html.count('<article class="equipment-card">') != 6:
    raise RuntimeError("The updated catalog does not contain exactly six cards.")
if html.count('class="equipment-offer"') != 6 or html.count('class="equipment-more"') != 6:
    raise RuntimeError("One or more catalog action buttons are missing.")
for i in range(1,7):
    if f'src="/assets/equipment-{i:02d}.jpg"' not in html:
        raise RuntimeError(f"Catalog HTML does not reference equipment photo {i}.")

# Persist exact source and updated page artifacts for audit/rollback.
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "index-before.html").write_bytes(before)
new_bytes = html.encode("utf-8")
(out / "index-after.html").write_bytes(new_bytes)

# Atomically guarded overwrite of the only page being changed; Site Handler stores a private backup.
write_result = api.upload_file(
    "index.html",
    io.BytesIO(new_bytes),
    overwrite=True,
    expected_target_sha256=EXPECTED_INDEX_SHA256,
    create_parents=False
)
verified_page = api.read_bytes("index.html")
after_hash = hashlib.sha256(verified_page).hexdigest()
if verified_page != new_bytes:
    raise RuntimeError("Post-write verification failed: live index.html differs from the intended HTML.")
page_hash_response = api.hash("index.html")
if page_hash_response.get("sha256") != after_hash:
    raise RuntimeError("Post-write hash response differs from the locally calculated SHA-256.")

report = {
    "status": "published_and_verified",
    "file": "index.html",
    "before_sha256": EXPECTED_INDEX_SHA256,
    "after_sha256": after_hash,
    "before_bytes": len(before),
    "after_bytes": len(verified_page),
    "backup": write_result.get("backup"),
    "page_upload": write_result,
    "images": images,
    "uploaded_or_reused_images": local_images,
    "catalog": {
        "cards": len(CATEGORIES),
        "titles": [x["title"] for x in CATEGORIES],
        "desktop_columns": 3,
        "tablet_columns": 2,
        "mobile_columns": 1,
        "details_links_to_contacts": True,
        "offer_buttons_are_mailto": True
    },
    "benefits_padding": {
        "desktop": "32px top and bottom",
        "mobile": "22px top and bottom"
    },
    "database_modified": False
}
(out / "catalog-deployment-report.json").write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
print("CATALOG_DEPLOYMENT=SUCCESS")
print(json.dumps(report,ensure_ascii=True,indent=2))

# Public browser QA: all card images, breakpoints, equal benefits padding, links and overflow.
qa = {"status":"not_run"}
with sync_playwright() as p:
    chrome_path = os.path.join(
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        "Google", "Chrome", "Application", "chrome.exe"
    )
    browser = p.chromium.launch(executable_path=chrome_path, headless=True)
    results = {}
    for label, width, height in [("desktop",1440,1000),("tablet",820,1000),("mobile",390,844)]:
        page = browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
        response = page.goto("https://prom-skupka.ru/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_selector(".equipment-card",timeout=20000)
        page.locator(".equipment-card").last.scroll_into_view_if_needed()
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(350)
        details = page.evaluate("""() => {
          const cards = [...document.querySelectorAll('.equipment-card')];
          const grid = document.querySelector('.equipment-grid');
          const gridStyle = getComputedStyle(grid);
          const benefits = document.querySelector('.benefits');
          const benefitsStyle = getComputedStyle(benefits);
          const images = cards.map(card => {
            const img = card.querySelector('img');
            return {src:img.getAttribute('src'),complete:img.complete,naturalWidth:img.naturalWidth,naturalHeight:img.naturalHeight};
          });
          const more = document.querySelectorAll('.equipment-more').length;
          const offer = document.querySelectorAll('.equipment-offer').length;
          const shine = getComputedStyle(document.querySelector('.equipment-offer'),'::after');
          return {
            cardCount:cards.length,
            svgIconCount:document.querySelectorAll('.equipment-points svg').length,
            moreCount:more,
            offerCount:offer,
            columns:gridStyle.gridTemplateColumns.split(' ').length,
            benefitsPaddingTop:parseFloat(benefitsStyle.paddingTop),
            benefitsPaddingBottom:parseFloat(benefitsStyle.paddingBottom),
            imageResults:images,
            shinePseudo:shine.content,
            scrollWidth:document.documentElement.scrollWidth,
            viewportWidth:window.innerWidth
          };
        }""")
        results[label] = {"httpStatus":response.status if response else None,**details}
        if label == "desktop":
            page.screenshot(path=str(out / "catalog-desktop.png"),full_page=True)
        if label == "mobile":
            page.screenshot(path=str(out / "catalog-mobile.png"),full_page=True)
        page.close()
    browser.close()

all_images_ok = all(
    x["complete"] and x["naturalWidth"] >= 400 and x["naturalHeight"] >= 300
    for v in results.values() for x in v["imageResults"]
)
all_layout_ok = (
    results["desktop"]["httpStatus"] == 200 and results["desktop"]["cardCount"] == 6 and
    results["desktop"]["columns"] == 3 and
    results["tablet"]["cardCount"] == 6 and results["tablet"]["columns"] == 2 and
    results["mobile"]["cardCount"] == 6 and results["mobile"]["columns"] == 1 and
    all(v["moreCount"] == 6 and v["offerCount"] == 6 for v in results.values()) and
    all(v["scrollWidth"] <= v["viewportWidth"] for v in results.values()) and
    all(v["benefitsPaddingTop"] == v["benefitsPaddingBottom"] for v in results.values()) and
    all(v["shinePseudo"] != "none" for v in results.values()) and all_images_ok
)
qa = {"status":"passed" if all_layout_ok else "needs_review","viewports":results}
(out / "catalog-browser-qa.json").write_text(json.dumps(qa,ensure_ascii=True,indent=2),encoding="utf-8")
print("CATALOG_BROWSER_QA=" + qa["status"])
print(json.dumps(qa,ensure_ascii=True,indent=2))
