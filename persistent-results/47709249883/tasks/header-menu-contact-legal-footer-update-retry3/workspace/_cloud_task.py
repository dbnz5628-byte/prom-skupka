
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_BEFORE_SHA = "30ad938240addbad245aefdc66cda5c72f672b50ad12b602f0b1669f065c939c"
ARTIFACTS = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
ARTIFACTS.mkdir(parents=True, exist_ok=True)

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def one_replace(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label}; found {count}.")
    return source.replace(old, new, 1)

LEGAL_MARKUP = """
    <div class="footer-legal" aria-labelledby="footer-legal-title">
      <span class="footer-legal-heading" id="footer-legal-title">ДОКУМЕНТЫ И СВЕДЕНИЯ</span>
      <nav class="footer-legal-links" aria-label="Юридическая информация">
        <a class="footer-legal-link" href="/privacy-policy/" title="Страница документа будет добавлена позже">Политика обработки персональных данных</a>
        <a class="footer-legal-link" href="/personal-data-consent/" title="Страница документа будет добавлена позже">Согласие на обработку персональных данных</a>
        <a class="footer-legal-link" href="/site-owner-info/" title="Страница документа будет добавлена позже">Сведения о владельце сайта</a>
      </nav>
    </div>

"""

CUSTOM_CSS = r"""
/* Desktop header: show the phone number only, with no standalone social icons */
.header-actions{display:flex;align-items:center;justify-content:flex-end;gap:0;flex:none}
.header-contact-trigger{
  display:inline-flex;align-items:center;justify-content:center;min-height:44px;
  padding:7px 3px;border:0;border-radius:0;color:#073b70;
  background:transparent;box-shadow:none;font:inherit;cursor:pointer;
  transition:color .18s ease,transform .18s ease;
}
.header-contact-trigger:hover{
  transform:translateY(-1px);border:0;color:#e78308;background:transparent;
}
.header-phone-symbol{display:none!important}
.header-contact-copy{display:flex;align-items:center;white-space:nowrap}
.header-contact-copy strong{
  color:inherit;font-size:15px;font-weight:950;line-height:1.2;
  letter-spacing:.05px;transition:color .18s ease;
}
.header-contact-copy small{display:none!important}
.header-contact-trigger:focus-visible{
  outline:2px solid #087fc3;outline-offset:5px;border-radius:5px;
}

/* Real three-line SVG mobile menu button */
.header .mobile summary{
  position:relative;appearance:none;-webkit-appearance:none;
  display:grid;place-items:center;width:46px;height:46px;padding:0;
  border:1px solid #cfe5f3;border-radius:14px;color:#073b70;
  background:linear-gradient(145deg,#fff,#edf8fe);
  box-shadow:0 5px 16px rgba(7,59,112,.09);
  cursor:pointer;list-style:none;transition:transform .18s ease,border-color .18s ease,
  color .18s ease,background .18s ease,box-shadow .18s ease;
}
.header .mobile summary:before,.header .mobile summary:after{
  content:none!important;display:none!important;
}
.header .mobile summary::-webkit-details-marker{display:none}
.header .mobile summary svg{
  display:block;width:23px;height:23px;overflow:visible;
  fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;
  transition:transform .2s ease;
}
.header .mobile summary:hover{
  transform:translateY(-1px);border-color:#8ec9e7;
  box-shadow:0 8px 19px rgba(7,59,112,.13);
}
.header .mobile[open] summary{
  color:#fff;border-color:#087fc3;
  background:linear-gradient(145deg,#0d91ce,#073b70);
}
.header .mobile[open] summary svg{transform:rotate(90deg)}
.mobile-menu-sr{
  position:absolute!important;width:1px;height:1px;padding:0;margin:-1px;
  overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0;
}
.header .mobile[open] .mobile-links{
  position:absolute;top:calc(100% + 12px);right:0;z-index:1250;
  display:grid;gap:4px;width:min(310px,calc(100vw - 28px));padding:12px;
  border:1px solid #d5e8f4;border-radius:18px;background:#fff;
  box-shadow:0 22px 50px rgba(5,45,86,.22);
}
.header .mobile-links a,.header .mobile-links button{
  display:flex;align-items:center;min-height:45px;padding:10px 12px;
  border:0;border-radius:11px;color:#244b6b;background:transparent;
  text-decoration:none;text-align:left;font-family:inherit;font-size:13px;
  font-weight:780;line-height:1.35;cursor:pointer;transition:background .16s ease,color .16s ease;
}
.header .mobile-links a:hover,.header .mobile-links button:hover{
  color:#075b91;background:#eef8fe;
}
.header .mobile-links button{
  margin-top:5px;color:#fff;background:linear-gradient(120deg,#087fc3,#073b70);
}

/* Header phone trigger is icon-only on compact screens; drawer opens on every width */
@media(max-width:760px){
  .header .head{min-height:70px;gap:10px}
  .header-actions{margin-left:auto}
  .header-contact-trigger{
    display:grid;place-items:center;width:44px;min-width:44px;height:44px;
    min-height:44px;padding:0;border:1px solid #cfe5f3;border-radius:14px;
    color:#087fc3;background:linear-gradient(145deg,#fff,#edf8fe);
    box-shadow:0 5px 16px rgba(7,59,112,.08);
  }
  .header-contact-trigger:hover{border-color:#8ec9e7;background:#f4fbff}
  .header-phone-symbol{
    display:grid!important;place-items:center;width:24px;height:24px;
    border-radius:0;color:currentColor;background:transparent;
  }
  .header-phone-symbol svg{
    display:block;width:23px;height:23px;fill:none;stroke:currentColor;
    stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round;
  }
  .header-contact-copy{display:none!important}
  .header .mobile summary{width:44px;height:44px}
}
@media(max-width:380px){
  .header .head{gap:7px}
  .header-contact-trigger,.header .mobile summary{width:41px;min-width:41px;height:41px;min-height:41px}
}

/* Better visual hierarchy for the right-side contact drawer */
.drawer-head{padding:30px 28px 25px}
.drawer-head h2{font-size:30px;letter-spacing:-.7px}
.drawer-close{border-radius:13px;font-size:0}
.drawer-close svg{
  display:block;width:19px;height:19px;fill:none;stroke:currentColor;
  stroke-width:2;stroke-linecap:round;stroke-linejoin:round;
}
.drawer-phone-card{
  display:grid;grid-template-columns:48px minmax(0,1fr);align-items:center;
  gap:4px 13px;padding:18px;border:1px solid #cfe5f3;border-radius:18px;
  background:radial-gradient(circle at 100% 0,rgba(85,196,232,.16),transparent 42%),
  linear-gradient(135deg,#eaf7fe,#fff 78%);
  box-shadow:0 8px 22px rgba(7,59,112,.055);
}
.drawer-phone-icon{
  grid-column:1;grid-row:1/4;display:grid;place-items:center;width:48px;height:48px;
  border:1px solid #d6eaf5;border-radius:15px;color:#087fc3;background:#fff;
  box-shadow:0 5px 14px rgba(7,59,112,.07);
}
.drawer-phone-icon svg{
  display:block;width:23px;height:23px;fill:none;stroke:currentColor;
  stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;
}
.drawer-phone-copy{display:grid;gap:4px;min-width:0}
.drawer-phone{font-size:clamp(21px,2.4vw,27px);letter-spacing:-.8px;white-space:nowrap}
.drawer-contact-row,.drawer-social{box-shadow:0 4px 14px rgba(7,59,112,.035)}
.drawer-contact-row:focus-visible,.drawer-social:focus-visible,.drawer-main-cta:focus-visible,
.drawer-close:focus-visible{
  outline:2px solid #087fc3;outline-offset:3px;
}
.drawer-social img{display:block;width:28px;height:28px;object-fit:contain}
.drawer-social-wa img,.drawer-social-max img{filter:none}
.drawer-service-note{align-items:flex-start}
@media(max-width:760px){
  .contact-drawer{width:min(440px,100vw)}
  .drawer-head{padding:26px 22px 22px}
  .drawer-body{padding:19px 19px 25px}
  .drawer-phone{font-size:23px}
}
@media(prefers-reduced-motion:reduce){
  .header-contact-trigger,.header .mobile summary,.header .mobile summary svg,
  .header .mobile-links a,.header .mobile-links button,.drawer-contact-row,
  .drawer-social,.drawer-close{transition:none!important}
}

/* Legal information links in the footer */
.footer-legal{
  display:flex;flex-direction:column;gap:11px;margin:0 0 19px;
  padding:17px 0 18px;border-top:1px solid rgba(188,222,239,.16);
}
.footer-legal-heading{
  display:block;color:#ffbd5b;font-size:10px;font-weight:900;
  letter-spacing:1.2px;line-height:1.35;
}
.footer-legal-links{display:flex;flex-wrap:wrap;align-items:center;gap:9px}
.footer-legal-link{
  display:inline-flex;align-items:center;justify-content:center;
  min-height:36px;max-width:100%;padding:8px 12px;
  border:1px solid rgba(176,216,235,.24);border-radius:11px;
  color:#c6dfed;background:rgba(255,255,255,.045);
  text-decoration:none;font-size:11px;font-weight:700;line-height:1.4;
  transition:color .18s ease,border-color .18s ease,background .18s ease,transform .18s ease;
}
.footer-legal-link:hover{
  color:#fff;border-color:rgba(255,189,91,.62);
  background:rgba(255,255,255,.10);transform:translateY(-1px);
}
.footer-legal-link:focus-visible{outline:2px solid #ffbd5b;outline-offset:3px;color:#fff}
@media(max-width:560px){
  .footer-legal{margin-bottom:17px;padding:15px 0 16px;gap:10px}
  .footer-legal-links{align-items:stretch;flex-direction:column;gap:8px}
  .footer-legal-link{justify-content:flex-start;width:100%;min-height:42px;padding:9px 12px}
}
@media(prefers-reduced-motion:reduce){.footer-legal-link{transition:none}}
"""

def main() -> int:
    api = SiteFilesApiClient.from_environment()
    original = api.read_bytes("index.html")
    before_sha = sha256(original)
    if before_sha != EXPECTED_BEFORE_SHA:
        raise RuntimeError(
            "The live index.html changed since the previous verified deployment; refusing a stale update. "
            f"Expected {EXPECTED_BEFORE_SHA}, received {before_sha}."
        )
    html = original.decode("utf-8-sig")

    # Header: one telephone trigger, no standalone WhatsApp/MAX icons.
    old_actions = """    <div class="header-actions">
      <button class="header-contact-trigger" type="button" data-open-contacts aria-haspopup="dialog" aria-controls="contact-drawer" aria-expanded="false" aria-label="Открыть контакты и телефон">
        <span class="header-phone-symbol" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5.2 3.8h3.1l1.5 4.1-2 1.8a15 15 0 0 0 6.5 6.5l1.8-2 4.1 1.5v3.1c0 1-.8 1.8-1.8 1.8A15.4 15.4 0 0 1 3.4 5.6c0-1 .8-1.8 1.8-1.8Z"/></svg></span>
        <span class="header-contact-copy"><strong>+7 (915) 292-55-64</strong><small>Связаться с нами</small></span>
      </button>
      <a class="header-social header-social-wa" href="https://wa.me/79152925564" target="_blank" rel="noopener noreferrer" aria-label="Написать в WhatsApp">
        <img src="/assets/contact-ui/whatsapp.svg" alt="" width="26" height="26">
      </a>
      <a class="header-social header-social-max" href="https://max.ru/" target="_blank" rel="noopener noreferrer" aria-label="Открыть MAX">
        <img src="/assets/contact-ui/max.svg" alt="" width="26" height="26">
      </a>
    </div>"""
    new_actions = """    <div class="header-actions">
      <button class="header-contact-trigger" type="button" data-open-contacts aria-haspopup="dialog" aria-controls="contact-drawer" aria-expanded="false" aria-label="Открыть контакты">
        <span class="header-phone-symbol" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5.2 3.8h3.1l1.5 4.1-2 1.8a15 15 0 0 0 6.5 6.5l1.8-2 4.1 1.5v3.1c0 1-.8 1.8-1.8 1.8A15.4 15.4 0 0 1 3.4 5.6c0-1 .8-1.8 1.8-1.8Z"/></svg></span>
        <span class="header-contact-copy"><strong>+7 (915) 292-55-64</strong></span>
      </button>
    </div>"""
    html = one_replace(html, old_actions, new_actions, "desktop header contacts block")

    old_summary = '<summary aria-label="Открыть меню">Меню</summary>'
    new_summary = (
        '<summary aria-label="Открыть меню" aria-controls="mobile-navigation-list" aria-expanded="false">'
        '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
        '<path d="M4 6h16M4 12h16M4 18h16"></path></svg>'
        '<span class="mobile-menu-sr">Открыть меню</span></summary>'
    )
    html = one_replace(html, old_summary, new_summary, "mobile menu summary")
    html = one_replace(
        html,
        '<nav class="mobile-links" aria-label="Мобильная навигация">',
        '<nav class="mobile-links" id="mobile-navigation-list" aria-label="Мобильная навигация">',
        "mobile navigation element",
    )

    # Make the header phone open the side contact drawer, not the lead modal.
    old_capture_selector = "a.btn.primary"
    # Replace only the exact global interception selector used by the lead modal handler.
    selector_old = "a.btn,.equipment-offer,.banner-action,.nom-action,.area-bottom-button,.footer-offer-card > a,.drawer-main-cta,[data-open-contacts]"
    selector_new = "a.btn,.equipment-offer,.banner-action,.nom-action,.area-bottom-button,.footer-offer-card > a,.drawer-main-cta,[data-open-contacts]:not(.header-contact-trigger)"
    html = one_replace(html, selector_old, selector_new, "lead-modal CTA selector")

    # Use an inline SVG close icon, and make the telephone card more polished.
    old_close = '<button class="drawer-close" type="button" data-close-contacts aria-label="Закрыть контакты">×</button>'
    new_close = (
        '<button class="drawer-close" type="button" data-close-contacts aria-label="Закрыть контакты">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"></path></svg>'
        "</button>"
    )
    html = one_replace(html, old_close, new_close, "contact drawer SVG close button")

    old_phone_card = """    <div class="drawer-phone-card">
      <span class="drawer-label">ПОЗВОНИТЕ НАМ</span>
      <a class="drawer-phone" href="tel:+79152925564">+7 (915) 292-55-64</a>
      <span class="drawer-hint">Нажмите на номер, чтобы позвонить</span>
    </div>"""
    new_phone_card = """    <div class="drawer-phone-card">
      <span class="drawer-phone-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5.2 3.8h3.1l1.5 4.1-2 1.8a15 15 0 0 0 6.5 6.5l1.8-2 4.1 1.5v3.1c0 1-.8 1.8-1.8 1.8A15.4 15.4 0 0 1 3.4 5.6c0-1 .8-1.8 1.8-1.8Z"/></svg></span>
      <div class="drawer-phone-copy">
        <span class="drawer-label">ПОЗВОНИТЕ НАМ</span>
        <a class="drawer-phone" href="tel:+79152925564">+7 (915) 292-55-64</a>
        <span class="drawer-hint">Нажмите на номер, чтобы позвонить</span>
      </div>
    </div>"""
    html = one_replace(html, old_phone_card, new_phone_card, "drawer telephone card")

    # Add legal placeholder links without creating document pages yet.
    if 'class="footer-legal-links"' in html:
        raise RuntimeError("The legal footer block already exists; refusing to duplicate it.")
    html = one_replace(
        html,
        '    <div class="footer-bottom-line">',
        LEGAL_MARKUP + '    <div class="footer-bottom-line">',
        "footer legal links insertion point",
    )

    # Append targeted overrides at the end of the current inline style block.
    html = one_replace(html, "</style>", CUSTOM_CSS + "\n</style>", "closing style tag")

    # Keep the existing mobile summary expanded state in sync for accessibility.
    mobile_script = r"""
<script>
(function(){
  'use strict';
  var menu=document.querySelector('.header .mobile');
  if(!menu)return;
  var summary=menu.querySelector('summary');
  if(!summary)return;
  function sync(){
    var open=menu.open;
    summary.setAttribute('aria-expanded',open?'true':'false');
    summary.setAttribute('aria-label',open?'Закрыть меню':'Открыть меню');
    var screenReader=summary.querySelector('.mobile-menu-sr');
    if(screenReader)screenReader.textContent=open?'Закрыть меню':'Открыть меню';
  }
  menu.addEventListener('toggle',sync);
  sync();
})();
</script>
"""
    if "mobile-menu-sr" not in html:
        raise RuntimeError("Mobile menu button markup was not found after replacement.")
    html = one_replace(html, "</body>", mobile_script + "\n</body>", "closing body tag")

    # Static structural checks before upload.
    for expected in (
        'M4 6h16M4 12h16M4 18h16',
        'data-open-contacts',
        'aria-controls="mobile-navigation-list"',
        'class="footer-legal-link"',
        'href="/privacy-policy/"',
        'href="/personal-data-consent/"',
        'href="/site-owner-info/"',
    ):
        if expected not in html:
            raise RuntimeError(f"Updated HTML is missing expected markup: {expected}")
    if html.count('class="footer-legal-link"') != 3:
        raise RuntimeError("Expected exactly three legal placeholder links.")
    header_markup = html.split('<header class="header"', 1)[1].split("</header>", 1)[0]
    if '<a class="header-social' in header_markup:
        raise RuntimeError("Separate WhatsApp/MAX icon anchors remain in the desktop header.")
    if '[data-open-contacts]:not(.header-contact-trigger)' not in html:
        raise RuntimeError("Header contact drawer exclusion is missing from lead-modal capture.")

    updated = html.encode("utf-8")
    backup = ARTIFACTS / "index-before-update.html"
    prepared = ARTIFACTS / "index.html"
    backup.write_bytes(original)
    prepared.write_bytes(updated)
    if backup.read_bytes() != original:
        raise RuntimeError("The pre-update rollback artifact failed byte verification.")
    after_sha = sha256(updated)

    deployed = api.upload_file(
        "index.html",
        prepared,
        overwrite=True,
        expected_target_sha256=before_sha,
        create_parents=False,
    )
    if deployed.get("committed") is not True or deployed.get("sha256") != after_sha:
        raise RuntimeError("Site Handler did not confirm the expected index.html upload.")
    if api.read_bytes("index.html") != updated:
        raise RuntimeError("The live index.html differs from the prepared update.")

    qa = {
        "status": "not_run",
        "desktop": {},
        "mobile": {},
        "javascript_errors": [],
        "console_errors": [],
    }
    try:
        from playwright.sync_api import sync_playwright
        js_errors, console_errors = [], []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            page.on("pageerror", lambda error: js_errors.append(str(error)))
            page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)

            response = page.goto(
                "https://prom-skupka.ru/?header_drawer_check=" + os.environ.get("GITHUB_RUN_ID", "check"),
                wait_until="domcontentloaded",
                timeout=60000,
            )
            if response is None or response.status >= 400:
                raise RuntimeError(f"Desktop public page request failed: {None if response is None else response.status}.")

            header_phone = page.locator(".header-contact-trigger")
            if not header_phone.is_visible():
                raise RuntimeError("Desktop header phone button is not visible.")
            if page.locator(".header-social").count() != 0:
                raise RuntimeError("Separate social icons should not be visible in the desktop header.")
            if page.locator(".header-phone-symbol").is_visible():
                raise RuntimeError("Desktop header should show the phone number only, not a separate phone icon.")
            if not page.locator(".header-contact-copy strong").is_visible():
                raise RuntimeError("Desktop phone number text is hidden.")

            header_phone.click()
            page.locator("#contact-drawer.is-open").wait_for(state="visible", timeout=5000)
            if page.locator("#lead-modal-overlay.is-open").count():
                raise RuntimeError("Desktop header phone incorrectly opened the lead modal instead of the side drawer.")
            if page.locator(".drawer-phone-icon svg").count() != 1:
                raise RuntimeError("The contact drawer phone SVG icon is missing.")
            if page.locator(".drawer-contact-row svg").count() != 1:
                raise RuntimeError("The contact drawer email SVG icon is missing.")
            if page.locator(".drawer-social img").count() != 2:
                raise RuntimeError("The WhatsApp/MAX SVG icons are missing in the contact drawer.")
            if page.locator(".drawer-close svg").count() != 1:
                raise RuntimeError("The contact drawer close SVG is missing.")
            page.screenshot(path=str(ARTIFACTS / "contact-drawer-desktop-qa.png"), full_page=False)
            page.locator(".drawer-close").click()
            page.locator("#contact-drawer").wait_for(state="hidden", timeout=5000)

            # Existing request modal remains available from ordinary CTA buttons.
            page.locator("a.btn.primary").first.scroll_into_view_if_needed()
            page.locator("a.btn.primary").first.click()
            page.locator("#lead-modal-overlay.is-open").wait_for(state="visible", timeout=5000)
            page.locator(".lead-modal-close").click()
            page.locator("#lead-modal-overlay").wait_for(state="hidden", timeout=5000)

            # Legal placeholders are in the footer and match the intended URLs.
            legal = page.locator(".footer-legal-link")
            if legal.count() != 3:
                raise RuntimeError(f"Expected 3 legal footer links; found {legal.count()}.")
            expected_hrefs = ["/privacy-policy/", "/personal-data-consent/", "/site-owner-info/"]
            actual_hrefs = legal.evaluate_all("(nodes) => nodes.map(node => node.getAttribute('href'))")
            if actual_hrefs != expected_hrefs:
                raise RuntimeError(f"Footer placeholder URLs differ: {actual_hrefs!r}.")
            legal.first.scroll_into_view_if_needed()
            if not all(legal.nth(i).is_visible() for i in range(3)):
                raise RuntimeError("One or more legal footer links are not visible.")
            if page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"):
                raise RuntimeError("Desktop horizontal overflow detected.")
            page.screenshot(path=str(ARTIFACTS / "legal-footer-desktop-qa.png"), full_page=False)

            desktop = {
                "viewport": "1440x1000",
                "http_status": response.status,
                "header_phone_number_visible": True,
                "header_phone_icon_hidden": True,
                "header_social_icons_removed": True,
                "header_phone_opens_right_drawer": True,
                "drawer_has_phone_email_whatsapp_max_svg_icons": True,
                "drawer_close_svg_works": True,
                "lead_request_modal_still_works": True,
                "legal_footer_links_visible": 3,
                "horizontal_overflow": False,
            }

            # Tablet/mobile header: three visible horizontal menu strokes and compact phone icon.
            page.set_viewport_size({"width": 390, "height": 844})
            mobile_response = page.goto(
                "https://prom-skupka.ru/?header_drawer_mobile_check=" + os.environ.get("GITHUB_RUN_ID", "check"),
                wait_until="domcontentloaded",
                timeout=60000,
            )
            if mobile_response is None or mobile_response.status >= 400:
                raise RuntimeError("Mobile public page request failed.")
            summary = page.locator(".header .mobile summary")
            if not summary.is_visible():
                raise RuntimeError("Mobile menu button is not visible.")
            path = summary.locator("svg path")
            if path.count() != 1 or path.get_attribute("d") != "M4 6h16M4 12h16M4 18h16":
                raise RuntimeError("Mobile menu does not contain the expected three-line SVG icon.")
            summary.click()
            if not page.locator(".header .mobile").evaluate("(el) => el.open"):
                raise RuntimeError("Mobile dropdown did not open.")
            if summary.get_attribute("aria-expanded") != "true":
                raise RuntimeError("Mobile menu aria-expanded did not update.")
            page.locator("#mobile-navigation-list").wait_for(state="visible", timeout=5000)
            page.screenshot(path=str(ARTIFACTS / "mobile-menu-qa.png"), full_page=False)
            page.locator("#mobile-navigation-list a[href='#equipment']").click()
            if page.locator(".header .mobile").evaluate("(el) => el.open"):
                raise RuntimeError("Mobile menu did not close after selecting a navigation link.")

            if page.locator(".header-contact-copy").is_visible():
                raise RuntimeError("Phone number text should collapse into the phone SVG button on mobile.")
            if not page.locator(".header-phone-symbol").is_visible():
                raise RuntimeError("Mobile header phone SVG icon is not visible.")
            page.locator(".header-contact-trigger").click()
            page.locator("#contact-drawer.is-open").wait_for(state="visible", timeout=5000)
            if page.locator("#lead-modal-overlay.is-open").count():
                raise RuntimeError("Mobile header phone should open the contact drawer.")
            page.screenshot(path=str(ARTIFACTS / "contact-drawer-mobile-qa.png"), full_page=False)
            page.locator(".drawer-close").click()
            page.locator("#contact-drawer").wait_for(state="hidden", timeout=5000)

            # Legal links stack vertically in the footer on narrow screens.
            mobile_legal = page.locator(".footer-legal-link")
            mobile_legal.first.scroll_into_view_if_needed()
            if mobile_legal.count() != 3 or not all(mobile_legal.nth(i).is_visible() for i in range(3)):
                raise RuntimeError("Legal footer links are not visible on mobile.")
            for i in range(3):
                size = mobile_legal.nth(i).evaluate("(el) => ({w:el.getBoundingClientRect().width,p:el.parentElement.getBoundingClientRect().width})")
                if size["w"] > size["p"] + 1:
                    raise RuntimeError("Legal footer link overflows its mobile container.")
            if page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"):
                raise RuntimeError("Mobile horizontal overflow detected.")
            page.screenshot(path=str(ARTIFACTS / "legal-footer-mobile-qa.png"), full_page=False)

            mobile = {
                "viewport": "390x844",
                "three_line_svg_visible": True,
                "mobile_menu_opens_and_closes": True,
                "aria_expanded_updates": True,
                "compact_phone_icon_visible": True,
                "phone_opens_right_drawer": True,
                "legal_footer_links_visible": 3,
                "legal_links_fit_container": True,
                "horizontal_overflow": False,
            }
            if js_errors:
                raise RuntimeError("Browser JavaScript errors: " + " | ".join(js_errors[:3]))
            if console_errors:
                raise RuntimeError("Browser console errors: " + " | ".join(console_errors[:3]))
            qa.update({
                "status": "passed",
                "desktop": desktop,
                "mobile": mobile,
                "javascript_errors": js_errors,
                "console_errors": console_errors,
            })
            browser.close()

    except Exception as error:
        qa["status"] = "failed"
        qa["error"] = f"{type(error).__name__}: {error}"
        restored = api.upload_file(
            "index.html",
            backup,
            overwrite=True,
            expected_target_sha256=after_sha,
            create_parents=False,
        )
        if restored.get("committed") is not True or restored.get("sha256") != before_sha:
            raise RuntimeError(qa["error"] + "; automatic rollback was not confirmed.") from None
        if api.read_bytes("index.html") != original:
            raise RuntimeError(qa["error"] + "; original HTML differs after rollback.") from None

    report = {
        "status": "success" if qa["status"] == "passed" else "rolled_back_after_qa_failure",
        "site": "https://prom-skupka.ru/",
        "repository": "dbnz5628-byte/prom-skupka",
        "site_handler_version": "2.5.0",
        "index_before_sha256": before_sha,
        "index_after_sha256": after_sha if qa["status"] == "passed" else before_sha,
        "verified_rollback_artifact": "index-before-update.html",
        "rollback_sha256": before_sha,
        "changes": [
            "Desktop header shows the phone number only; WhatsApp/MAX shortcuts removed from header",
            "Desktop header phone opens the right-side contact drawer",
            "Mobile header uses a visible three-stroke inline SVG burger icon",
            "Mobile phone button uses a separate inline SVG phone icon and opens the same contact drawer",
            "Contact drawer uses inline SVG phone/email/close icons and existing WhatsApp/MAX SVG assets",
            "Legal placeholder links added to the footer",
            "Existing lead modal, menu navigation, and gallery interactions preserved",
        ],
        "legal_placeholder_links": [
            {"label": "Политика обработки персональных данных", "href": "/privacy-policy/"},
            {"label": "Согласие на обработку персональных данных", "href": "/personal-data-consent/"},
            {"label": "Сведения о владельце сайта", "href": "/site-owner-info/"},
        ],
        "placeholder_pages_created": False,
        "database_modified": False,
        "site_files_modified": qa["status"] == "passed",
        "browser_qa": qa,
    }
    (ARTIFACTS / "site-change-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (ARTIFACTS / "index.html").write_bytes(updated)
    (ARTIFACTS / "index-before-update.html").write_bytes(original)

    if qa["status"] != "passed":
        print("SITE_UPDATE_ROLLED_BACK_AFTER_QA_FAILURE")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        raise RuntimeError(qa["error"])
    print("SITE_HEADER_DRAWER_LEGAL_FOOTER_UPDATE=SUCCESS")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("TASK_FINISHED")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
