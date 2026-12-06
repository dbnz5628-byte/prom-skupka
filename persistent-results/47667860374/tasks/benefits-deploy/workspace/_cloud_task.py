from __future__ import annotations
import hashlib, io, json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_SHA256 = "a9cd18560f309ef14bf010561f82e56c5ed733bef51a7418aee2f6650d865a59"
api = SiteFilesApiClient.from_environment()
before = api.read_bytes("index.html")
before_sha = hashlib.sha256(before).hexdigest()
if before_sha != EXPECTED_SHA256:
    raise RuntimeError("Guarded write aborted: live index.html SHA-256 changed since the audited snapshot.")
if len(before) != 23312:
    raise RuntimeError("Guarded write aborted: live index.html size did not match the audited snapshot.")

html = before.decode("utf-8-sig")
old_css = ".benefits{padding:0 0 52px;background:#edf7fd}.benefit-grid{display:grid;grid-template-columns:repeat(4,1fr);overflow:hidden;border:1px solid var(--line);border-radius:18px;background:#fff;box-shadow:var(--shadow)}.benefit{display:flex;align-items:center;gap:12px;min-height:90px;padding:16px 18px}.benefit+.benefit{border-left:1px solid var(--line)}.bi{width:42px;height:42px;flex:none;display:grid;place-items:center;border-radius:12px;color:var(--blue);background:#e7f5fd;font-size:21px;font-weight:900}.benefit b{display:block;color:var(--navy);font-size:13px}.benefit small{display:block;margin-top:2px;color:#6b8498;font-size:10px}"
new_css = ".benefits{padding:20px 0 52px;background:#f7fbfe}.benefit-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;overflow:visible}.benefit{display:flex;align-items:center;gap:14px;min-height:98px;padding:18px 20px;border:1px solid #d5e8f4;border-radius:17px;background:#fff;box-shadow:0 10px 26px rgba(7,59,112,.07);transition:transform .2s,box-shadow .2s,border-color .2s}.benefit:hover{transform:translateY(-3px);border-color:#b8dcee;box-shadow:0 16px 32px rgba(7,59,112,.11)}.bi{width:48px;height:48px;flex:none;display:grid;place-items:center;border-radius:14px;color:#087fc3;background:linear-gradient(145deg,#eaf7ff,#dff1fc)}.bi svg{display:block;width:24px;height:24px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}.benefit b{display:block;color:var(--navy);font-size:14px;line-height:1.25}.benefit small{display:block;margin-top:5px;color:#6b8498;font-size:11px;line-height:1.35}"
if html.count(old_css) != 1:
    raise RuntimeError("Expected desktop benefits CSS was not found exactly once.")
html = html.replace(old_css, new_css, 1)

old_mobile = ".benefits{padding-bottom:32px}.benefit-grid{grid-template-columns:1fr 1fr}.benefit{min-height:78px;padding:12px}.benefit:nth-child(3){border-left:0;border-top:1px solid var(--line)}.benefit:nth-child(4){border-top:1px solid var(--line)}.section{padding:53px 0}"
new_mobile = ".benefits{padding:16px 0 32px}.benefit-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.benefit{min-height:84px;padding:13px;gap:10px}.bi{width:42px;height:42px}.benefit b{font-size:12px}.benefit small{font-size:10px}.section{padding:53px 0}"
if html.count(old_mobile) != 1:
    raise RuntimeError("Expected mobile benefits CSS was not found exactly once.")
html = html.replace(old_mobile, new_mobile, 1)
if "@media(max-width:380px)" not in html:
    anchor = "@media(prefers-reduced-motion:reduce)"
    if html.count(anchor) != 1:
        raise RuntimeError("Could not locate responsive CSS insertion point.")
    html = html.replace(anchor, "@media(max-width:380px){.benefit-grid{grid-template-columns:1fr}}\n" + anchor, 1)

old_markup = '<section class="benefits"><div class="wrap benefit-grid"><div class="benefit"><span class="bi">₽</span><span><b>Выгодная цена</b><small>Оценка по состоянию</small></span></div><div class="benefit"><span class="bi">⚒</span><span><b>Демонтаж</b><small>Помощь с разборкой</small></span></div><div class="benefit"><span class="bi">▰</span><span><b>Самовывоз</b><small>По всей России</small></span></div><div class="benefit"><span class="bi">✓</span><span><b>Оплата</b><small>После согласования</small></span></div></div></section>'
new_markup = """<section class="benefits" aria-label="Преимущества покупки и вывоза"><div class="wrap benefit-grid">
<div class="benefit"><span class="bi" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><rect x="3.25" y="5.25" width="17.5" height="13.5" rx="2.5"/><path d="M7 9h.01M17 15h.01M12 8.2v7.6m2.1-5.8c0-1.1-.9-1.8-2.1-1.8s-2.1.7-2.1 1.8.9 1.5 2.1 1.5 2.1.4 2.1 1.5-.9 1.8-2.1 1.8-2.1-.7-2.1-1.8"/></svg></span><span><b>Выгодная цена</b><small>Оценка по состоянию</small></span></div>
<div class="benefit"><span class="bi" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><path d="M14.7 6.3a5 5 0 0 0-6.5 6.5L3.5 17.5a2 2 0 1 0 2.8 2.8l4.7-4.7a5 5 0 0 0 6.5-6.5l-3 3-2.5-2.5z"/></svg></span><span><b>Демонтаж</b><small>Помощь с разборкой</small></span></div>
<div class="benefit"><span class="bi" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><path d="M3 7.5h11.5v9H3z"/><path d="M14.5 10h3.2l3.3 3.2v3.3h-6.5z"/><circle cx="7" cy="18" r="1.7"/><circle cx="17.5" cy="18" r="1.7"/></svg></span><span><b>Самовывоз</b><small>По всей России</small></span></div>
<div class="benefit"><span class="bi" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><circle cx="12" cy="12" r="9"/><path d="m8 12.2 2.5 2.5 5.5-5.5"/></svg></span><span><b>Оплата</b><small>После согласования</small></span></div>
</div></section>"""
if html.count(old_markup) != 1:
    raise RuntimeError("The original benefits section was not found exactly once.")
html = html.replace(old_markup, new_markup, 1)

new_bytes = html.encode("utf-8")
if len(new_bytes) <= len(before):
    raise RuntimeError("Unexpected result: the updated homepage did not grow as expected.")
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "index-before.html").write_bytes(before)
(out / "index-after.html").write_bytes(new_bytes)

# The Site Handler creates a private, out-of-web-root backup on overwrite.
write_result = api.upload_file(
    "index.html",
    io.BytesIO(new_bytes),
    overwrite=True,
    expected_target_sha256=before_sha,
    create_parents=False,
)
after_hash = api.hash("index.html")
after_bytes = api.read_bytes("index.html")
after_sha = hashlib.sha256(after_bytes).hexdigest()
if after_sha != hashlib.sha256(new_bytes).hexdigest() or after_bytes != new_bytes:
    raise RuntimeError("Post-write verification failed: live index.html does not match the uploaded bytes.")

report = {
    "status": "published_and_verified",
    "file": "index.html",
    "before_sha256": before_sha,
    "after_sha256": after_sha,
    "before_bytes": len(before),
    "after_bytes": len(after_bytes),
    "write_result": write_result,
    "after_hash_response": after_hash,
    "markup": {
        "benefits_section_count": html.count('<section class="benefits"'),
        "inline_svg_count": html.count("<svg "),
        "old_symbol_icons_removed": all(x not in html[html.find('<section class="benefits"'):html.find("</section>", html.find('<section class="benefits"'))] for x in ("₽</span>", "⚒</span>", "▰</span>"))
    },
    "css": {
        "separate_card_grid": "gap:16px" in html,
        "desktop_top_spacing": "padding:20px 0 52px" in html,
        "mobile_two_columns": "grid-template-columns:repeat(2,minmax(0,1fr))" in html
    },
    "database_modified": False
}
(out / "benefits-deployment-report.json").write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
print("BENEFITS_DEPLOYMENT=SUCCESS")
print(json.dumps(report, ensure_ascii=True, indent=2))

# Public browser QA is best-effort; deployment and API verification above remain authoritative.
qa = {"status": "not_run"}
try:
    from playwright.sync_api import sync_playwright
    chrome = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Google", "Chrome", "Application", "chrome.exe")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page.goto("https://prom-skupka.ru/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector(".benefits .benefit", timeout=20000)
        desktop = page.evaluate("""() => {
          const hero = document.querySelector('.hero').getBoundingClientRect();
          const grid = document.querySelector('.benefit-grid').getBoundingClientRect();
          const styles = getComputedStyle(document.querySelector('.benefit-grid'));
          return {count: document.querySelectorAll('.benefits .benefit').length,
            svgCount: document.querySelectorAll('.benefits .benefit svg').length,
            gapPx: Math.round(grid.top - hero.bottom),
            columns: styles.gridTemplateColumns,
            scrollWidth: document.documentElement.scrollWidth,
            viewportWidth: window.innerWidth};
        }""")
        page.screenshot(path=str(out / "benefits-desktop.png"), full_page=False)
        page.set_viewport_size({"width":390,"height":844})
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector(".benefits .benefit", timeout=20000)
        mobile = page.evaluate("""() => {
          const hero = document.querySelector('.hero').getBoundingClientRect();
          const grid = document.querySelector('.benefit-grid').getBoundingClientRect();
          const styles = getComputedStyle(document.querySelector('.benefit-grid'));
          return {count: document.querySelectorAll('.benefits .benefit').length,
            svgCount: document.querySelectorAll('.benefits .benefit svg').length,
            gapPx: Math.round(grid.top - hero.bottom),
            columns: styles.gridTemplateColumns,
            scrollWidth: document.documentElement.scrollWidth,
            viewportWidth: window.innerWidth};
        }""")
        page.screenshot(path=str(out / "benefits-mobile.png"), full_page=False)
        browser.close()
    qa = {
        "status": "passed" if desktop["count"] == 4 and desktop["svgCount"] == 4 and desktop["gapPx"] >= 16 and desktop["scrollWidth"] <= desktop["viewportWidth"] and mobile["count"] == 4 and mobile["svgCount"] == 4 and mobile["gapPx"] >= 12 and mobile["scrollWidth"] <= mobile["viewportWidth"] else "needs_review",
        "desktop": desktop,
        "mobile": mobile
    }
except Exception as exc:
    qa = {"status":"error","error":type(exc).__name__ + ": " + str(exc)[:500]}
(out / "benefits-browser-qa.json").write_text(json.dumps(qa, ensure_ascii=True, indent=2), encoding="utf-8")
print("BENEFITS_BROWSER_QA=" + qa["status"])
print(json.dumps(qa, ensure_ascii=True, indent=2))
