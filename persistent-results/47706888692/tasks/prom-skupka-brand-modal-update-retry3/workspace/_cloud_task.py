
from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

ARTIFACTS = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
ARTIFACTS.mkdir(parents=True, exist_ok=True)
GEN_RUN = "47706179164"
GEN_BRANCH = "sandbox-results/run-47706179164-attempt-1"
GEN_BASE = (
    "https://raw.githubusercontent.com/dbnz5628-byte/prom-skupka/"
    + GEN_BRANCH
    + "/persistent-results/47706179164/tasks/crazyrouter-brand-logo/artifacts/"
)
RUN_ID = os.environ.get("GITHUB_RUN_ID", "site-update")

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def download_asset(name: str) -> bytes:
    url = GEN_BASE + quote(name)
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "PromSkupka-CloudSandbox-SiteUpdate/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            if response.status != 200:
                raise RuntimeError(f"Generated asset download returned HTTP {response.status}: {name}")
            data = response.read(40 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Generated asset download failed with HTTP {error.code}: {name}") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"Generated asset download failed: {error.reason}") from None
    if not data or len(data) > 40 * 1024 * 1024:
        raise RuntimeError(f"Generated asset is empty or too large: {name}")
    return data

def assert_count(text: str, needle: str, expected: int, label: str) -> None:
    actual = text.count(needle)
    if actual != expected:
        raise RuntimeError(f"Expected {expected} exact occurrence(s) of {label}; found {actual}.")

def add_css(html: str, css: str) -> str:
    assert_count(html, "</style>", 1, "closing style tag")
    return html.replace("</style>", css + "\n</style>", 1)

def upload_new(api: SiteFilesApiClient, site_path: str, local_path: Path, expected_hash: str | None = None):
    if api.exists(site_path):
        existing = api.read_bytes(site_path)
        existing_hash = sha256(existing)
        if expected_hash is None or existing_hash != expected_hash or existing != local_path.read_bytes():
            raise RuntimeError(f"An existing asset at {site_path} does not match the generated file; refusing to overwrite it.")
        return {"path": site_path, "bytes": len(existing), "sha256": existing_hash, "reused": True}
    result = api.upload_file(
        site_path,
        local_path,
        overwrite=False,
        create_parents=True,
        chunk_bytes=1024 * 1024,
    )
    if result.get("committed") is not True:
        raise RuntimeError(f"Site Handler did not confirm upload_commit for {site_path}.")
    if result.get("sha256") != expected_hash:
        raise RuntimeError(f"Uploaded asset SHA-256 mismatch for {site_path}.")
    if result.get("bytes") != local_path.stat().st_size:
        raise RuntimeError(f"Uploaded asset byte count mismatch for {site_path}.")
    return {"path": site_path, "bytes": result["bytes"], "sha256": result["sha256"], "reused": False}

def main() -> int:
    import struct

    # Obtain the exact generated files plus their immutable generation report.
    logo_bytes = download_asset("prom-skupka-logo-transparent.png")
    favicon_bytes = download_asset("favicon.ico")
    favicon_png_bytes = download_asset("favicon-32.png")
    apple_bytes = download_asset("apple-touch-icon.png")
    generation_metadata = json.loads(download_asset("generation-metadata.json").decode("utf-8"))

    if generation_metadata.get("status") != "generated_and_verified":
        raise RuntimeError("The Crazyrouter logo generation report is not verified.")
    outputs = generation_metadata.get("outputs", {})
    logo_info = outputs.get("logo", {})
    ico_info = outputs.get("favicon_ico", {})
    png_info = outputs.get("favicon_32", {})
    apple_info = outputs.get("apple_touch_icon", {})
    if sha256(logo_bytes) != logo_info.get("sha256"):
        raise RuntimeError("The logo bytes do not match the Crazyrouter generation SHA-256.")
    if sha256(favicon_bytes) != ico_info.get("sha256"):
        raise RuntimeError("The ICO bytes do not match the generated favicon SHA-256.")
    if sha256(favicon_png_bytes) != png_info.get("sha256"):
        raise RuntimeError("The PNG favicon bytes do not match the generated SHA-256.")
    if sha256(apple_bytes) != apple_info.get("sha256"):
        raise RuntimeError("The Apple touch icon bytes do not match the generated SHA-256.")
    if generation_metadata.get("outputs", {}).get("background_transparency_verified") is not True:
        raise RuntimeError("The Crazyrouter report does not verify a transparent logo background.")
    if generation_metadata.get("outputs", {}).get("transparent_pixels", 0) < 100:
        raise RuntimeError("The generated logo has no sufficiently large transparent area.")
    if len(logo_bytes) < 33 or logo_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError("The generated logo is not a valid PNG.")
    if struct.unpack(">II", logo_bytes[16:24]) != (1024, 1024):
        raise RuntimeError("The generated logo is not 1024x1024.")
    if logo_bytes[25] not in (4, 6):
        raise RuntimeError("The generated PNG does not contain an alpha-capable color type.")
    if not favicon_bytes.startswith(b"\x00\x00\x01\x00"):
        raise RuntimeError("The generated favicon is not a valid ICO file.")
    for png_data in (favicon_png_bytes, apple_bytes):
        if len(png_data) < 33 or png_data[:8] != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError("A generated favicon PNG failed its file-signature check.")

    logo_local = ARTIFACTS / "prom-skupka-logo-transparent.png"
    ico_local = ARTIFACTS / "favicon.ico"
    favicon_png_local = ARTIFACTS / "favicon-32.png"
    apple_local = ARTIFACTS / "apple-touch-icon.png"
    logo_local.write_bytes(logo_bytes)
    ico_local.write_bytes(favicon_bytes)
    favicon_png_local.write_bytes(favicon_png_bytes)
    apple_local.write_bytes(apple_bytes)
    (ARTIFACTS / "generation-metadata.json").write_bytes(
        json.dumps(generation_metadata, ensure_ascii=False, indent=2).encode("utf-8")
    )

    api = SiteFilesApiClient.from_environment()
    current_html = api.read_bytes("index.html")
    try:
        html = current_html.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise RuntimeError("The current index.html is not valid UTF-8; refusing to rewrite it.") from None
    before_hash = sha256(current_html)

    # Store an exact rollback copy in the task artifacts. The Site Handler
    # protects the private-backups path, so keep this backup in the sandbox
    # and use the SHA-guarded upload for any restoration.
    backup_path = "Cloud Sandbox persistent task artifact: index-before-update.html"
    backup_local = ARTIFACTS / "index-before-update.html"
    backup_local.write_bytes(current_html)
    backup_check = backup_local.read_bytes()
    if backup_check != current_html:
        raise RuntimeError("The pre-update sandbox backup did not match the live index.html.")
    backup_hash = sha256(backup_check)

    # Versioned paths avoid silently replacing any unrelated existing assets.
    brand_path = f"assets/brand/prom-skupka-logo-{GEN_RUN}.png"
    favicon_path = "favicon.ico"
    favicon_png_path = f"assets/brand/favicon-32-{GEN_RUN}.png"
    apple_path = f"assets/brand/apple-touch-icon-{GEN_RUN}.png"

    uploaded = []
    uploaded.append(upload_new(api, brand_path, logo_local, sha256(logo_bytes)))
    uploaded.append(upload_new(api, favicon_path, ico_local, sha256(favicon_bytes)))
    uploaded.append(upload_new(api, favicon_png_path, favicon_png_local, sha256(favicon_png_bytes)))
    uploaded.append(upload_new(api, apple_path, apple_local, sha256(apple_bytes)))

    # Replace the existing placeholder snowflake with the generated transparent icon.
    old_header_mark = '<span class="mark" aria-hidden="true">❄</span>'
    new_header_mark = (
        '<span class="mark" aria-hidden="true">'
        f'<img src="/{brand_path}" alt="" width="50" height="50" decoding="async">'
        "</span>"
    )
    assert_count(html, old_header_mark, 1, "header placeholder snowflake")
    html = html.replace(old_header_mark, new_header_mark, 1)

    old_header_wordmark = '<b>prom-<span>skupka</span></b>'
    new_header_wordmark = '<b class="brand-wordmark">PROM-SKUPKA</b>'
    assert_count(html, old_header_wordmark, 1, "header lowercase wordmark")
    html = html.replace(old_header_wordmark, new_header_wordmark, 1)

    old_footer_mark = '<span class="footer-mark" aria-hidden="true">❄</span>'
    new_footer_mark = (
        '<span class="footer-mark" aria-hidden="true">'
        f'<img src="/{brand_path}" alt="" width="45" height="45" loading="eager">'
        "</span>"
    )
    assert_count(html, old_footer_mark, 1, "footer placeholder snowflake")
    html = html.replace(old_footer_mark, new_footer_mark, 1)

    old_footer_wordmark = '<span class="footer-brand-name">prom-<b>skupka</b></span>'
    new_footer_wordmark = '<span class="footer-brand-name">PROM-SKUPKA</span>'
    assert_count(html, old_footer_wordmark, 1, "footer lowercase wordmark")
    html = html.replace(old_footer_wordmark, new_footer_wordmark, 1)

    # Swap the old SVG favicon reference for the generated multi-size transparent icon set.
    old_favicon_tag = '<link rel="icon" type="image/svg+xml" href="/assets/favicon.svg">'
    assert_count(html, old_favicon_tag, 1, "old SVG favicon link")
    new_favicon_tags = (
        f'<link rel="icon" type="image/x-icon" href="/{favicon_path}">'
        f'<link rel="icon" type="image/png" sizes="32x32" href="/{favicon_png_path}">'
        f'<link rel="apple-touch-icon" sizes="180x180" href="/{apple_path}">'
    )
    html = html.replace(old_favicon_tag, new_favicon_tags, 1)

    brand_and_modal_css = r"""
/* PROM-SKUPKA transparent brand symbol */
.brand .mark{
  width:52px;height:52px;flex:none;display:grid;place-items:center;
  padding:0;border:0;border-radius:0;color:inherit;background:transparent;
  box-shadow:none;font-size:0;overflow:visible;
}
.brand .mark img{display:block;width:100%;height:100%;object-fit:contain}
.brand .brand-wordmark{
  display:block;color:var(--navy);font-size:clamp(20px,2vw,24px);
  line-height:1.05;font-weight:950;letter-spacing:-.65px;white-space:nowrap;
}
.footer-mark{
  width:52px;height:52px;flex:none;display:grid;place-items:center;
  padding:0;border:0;border-radius:0;color:inherit;background:transparent;
  box-shadow:none;font-size:0;overflow:visible;
}
.footer-mark img{display:block;width:100%;height:100%;object-fit:contain}
.footer-brand-name{
  color:#fff;font-size:23px;font-weight:950;letter-spacing:-.55px;
  line-height:1.05;white-space:nowrap;text-transform:uppercase;
}
.footer-brand-name b{color:#fff}

/* Lead request modal */
.lead-modal-overlay[hidden]{display:none!important}
.lead-modal-overlay{
  position:fixed;inset:0;z-index:2500;display:grid;place-items:center;
  padding:22px;background:rgba(3,25,46,.76);backdrop-filter:blur(11px);
  -webkit-backdrop-filter:blur(11px);opacity:0;visibility:hidden;
  pointer-events:none;transition:opacity .22s ease,visibility .22s ease;
}
.lead-modal-overlay.is-open{opacity:1;visibility:visible;pointer-events:auto}
.lead-modal-dialog{
  position:relative;width:min(100%,560px);max-height:min(92vh,820px);
  overflow:auto;padding:38px 42px 34px;border:1px solid rgba(164,211,235,.78);
  border-radius:27px;background:
    radial-gradient(circle at 100% 0,rgba(85,196,232,.16),transparent 36%),
    linear-gradient(150deg,#fff 0%,#f7fbfe 60%,#edf7fd 100%);
  box-shadow:0 32px 100px rgba(0,18,37,.38),inset 0 1px 0 #fff;
  transform:translateY(16px) scale(.985);transition:transform .24s cubic-bezier(.2,.8,.2,1);
}
.lead-modal-overlay.is-open .lead-modal-dialog{transform:translateY(0) scale(1)}
.lead-modal-dialog:before{
  content:"";position:absolute;left:34px;right:34px;top:0;height:4px;
  border-radius:0 0 8px 8px;background:linear-gradient(90deg,#087fc3 0%,#55c4e8 55%,#f28a0a 100%);
}
.lead-modal-close{
  position:absolute;top:18px;right:18px;z-index:2;width:42px;height:42px;
  display:grid;place-items:center;padding:0;border:1px solid #d5e7f2;
  border-radius:14px;background:#fff;color:#315a79;cursor:pointer;
  transition:transform .18s ease,background .18s ease,border-color .18s ease,color .18s ease;
}
.lead-modal-close:hover{transform:rotate(90deg);background:#fff5e8;border-color:#f6c37c;color:#b85f00}
.lead-modal-close svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.lead-modal-brand{display:flex;align-items:center;gap:12px;margin:0 56px 18px 0}
.lead-modal-brand img{width:48px;height:48px;object-fit:contain;flex:none}
.lead-modal-eyebrow{display:block;color:#087fc3;font-size:10px;font-weight:950;letter-spacing:1.35px;text-transform:uppercase}
.lead-modal-brand small{display:block;margin-top:3px;color:#7290a5;font-size:10px;font-weight:700;letter-spacing:.35px}
.lead-modal-dialog h2{
  margin:0;color:#052d56;font-size:clamp(26px,4vw,35px);line-height:1.08;
  letter-spacing:-.9px;font-weight:900;
}
.lead-modal-intro{margin:13px 0 24px;color:#58738a;font-size:14px;line-height:1.6}
.lead-modal-form{display:grid;gap:14px}
.lead-modal-field{display:grid;gap:7px;color:#244b6b;font-size:12px;font-weight:850}
.lead-modal-field input{
  width:100%;min-height:51px;padding:13px 15px;border:1px solid #cfe2ef;
  border-radius:13px;outline:none;background:rgba(255,255,255,.92);
  color:#123b60;font:inherit;font-size:15px;font-weight:600;
  box-shadow:inset 0 1px 2px rgba(7,59,112,.035);
  transition:border-color .18s ease,box-shadow .18s ease,background .18s ease;
}
.lead-modal-field input::placeholder{color:#9aafbf;font-weight:500}
.lead-modal-field input:focus{border-color:#168cc8;background:#fff;box-shadow:0 0 0 4px rgba(8,127,195,.12)}
.lead-modal-consent{display:flex;align-items:flex-start;gap:10px;margin:2px 0 1px;color:#5a7488;font-size:11px;line-height:1.5;font-weight:600;cursor:pointer}
.lead-modal-consent input{
  appearance:auto;flex:none;width:17px;height:17px;margin:1px 0 0;
  accent-color:#087fc3;cursor:pointer;
}
.lead-modal-submit{
  position:relative;isolation:isolate;overflow:hidden;display:flex;align-items:center;
  justify-content:center;gap:12px;width:100%;min-height:55px;margin-top:3px;
  padding:14px 22px;border:0;border-radius:15px;color:#fff;
  background:linear-gradient(115deg,#ffad27 0%,#f28a0a 50%,#e96e00 100%);
  box-shadow:0 11px 26px rgba(242,138,10,.29),inset 0 1px 0 rgba(255,255,255,.25);
  font-family:inherit;font-size:14px;font-weight:900;letter-spacing:.15px;
  cursor:pointer;transition:transform .2s ease,box-shadow .2s ease,filter .2s ease;
}
.lead-modal-submit:before{
  content:"";position:absolute;z-index:-1;top:-60%;bottom:-60%;left:-46%;
  width:32%;transform:skewX(-22deg);
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.72),transparent);
  animation:lead-modal-shine 3.3s ease-in-out infinite;
}
.lead-modal-submit:hover{
  transform:translateY(-3px);filter:saturate(1.12);
  box-shadow:0 16px 34px rgba(242,138,10,.42),0 0 0 4px rgba(242,138,10,.11);
}
.lead-modal-submit:active{transform:translateY(-1px) scale(.995)}
.lead-modal-submit svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.lead-modal-submit span{position:relative;z-index:1}
.lead-modal-note{margin:12px 0 0;color:#7890a3;font-size:10px;line-height:1.5;text-align:center}
@keyframes lead-modal-shine{
  0%,18%{left:-46%;opacity:0}
  24%{opacity:1}
  52%{left:122%;opacity:0}
  100%{left:122%;opacity:0}
}
@media(max-width:620px){
  .brand .mark{width:44px;height:44px}
  .brand .brand-wordmark{font-size:19px;letter-spacing:-.5px}
  .footer-mark{width:46px;height:46px}
  .footer-brand-name{font-size:21px}
  .lead-modal-overlay{padding:12px;align-items:center}
  .lead-modal-dialog{width:100%;max-height:94vh;padding:31px 22px 24px;border-radius:22px}
  .lead-modal-dialog:before{left:22px;right:22px}
  .lead-modal-close{top:13px;right:13px;width:38px;height:38px;border-radius:12px}
  .lead-modal-brand{gap:9px;margin:0 45px 15px 0}
  .lead-modal-brand img{width:42px;height:42px}
  .lead-modal-dialog h2{font-size:28px}
  .lead-modal-intro{font-size:13px;margin:11px 0 20px}
}
@media(prefers-reduced-motion:reduce){
  .lead-modal-overlay,.lead-modal-dialog,.lead-modal-close,.lead-modal-submit{transition:none!important}
  .lead-modal-submit:before{animation:none!important}
}
"""
    html = add_css(html, brand_and_modal_css)

    modal_markup = f"""
<div class="lead-modal-overlay" id="lead-modal-overlay" hidden aria-hidden="true">
  <section class="lead-modal-dialog" role="dialog" aria-modal="true" aria-labelledby="lead-modal-title" aria-describedby="lead-modal-description">
    <button class="lead-modal-close" type="button" aria-label="Закрыть форму">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"></path></svg>
    </button>
    <div class="lead-modal-brand">
      <img src="/{brand_path}" alt="" width="48" height="48">
      <span><strong class="lead-modal-eyebrow">ЗАЯВКА НА ВЫКУП</strong><small>PROM-SKUPKA · ПРОМЫШЛЕННОЕ ХОЛОДИЛЬНОЕ ОБОРУДОВАНИЕ</small></span>
    </div>
    <h2 id="lead-modal-title">Узнайте стоимость вашего оборудования</h2>
    <p class="lead-modal-intro" id="lead-modal-description">Оставьте контакты — обсудим оценку, демонтаж и вывоз. Наш специалист свяжется с вами и уточнит детали.</p>
    <form class="lead-modal-form" id="lead-modal-form">
      <label class="lead-modal-field" for="lead-modal-name">Ваше имя
        <input id="lead-modal-name" name="name" type="text" placeholder="Как к вам обращаться" autocomplete="name" minlength="2" maxlength="80" required>
      </label>
      <label class="lead-modal-field" for="lead-modal-phone">Номер телефона
        <input id="lead-modal-phone" name="phone" type="tel" placeholder="+7 (___) ___-__-__" autocomplete="tel" inputmode="tel" pattern="[0-9()+ -]{{7,24}}" minlength="7" maxlength="24" required>
      </label>
      <label class="lead-modal-consent" for="lead-modal-consent">
        <input id="lead-modal-consent" name="consent" type="checkbox" value="yes" required>
        <span>Я соглашаюсь на обработку персональных данных и обратный звонок.</span>
      </label>
      <button class="lead-modal-submit" type="submit"><span>Получить предложение</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 5l7 7-7 7"></path></svg></button>
    </form>
    <p class="lead-modal-note">После нажатия откроется почтовое приложение с подготовленной заявкой для zakaz@promskupka.ru.</p>
  </section>
</div>
"""
    assert_count(html, "</body>", 1, "closing body tag")
    if 'id="lead-modal-overlay"' in html:
        raise RuntimeError("The lead modal already exists in index.html; refusing to insert a duplicate.")
    html = html.replace("</body>", modal_markup + "\n</body>", 1)

    modal_script = r"""
<script>
(function(){
  'use strict';
  var overlay=document.getElementById('lead-modal-overlay');
  if(!overlay)return;
  var dialog=overlay.querySelector('.lead-modal-dialog');
  var form=document.getElementById('lead-modal-form');
  var closeButton=overlay.querySelector('.lead-modal-close');
  var previousFocus=null;
  var previousOverflow='';
  var isClosing=false;

  function openLeadModal(trigger){
    if(!overlay.hidden||isClosing)return;
    previousFocus=trigger||document.activeElement;
    previousOverflow=document.body.style.overflow;
    var mobileMenu=document.querySelector('.mobile');
    if(mobileMenu&&mobileMenu.open)mobileMenu.open=false;
    overlay.hidden=false;
    overlay.setAttribute('aria-hidden','false');
    document.body.style.overflow='hidden';
    document.body.classList.add('lead-modal-open');
    window.requestAnimationFrame(function(){
      overlay.classList.add('is-open');
      var nameField=overlay.querySelector('input[name="name"]');
      if(nameField)nameField.focus();
    });
  }

  function closeLeadModal(){
    if(overlay.hidden||isClosing)return;
    isClosing=true;
    overlay.classList.remove('is-open');
    overlay.setAttribute('aria-hidden','true');
    document.body.classList.remove('lead-modal-open');
    document.body.style.overflow=previousOverflow;
    window.setTimeout(function(){
      overlay.hidden=true;
      isClosing=false;
      if(previousFocus&&typeof previousFocus.focus==='function'&&previousFocus.isConnected){
        previousFocus.focus();
      }
    },240);
  }

  // Convert all lead/contact actions into the same accessible request dialog.
  // Detail links, menu controls, gallery controls, social links and utility buttons remain untouched.
  document.addEventListener('click',function(event){
    var trigger=event.target&&event.target.closest
      ?event.target.closest('a.btn,.equipment-offer,.banner-action,.nom-action,.area-bottom-button,.footer-offer-card > a,.drawer-main-cta,[data-open-contacts]')
      :null;
    if(!trigger||trigger.closest('.equipment-more'))return;
    event.preventDefault();
    event.stopImmediatePropagation();
    openLeadModal(trigger);
  },true);

  closeButton.addEventListener('click',closeLeadModal);
  overlay.addEventListener('click',function(event){
    if(event.target===overlay)closeLeadModal();
  });

  document.addEventListener('keydown',function(event){
    if(overlay.hidden||!overlay.classList.contains('is-open'))return;
    if(event.key==='Escape'){
      event.preventDefault();
      closeLeadModal();
      return;
    }
    if(event.key==='Tab'){
      var nodes=Array.prototype.slice.call(dialog.querySelectorAll(
        'a[href],button:not([disabled]),input:not([disabled]),[tabindex]:not([tabindex="-1"])'
      )).filter(function(node){
        return !node.hidden&&(node.offsetWidth||node.offsetHeight||node.getClientRects().length);
      });
      if(!nodes.length)return;
      var first=nodes[0],last=nodes[nodes.length-1];
      if(event.shiftKey&&document.activeElement===first){
        event.preventDefault();last.focus();
      }else if(!event.shiftKey&&document.activeElement===last){
        event.preventDefault();first.focus();
      }
    }
  });

  form.addEventListener('submit',function(event){
    event.preventDefault();
    if(!form.reportValidity())return;
    var fields=new FormData(form);
    var name=String(fields.get('name')||'').trim();
    var phone=String(fields.get('phone')||'').trim();
    var body=[
      'Здравствуйте! Прошу связаться со мной по вопросу выкупа промышленного холодильного оборудования.',
      '',
      'Имя: '+name,
      'Телефон: '+phone,
      'Согласие на обработку персональных данных: да'
    ].join('\n');
    var url='mailto:zakaz@promskupka.ru?subject='+
      encodeURIComponent('Заявка на выкуп оборудования с сайта PROM-SKUPKA')+
      '&body='+encodeURIComponent(body);
    window.location.href=url;
  });
})();
</script>
"""
    # Append the modal handler after the existing inline page scripts.
    html = html.replace("</body>", modal_script + "\n</body>", 1)

    updated_bytes = html.encode("utf-8")
    if updated_bytes == current_html:
        raise RuntimeError("Generated HTML unexpectedly matches the previous version.")
    if len(updated_bytes) > 1024 * 1024:
        raise RuntimeError("Updated index.html exceeds the single-upload 1 MiB limit.")

    changed_local = ARTIFACTS / "index.html"
    backup_local = ARTIFACTS / "index-before-update.html"
    changed_local.write_bytes(updated_bytes)
    backup_local.write_bytes(current_html)

    # Compare-and-swap upload: the target must still have the exact bytes inspected above.
    deployed = api.upload_file(
        "index.html",
        changed_local,
        overwrite=True,
        expected_target_sha256=before_hash,
        create_parents=False,
    )
    if deployed.get("committed") is not True or deployed.get("sha256") != sha256(updated_bytes):
        raise RuntimeError("Site Handler did not confirm the expected index.html upload.")

    # Confirm the live file is byte-identical to the prepared HTML.
    live_after = api.read_bytes("index.html")
    after_hash = sha256(live_after)
    if live_after != updated_bytes:
        raise RuntimeError("Live index.html does not match the prepared update.")

    qa = {
        "status": "not_run",
        "desktop": {},
        "mobile": {},
        "javascript_errors": [],
        "console_errors": [],
    }
    qa_error = None

    try:
        from playwright.sync_api import sync_playwright

        js_errors = []
        console_errors = []
        screenshots = {}
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            page.on("pageerror", lambda error: js_errors.append(str(error)))
            page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)

            response = page.goto("https://prom-skupka.ru/?brand_check=" + RUN_ID, wait_until="domcontentloaded", timeout=60000)
            if response is None or response.status >= 400:
                raise RuntimeError(f"Public site returned an unsuccessful response during QA: {None if response is None else response.status}.")
            page.wait_for_selector(".brand .mark img", timeout=15000)
            page.wait_for_selector(".footer-mark img", timeout=15000)

            def assert_logo_loaded(selector: str):
                locator = page.locator(selector)
                locator.scroll_into_view_if_needed(timeout=10000)
                page.wait_for_function(
                    "selector => { const img = document.querySelector(selector); return !!img && img.complete; }",
                    selector,
                    timeout=15000,
                )
                loaded = locator.evaluate("(img) => img.complete && img.naturalWidth === 1024")
                if not loaded:
                    raise RuntimeError(f"Brand logo did not load at selector {selector}.")

            assert_logo_loaded(".brand .mark img")
            assert_logo_loaded(".footer-mark img")
            header_name = page.locator(".brand-wordmark").inner_text().strip()
            footer_name = page.locator(".footer-brand-name").inner_text().strip()
            if header_name != "PROM-SKUPKA" or footer_name != "PROM-SKUPKA":
                raise RuntimeError("Header/footer wordmark is not uppercase PROM-SKUPKA.")

            favicon_response = page.request.get("https://prom-skupka.ru/" + favicon_path)
            if favicon_response.status >= 400 or not favicon_response.body().startswith(b"\x00\x00\x01\x00"):
                raise RuntimeError("Root favicon.ico did not return a valid ICO file.")

            def click_and_check(selector: str, label: str):
                locator = page.locator(selector).filter(visible=True).first
                if locator.count() == 0:
                    return False
                locator.scroll_into_view_if_needed(timeout=10000)
                locator.click(timeout=10000)
                page.locator("#lead-modal-overlay.is-open").wait_for(state="visible", timeout=5000)
                if page.locator("#contact-drawer.is-open").count():
                    raise RuntimeError(f"{label} incorrectly opened the old contact drawer.")
                page.locator(".lead-modal-close").click()
                page.locator("#lead-modal-overlay").wait_for(state="hidden", timeout=5000)
                return True

            cta_selectors = [
                ("a.btn.primary", "primary CTA"),
                ("a.btn.blue", "phone CTA"),
                (".equipment-offer", "equipment offer"),
                (".banner-action", "banner CTA"),
                (".nom-action", "nomenclature CTA"),
                (".area-bottom-button", "area CTA"),
                (".footer-offer-card > a", "footer offer CTA"),
                ("[data-open-contacts]", "contact CTA"),
            ]
            checked_ctas = []
            for selector, label in cta_selectors:
                if click_and_check(selector, label):
                    checked_ctas.append(label)

            # Fill the form and verify browser-native required-field validation.
            page.locator("a.btn.primary").first.scroll_into_view_if_needed()
            page.locator("a.btn.primary").first.click()
            page.locator("#lead-modal-overlay.is-open").wait_for(state="visible", timeout=5000)
            form_valid_empty = page.locator("#lead-modal-form").evaluate("(form) => form.checkValidity()")
            if form_valid_empty:
                raise RuntimeError("The request form accepted empty required fields.")
            page.locator("#lead-modal-name").fill("Тестовая заявка")
            page.locator("#lead-modal-phone").fill("+7 (915) 292-55-64")
            page.locator("#lead-modal-consent").check()
            form_valid_filled = page.locator("#lead-modal-form").evaluate("(form) => form.checkValidity()")
            if not form_valid_filled:
                raise RuntimeError("The request form did not validate after all required fields were completed.")
            close_animation = page.locator(".lead-modal-submit").evaluate("(button) => getComputedStyle(button, '::before').animationName")
            if close_animation != "lead-modal-shine":
                raise RuntimeError("The default shimmer effect is missing from the modal submit button.")
            page.screenshot(path=str(ARTIFACTS / "modal-desktop-qa.png"), full_page=False)
            page.locator(".lead-modal-close").click()
            page.locator("#lead-modal-overlay").wait_for(state="hidden", timeout=5000)

            # A Details link must preserve its normal behavior and must not invoke the lead modal.
            page.locator(".equipment-more").first.scroll_into_view_if_needed()
            page.locator(".equipment-more").first.click()
            if page.locator("#lead-modal-overlay.is-open").count():
                raise RuntimeError("A Подробнее link incorrectly opened the request modal.")

            # Gallery controls retain the original lightbox behavior.
            page.locator(".gallery-slide").first.scroll_into_view_if_needed()
            page.locator(".gallery-slide").first.click()
            page.locator("#gallery-lightbox").wait_for(state="visible", timeout=5000)
            page.locator(".gallery-lightbox-close").click()
            page.locator("#gallery-lightbox").wait_for(state="hidden", timeout=5000)

            desktop_overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
            if desktop_overflow:
                raise RuntimeError("Desktop viewport has horizontal overflow.")
            screenshots["desktop"] = "modal-desktop-qa.png"
            qa["desktop"] = {
                "viewport": "1440x1000",
                "http_status": response.status,
                "header_logo_loaded": True,
                "footer_logo_loaded": True,
                "header_wordmark": header_name,
                "footer_wordmark": footer_name,
                "cta_selectors_checked": checked_ctas,
                "form_empty_invalid": not form_valid_empty,
                "form_filled_valid": form_valid_filled,
                "button_shimmer": close_animation,
                "details_link_excluded": True,
                "gallery_lightbox_preserved": True,
                "horizontal_overflow": False,
            }

            # Mobile menu and modal get a separate responsive pass.
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto("https://prom-skupka.ru/?brand_check_mobile=" + RUN_ID, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector(".brand .mark img", timeout=15000)
            page.locator(".mobile summary").click()
            menu_open = page.locator(".mobile").evaluate("(details) => details.open")
            if not menu_open:
                raise RuntimeError("Mobile navigation menu did not open.")
            if page.locator("#lead-modal-overlay.is-open").count():
                raise RuntimeError("Opening the mobile menu incorrectly opened the lead modal.")
            page.locator(".mobile-links button[data-open-contacts]").click()
            page.locator("#lead-modal-overlay.is-open").wait_for(state="visible", timeout=5000)
            menu_closed_by_cta = not page.locator(".mobile").evaluate("(details) => details.open")
            if not menu_closed_by_cta:
                raise RuntimeError("The mobile menu did not close when its contact CTA opened the modal.")
            page.locator("#lead-modal-name").scroll_into_view_if_needed()
            page.screenshot(path=str(ARTIFACTS / "modal-mobile-qa.png"), full_page=False)
            page.locator(".lead-modal-close").click()
            page.locator("#lead-modal-overlay").wait_for(state="hidden", timeout=5000)
            mobile_overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
            if mobile_overflow:
                raise RuntimeError("Mobile viewport has horizontal overflow.")
            qa["mobile"] = {
                "viewport": "390x844",
                "mobile_menu_opens": menu_open,
                "contact_cta_opens_modal": True,
                "menu_closes_after_contact": menu_closed_by_cta,
                "modal_close_works": True,
                "horizontal_overflow": False,
            }

            qa["javascript_errors"] = js_errors
            qa["console_errors"] = console_errors
            if js_errors:
                raise RuntimeError("Browser reported JavaScript errors: " + " | ".join(js_errors[:3]))
            if console_errors:
                # Missing optional third-party resources are not expected on this page;
                # treat actual browser console errors as a regression.
                raise RuntimeError("Browser reported console errors: " + " | ".join(console_errors[:3]))
            browser.close()
        qa["status"] = "passed"
    except Exception as error:
        qa_error = f"{type(error).__name__}: {error}"
        qa["status"] = "failed"
        qa["error"] = qa_error

        # Automatic rollback prevents leaving a broken page live after a failed browser check.
        try:
            restored = api.upload_file(
                "index.html",
                backup_local,
                overwrite=True,
                expected_target_sha256=after_hash,
                create_parents=False,
            )
            if restored.get("committed") is not True or restored.get("sha256") != before_hash:
                raise RuntimeError("Rollback upload was not confirmed.")
            if api.read_bytes("index.html") != current_html:
                raise RuntimeError("Post-rollback index.html does not match the original bytes.")
            qa["rollback"] = "original index.html restored from the verified backup"
        except Exception as rollback_error:
            qa["rollback"] = "FAILED: " + str(rollback_error)
            raise RuntimeError(qa_error + "; automatic rollback also failed: " + str(rollback_error)) from None

    report = {
        "status": "success" if qa["status"] == "passed" else "rolled_back_after_qa_failure",
        "site": "https://prom-skupka.ru/",
        "repository": "dbnz5628-byte/prom-skupka",
        "site_handler_version": "2.5.0",
        "generated_logo_run_id": GEN_RUN,
        "assets_uploaded": uploaded,
        "index_before_sha256": before_hash,
        "index_after_sha256": after_hash if qa["status"] == "passed" else before_hash,
        "verified_backup_path": backup_path,
        "verified_backup_sha256": backup_hash,
        "header_wordmark": "PROM-SKUPKA",
        "footer_wordmark": "PROM-SKUPKA",
        "modal": {
            "required_fields": ["name", "phone", "personal-data-consent"],
            "submit_action": "mailto:zakaz@promskupka.ru",
            "submit_note": "Opens the visitor's default mail application; no server or database lead storage is configured.",
            "cta_selector_groups": [
                "a.btn",
                ".equipment-offer",
                ".banner-action",
                ".nom-action",
                ".area-bottom-button",
                ".footer-offer-card > a",
                ".drawer-main-cta",
                "[data-open-contacts]",
            ],
            "excluded": [
                ".equipment-more",
                "navigation links and mobile menu summary",
                "gallery/lightbox controls",
                "WhatsApp and MAX links",
                "floating back-to-top button",
            ],
            "close_button": "inline SVG",
            "submit_button_effect": "continuous shine plus hover lift/glow",
        },
        "browser_qa": qa,
        "site_files_modified": qa["status"] == "passed",
        "database_modified": False,
        "api_key_logged": False,
    }
    (ARTIFACTS / "site-change-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (ARTIFACTS / "index.html").write_bytes(updated_bytes)
    (ARTIFACTS / "index-before-update.html").write_bytes(current_html)

    if qa["status"] != "passed":
        print("SITE_UPDATE_ROLLED_BACK_AFTER_QA_FAILURE")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        raise RuntimeError(qa_error or "Browser QA failed; original page was restored.")

    print("SITE_UPDATE_AND_BROWSER_QA=SUCCESS")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("TASK_FINISHED")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
