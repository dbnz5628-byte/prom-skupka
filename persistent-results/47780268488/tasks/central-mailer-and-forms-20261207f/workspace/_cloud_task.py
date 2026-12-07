from __future__ import annotations
import hashlib, io, json, os, re, sys, traceback
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient, SiteFileNotFoundError

BASE_URL = "https://prom-skupka.ru"
BACKUP_DIR = "storage/backups/mail-forms-20261207"
ARTIFACTS = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
ARTIFACTS.mkdir(parents=True, exist_ok=True)
api = SiteFilesApiClient.from_environment()

EXPECTED = {
    "app/config/pages.php": "df15fd8c42079615ac163c654b4c81339742e79ce75a3d3373cfa51fc6fb05d3",
    "app/views/content-page.php": "8c44beb7b0633ea686616b09884cc75ec70d8d761b4736cbb0a17bfbd2f7f255",
    "app/views/footer.php": "bcd02707e19e5afac8278596d004b19de36efc8b738f309c558072514e21e271",
    "app/views/homepage-legacy-content.php": "eb08d40f5203da44e13655d3731a021b2cd456bb839c4013ad0cd34e0b1cc8dc",
    "app/views/homepage-legacy-scripts.php": "2617bc32f60f3a72919c5cd85246c6fbc4574d6f49d164688a6e2d7dd759d2ed",
    "app/views/city-page.php": "bfa17c387c1aa881ac408d01d8e4e3236e6804ceeaaf12c3789ab08d92b2e91e",
    "app/views/partials/service-area.php": "7571a739696497f0d52be126170b774bd34b5ffd7cdfa3b9a6e30a9c6c4f752c",
    "assets/css/site.css": "8908fbb1034507b514a610730f3b9c949b0dc7df55daaf808a6c0dabdec2ec50",
    "index.html": "95fdf1f984e6a83fc219ea65fabd4833a4d97da837d6cd2a1511000ef78802e1",
}
TARGETS = list(EXPECTED) + ["app/config/site.php"]
existing: dict[str, bytes] = {}
original_hashes: dict[str, str] = {}
proposed: dict[str, bytes] = {}
created: dict[str, str] = {}
updated: dict[str, dict] = {}
backup_paths: dict[str, str] = {}
backup_verified = False
report: dict = {}
new_files: dict[str, bytes] = {}
created_dirs: list[str] = []

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def live_sha(path: str) -> str:
    return str(api.hash(path).get("sha256") or "")

def read_text(path: str) -> str:
    raw = existing[path]
    return raw.decode("utf-8-sig", "strict")

def put_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label}; found {count}.")
    return source.replace(old, new, 1)

def replace_mailto_cta(source: str, label: str) -> tuple[str, int]:
    # Preserve plain email links, but point every mailto action with a prepared subject/body to the quote modal.
    source = source.replace("zakaz@promskupka.ru", "alex_stroy2015@mail.ru")
    return re.subn(
        r'href="mailto:alex_stroy2015@mail\.ru\?[^"]*"',
        'href="#site-quote-modal" data-open-quote',
        source,
    )

def backup_originals() -> None:
    global backup_verified
    parent_items = api.list_dir("storage/backups", limit=500).get("items", [])
    parent_names = {
        str(x.get("name")) for x in parent_items
        if isinstance(x, dict) and x.get("type") == "directory"
    }
    folder_name = BACKUP_DIR.split("/")[-1]
    if folder_name not in parent_names:
        api.mkdir(BACKUP_DIR, parents=False)
        created_dirs.append(BACKUP_DIR)
        backup_items = []
    else:
        backup_items = api.list_dir(BACKUP_DIR, limit=500).get("items", [])
    backup_names = {
        str(x.get("name")) for x in backup_items if isinstance(x, dict)
    }
    for path, data in existing.items():
        name = path.replace("/", "__") + ".bak"
        backup_path = BACKUP_DIR + "/" + name
        digest = sha(data)
        if name in backup_names:
            if live_sha(backup_path) != digest:
                raise RuntimeError("The existing backup has different content: " + backup_path)
        else:
            result = api.upload_file(
                backup_path, io.BytesIO(data),
                overwrite=False, create_parents=False
            )
            if result.get("committed") is False or live_sha(backup_path) != digest:
                raise RuntimeError("Backup checksum did not verify: " + backup_path)
        backup_paths[path] = backup_path
    backup_verified = True

# Shared global request form. The same endpoint also receives the contacts-page form.
quote_modal_php = r'''<?php
$quoteSourcePath = parse_url((string) ($_SERVER['REQUEST_URI'] ?? '/'), PHP_URL_PATH);
if (!is_string($quoteSourcePath) || $quoteSourcePath === '') {
    $quoteSourcePath = '/';
}
?>
<div class="site-quote-overlay" id="site-quote-modal" hidden>
  <section class="site-quote-dialog" role="dialog" aria-modal="true" aria-labelledby="site-quote-title" aria-describedby="site-quote-description">
    <button class="site-quote-close" type="button" data-close-quote aria-label="Закрыть форму">×</button>
    <div class="site-quote-brand">
      <span class="site-quote-monogram" aria-hidden="true">PS</span>
      <span><strong>PROM-SKUPKA</strong><small>ПРОМЫШЛЕННОЕ ХОЛОДИЛЬНОЕ ОБОРУДОВАНИЕ</small></span>
    </div>
    <span class="site-quote-kicker">ЗАЯВКА НА ОЦЕНКУ</span>
    <h2 id="site-quote-title">Оценить оборудование</h2>
    <p class="site-quote-intro" id="site-quote-description">Опишите оборудование и оставьте контакты. Фотографии помогут быстрее подготовить предварительную оценку.</p>
    <form class="site-quote-form" action="<?= h(preview_url('send-mail.php')) ?>" method="post" enctype="multipart/form-data">
      <input type="hidden" name="form_type" value="equipment_quote">
      <input type="hidden" name="source_page" value="<?= h($quoteSourcePath) ?>">
      <div class="site-honeypot" aria-hidden="true">
        <label>Не заполняйте это поле<input type="text" name="company_website" value="" tabindex="-1" autocomplete="off"></label>
      </div>
      <div class="site-quote-grid">
        <label class="site-quote-field">Ваше имя
          <input type="text" name="name" autocomplete="name" minlength="2" maxlength="80" placeholder="Как к вам обращаться" required>
        </label>
        <label class="site-quote-field">Номер телефона
          <input type="tel" name="phone" autocomplete="tel" inputmode="tel" minlength="7" maxlength="24" placeholder="+7 (___) ___-__-__" required>
        </label>
        <label class="site-quote-field">Электронная почта
          <input type="email" name="email" autocomplete="email" maxlength="180" placeholder="name@example.com">
        </label>
        <label class="site-quote-field">Город
          <input type="text" name="city" maxlength="120" placeholder="Где находится оборудование">
        </label>
        <label class="site-quote-field">Модель оборудования
          <input type="text" name="model" maxlength="180" placeholder="Производитель и модель">
        </label>
        <label class="site-quote-field">Состояние
          <select name="condition">
            <option value="">Выберите состояние</option>
            <option value="Рабочее">Рабочее</option>
            <option value="Неисправное">Неисправное</option>
            <option value="Не подключено / неизвестно">Не подключено / неизвестно</option>
            <option value="Новое">Новое</option>
          </select>
        </label>
      </div>
      <label class="site-quote-field">Дополнительная информация
        <textarea name="message" rows="3" maxlength="5000" placeholder="Тип оборудования, количество, комплектность, условия демонтажа и вывоза"></textarea>
      </label>
      <label class="site-quote-field site-quote-upload">Фотографии и документы
        <input type="file" name="attachments[]" accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf" multiple>
        <small>До 5 файлов JPG, PNG, WEBP или PDF. Общий размер — до 8 МБ.</small>
      </label>
      <label class="site-quote-consent">
        <input type="checkbox" name="consent" value="yes" required>
        <span>Соглашаюсь на обработку персональных данных в соответствии с <a href="<?= h(preview_url('privacy-policy/')) ?>" target="_blank" rel="noopener noreferrer">политикой обработки персональных данных</a>.</span>
      </label>
      <button class="site-quote-submit" type="submit"><span>Отправить заявку</span><span aria-hidden="true">→</span></button>
      <p class="site-quote-note">Заявка будет отправлена менеджерам PROM-SKUPKA. После отправки откроется страница подтверждения.</p>
    </form>
  </section>
</div>
'''

quote_modal_css = r'''
/* Central mail forms and equipment quote modal */
.site-quote-overlay[hidden]{display:none!important}
.site-quote-overlay{position:fixed;inset:0;z-index:2600;display:grid;place-items:center;padding:18px;background:rgba(3,25,46,.76);backdrop-filter:blur(10px);opacity:0;visibility:hidden;pointer-events:none;transition:opacity .2s ease,visibility .2s ease}
.site-quote-overlay.is-open{opacity:1;visibility:visible;pointer-events:auto}
.site-quote-dialog{position:relative;width:min(100%,720px);max-height:min(94vh,900px);overflow:auto;padding:34px 38px 30px;border:1px solid #cfe5f3;border-radius:25px;background:radial-gradient(circle at 100% 0,rgba(85,196,232,.15),transparent 35%),linear-gradient(150deg,#fff 0%,#f7fbfe 60%,#edf7fd 100%);box-shadow:0 32px 100px rgba(0,18,37,.38);transform:translateY(14px) scale(.99);transition:transform .22s ease}
.site-quote-overlay.is-open .site-quote-dialog{transform:translateY(0) scale(1)}
.site-quote-dialog:before{content:"";position:absolute;left:34px;right:34px;top:0;height:4px;border-radius:0 0 8px 8px;background:linear-gradient(90deg,#087fc3 0%,#55c4e8 55%,#f28a0a 100%)}
.site-quote-close{position:absolute;top:15px;right:15px;width:40px;height:40px;border:1px solid #d5e7f2;border-radius:12px;background:#fff;color:#315a79;font-size:26px;line-height:1;cursor:pointer}
.site-quote-close:hover{color:#b85f00;border-color:#f6c37c;background:#fff5e8}
.site-quote-brand{display:flex;align-items:center;gap:12px;margin:0 54px 15px 0}
.site-quote-monogram{display:grid;place-items:center;width:44px;height:44px;border-radius:13px;color:#fff;background:linear-gradient(140deg,#087fc3,#073b70);font-weight:950}
.site-quote-brand strong{display:block;color:#073b70;font-size:15px;font-weight:950;letter-spacing:.3px}
.site-quote-brand small{display:block;margin-top:3px;color:#7290a5;font-size:9px;font-weight:750;letter-spacing:.45px}
.site-quote-kicker{display:block;margin:5px 0 7px;color:#087fc3;font-size:10px;font-weight:950;letter-spacing:1.3px}
.site-quote-dialog h2{margin:0;color:#052d56;font-size:clamp(25px,4vw,34px);line-height:1.12;letter-spacing:-.7px}
.site-quote-intro{margin:10px 0 20px;color:#58738a;font-size:13px;line-height:1.6}
.site-quote-form{display:grid;gap:13px}
.site-quote-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.site-quote-field{display:grid;gap:6px;color:#244b6b;font-size:12px;font-weight:850}
.site-quote-field input,.site-quote-field select,.site-quote-field textarea{width:100%;min-width:0;min-height:45px;padding:11px 13px;border:1px solid #cfe2ef;border-radius:11px;outline:none;background:#fff;color:#123b60;font:inherit;font-size:14px;font-weight:550;box-shadow:inset 0 1px 2px rgba(7,59,112,.035)}
.site-quote-field textarea{min-height:82px;resize:vertical}
.site-quote-field input:focus,.site-quote-field select:focus,.site-quote-field textarea:focus{border-color:#168cc8;box-shadow:0 0 0 3px rgba(8,127,195,.12)}
.site-quote-field input::placeholder,.site-quote-field textarea::placeholder{color:#9aafbf;font-weight:450}
.site-quote-upload input{padding:9px;background:#f8fcff}
.site-quote-upload small{color:#7290a5;font-size:10px;font-weight:550}
.site-quote-consent{display:flex;align-items:flex-start;gap:9px;color:#5a7488;font-size:11px;font-weight:600;line-height:1.5}
.site-quote-consent input{width:17px;height:17px;flex:0 0 auto;margin:1px 0 0;accent-color:#087fc3}
.site-quote-consent a{color:#087fc3}
.site-quote-submit{display:flex;align-items:center;justify-content:center;gap:12px;width:100%;min-height:52px;padding:13px 20px;border:0;border-radius:13px;color:#fff;background:linear-gradient(115deg,#ffad27 0%,#f28a0a 50%,#e96e00 100%);box-shadow:0 11px 26px rgba(242,138,10,.26);font:inherit;font-size:14px;font-weight:900;cursor:pointer;transition:transform .18s ease,box-shadow .18s ease}
.site-quote-submit:hover{transform:translateY(-2px);box-shadow:0 15px 30px rgba(242,138,10,.36)}
.site-quote-note{margin:0;color:#7890a3;font-size:10px;line-height:1.5;text-align:center}
.site-honeypot{position:absolute!important;left:-10000px!important;width:1px!important;height:1px!important;overflow:hidden!important}
.site-contact-form-panel{margin-top:30px;padding:28px;border:1px solid #cfe5f3;border-radius:20px;background:linear-gradient(145deg,#fff,#f2f9fd);box-shadow:0 12px 30px rgba(7,59,112,.07)}
.site-contact-form-panel h2{margin:0 0 8px;color:#073b70;font-size:25px;line-height:1.2}
.site-contact-form-panel>p{margin:0 0 20px;color:#58738a;font-size:13px}
.site-contact-form{display:grid;gap:14px}
.site-contact-form .site-quote-grid{gap:12px}
.site-contact-form .site-quote-field input,.site-contact-form .site-quote-field select,.site-contact-form .site-quote-field textarea{min-height:48px}
.site-contact-form .site-quote-field textarea{min-height:112px}
.site-form-error{margin:0 0 16px;padding:12px 14px;border:1px solid #f3c7b9;border-radius:10px;background:#fff5f1;color:#9a3e26;font-size:13px}
body.site-quote-open{overflow:hidden}
@media(max-width:620px){
 .site-quote-overlay{align-items:center;padding:9px}
 .site-quote-dialog{width:100%;max-height:96vh;padding:27px 17px 20px;border-radius:19px}
 .site-quote-dialog:before{left:18px;right:18px}
 .site-quote-close{top:11px;right:11px;width:36px;height:36px}
 .site-quote-brand{margin-right:43px;gap:9px}
 .site-quote-monogram{width:39px;height:39px}
 .site-quote-brand small{font-size:8px}
 .site-quote-grid{grid-template-columns:1fr}
 .site-contact-form-panel{padding:20px 16px}
}
@media(prefers-reduced-motion:reduce){.site-quote-overlay,.site-quote-dialog,.site-quote-close,.site-quote-submit{transition:none!important}}
'''

mail_forms_js = r'''(function () {
  'use strict';
  var overlay = document.getElementById('site-quote-modal');
  if (!overlay) return;

  var dialog = overlay.querySelector('.site-quote-dialog');
  var closeButton = overlay.querySelector('[data-close-quote]');
  var previousFocus = null;
  var previousOverflow = '';

  function closeContactDrawer() {
    var drawer = document.getElementById('contact-drawer');
    var drawerOverlay = document.querySelector('[data-contact-overlay]');
    if (drawer) {
      drawer.hidden = true;
      drawer.setAttribute('aria-hidden', 'true');
    }
    if (drawerOverlay) drawerOverlay.hidden = true;
    document.body.classList.remove('drawer-open');
  }

  function openQuote(trigger) {
    if (!overlay.hidden) return;
    closeContactDrawer();
    var mobileNav = document.getElementById('mobile-nav');
    var menuButton = document.querySelector('[data-menu-toggle]');
    if (mobileNav) mobileNav.hidden = true;
    if (menuButton) menuButton.setAttribute('aria-expanded', 'false');

    previousFocus = trigger || document.activeElement;
    previousOverflow = document.body.style.overflow;
    overlay.hidden = false;
    document.body.classList.add('site-quote-open');
    document.body.style.overflow = 'hidden';
    window.requestAnimationFrame(function () {
      overlay.classList.add('is-open');
      closeButton.focus();
    });
  }

  function closeQuote() {
    if (overlay.hidden) return;
    overlay.classList.remove('is-open');
    document.body.classList.remove('site-quote-open');
    document.body.style.overflow = previousOverflow;
    window.setTimeout(function () {
      overlay.hidden = true;
      if (previousFocus && previousFocus.isConnected && typeof previousFocus.focus === 'function') {
        previousFocus.focus();
      }
    }, 220);
  }

  document.addEventListener('click', function (event) {
    var trigger = event.target && event.target.closest
      ? event.target.closest('[data-open-quote]')
      : null;
    if (!trigger) return;
    event.preventDefault();
    openQuote(trigger);
  });

  closeButton.addEventListener('click', closeQuote);
  overlay.addEventListener('click', function (event) {
    if (event.target === overlay) closeQuote();
  });

  document.addEventListener('keydown', function (event) {
    if (overlay.hidden) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      closeQuote();
      return;
    }
    if (event.key === 'Tab') {
      var nodes = Array.prototype.slice.call(dialog.querySelectorAll(
        'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])'
      )).filter(function (node) {
        return !node.hidden && (node.offsetWidth || node.offsetHeight || node.getClientRects().length);
      });
      if (!nodes.length) return;
      var first = nodes[0];
      var last = nodes[nodes.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  });

  // Reopen the quote dialog after server-side validation/rate-limit errors.
  if (new URLSearchParams(window.location.search).has('form_error') &&
      window.location.pathname !== '/contacts/') {
    window.setTimeout(function () { openQuote(document.body); }, 80);
  }
})();
'''

contact_form_markup = r'''      <section class="site-contact-form-panel" id="contact-form" aria-labelledby="contact-form-title">
        <h2 id="contact-form-title">Отправить заявку</h2>
        <p>Заполните форму и приложите фотографии. Заявка поступит менеджерам PROM-SKUPKA.</p>
        <?php if (!empty($_GET['form_error'])): ?>
          <p class="site-form-error" role="alert">Не удалось отправить заявку. Проверьте заполнение полей и попробуйте ещё раз. Также можно связаться с нами по телефону.</p>
        <?php endif; ?>
        <form class="site-contact-form" action="<?= h(preview_url('send-mail.php')) ?>" method="post" enctype="multipart/form-data">
          <input type="hidden" name="form_type" value="contact">
          <input type="hidden" name="source_page" value="/contacts/">
          <div class="site-honeypot" aria-hidden="true">
            <label>Не заполняйте это поле<input type="text" name="company_website" value="" tabindex="-1" autocomplete="off"></label>
          </div>
          <div class="site-quote-grid">
            <label class="site-quote-field">Ваше имя
              <input type="text" name="name" autocomplete="name" minlength="2" maxlength="80" placeholder="Как к вам обращаться" required>
            </label>
            <label class="site-quote-field">Номер телефона
              <input type="tel" name="phone" autocomplete="tel" inputmode="tel" minlength="7" maxlength="24" placeholder="+7 (___) ___-__-__" required>
            </label>
            <label class="site-quote-field">Электронная почта
              <input type="email" name="email" autocomplete="email" maxlength="180" placeholder="name@example.com">
            </label>
            <label class="site-quote-field">Город
              <input type="text" name="city" maxlength="120" placeholder="Где находится оборудование">
            </label>
            <label class="site-quote-field">Оборудование и модель
              <input type="text" name="model" maxlength="180" placeholder="Производитель, тип и модель">
            </label>
            <label class="site-quote-field">Состояние
              <select name="condition">
                <option value="">Выберите состояние</option>
                <option value="Рабочее">Рабочее</option>
                <option value="Неисправное">Неисправное</option>
                <option value="Не подключено / неизвестно">Не подключено / неизвестно</option>
                <option value="Новое">Новое</option>
              </select>
            </label>
          </div>
          <label class="site-quote-field">Дополнительная информация
            <textarea name="message" rows="4" maxlength="5000" placeholder="Опишите оборудование, количество, комплектность и условия на объекте"></textarea>
          </label>
          <label class="site-quote-field site-quote-upload">Фотографии и документы
            <input type="file" name="attachments[]" accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf" multiple>
            <small>До 5 файлов JPG, PNG, WEBP или PDF. Общий размер — до 8 МБ.</small>
          </label>
          <label class="site-quote-consent">
            <input type="checkbox" name="consent" value="yes" required>
            <span>Соглашаюсь на обработку персональных данных в соответствии с <a href="<?= h(preview_url('privacy-policy/')) ?>" target="_blank" rel="noopener noreferrer">политикой обработки персональных данных</a>.</span>
          </label>
          <button class="site-quote-submit" type="submit"><span>Отправить заявку</span><span aria-hidden="true">→</span></button>
        </form>
      </section>'''

send_mail_php = r'''<?php
declare(strict_types=1);

require_once __DIR__ . '/app/bootstrap.php';

header('X-Content-Type-Options: nosniff');
header('Referrer-Policy: same-origin');
header('Cache-Control: no-store, private');

const PROM_MAIL_TO = 'alex_stroy2015@mail.ru';
const PROM_MAIL_BCC = '5954399@mail.ru';
const PROM_CANONICAL_DOMAIN = 'prom-skupka.ru';
const PROM_MAX_ATTACHMENTS = 5;
const PROM_MAX_TOTAL_UPLOAD = 8388608;

function prom_redirect(string $path, string $error = ''): never
{
    if (!preg_match('#^/[A-Za-z0-9/_-]*$#', $path) || str_contains($path, '..')) {
        $path = '/contacts/';
    }
    $location = $path;
    if ($error !== '') {
        $location .= (str_contains($location, '?') ? '&' : '?') . 'form_error=' . rawurlencode($error);
        $location .= $path === '/contacts/' ? '#contact-form' : '#site-quote-modal';
    }
    header('Location: ' . $location, true, 303);
    exit;
}

function prom_clean_text(mixed $value, int $maxLength): string
{
    if (!is_string($value)) {
        return '';
    }
    $value = str_replace(["\r", "\0"], '', strip_tags($value));
    $value = trim($value);
    if (function_exists('mb_substr')) {
        return mb_substr($value, 0, $maxLength, 'UTF-8');
    }
    return substr($value, 0, $maxLength * 4);
}

function prom_text_length(string $value): int
{
    if (function_exists('mb_strlen')) {
        return mb_strlen($value, 'UTF-8');
    }
    if (preg_match_all('/./us', $value, $matches) !== false) {
        return count($matches[0]);
    }
    return strlen($value);
}

function prom_email_header(string $value): string
{
    return '=?UTF-8?B?' . base64_encode($value) . '?=';
}

function prom_html(string $value): string
{
    return htmlspecialchars($value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'GET' && ($_GET['health'] ?? '') === '1') {
    header('Content-Type: application/json; charset=UTF-8');
    echo json_encode([
        'status' => 'ok',
        'mail_available' => function_exists('mail'),
        'sender_domain' => PROM_CANONICAL_DOMAIN,
        'database_used' => false,
    ], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    http_response_code(405);
    exit('Method Not Allowed');
}

// Accept submissions only from this site's own origin when the browser supplies Origin/Referer.
$allowedHosts = [PROM_CANONICAL_DOMAIN, 'www.' . PROM_CANONICAL_DOMAIN];
$origin = (string) ($_SERVER['HTTP_ORIGIN'] ?? '');
$referer = (string) ($_SERVER['HTTP_REFERER'] ?? '');
$checkUrl = $origin !== '' ? $origin : $referer;
if ($checkUrl !== '') {
    $requestHost = strtolower((string) parse_url($checkUrl, PHP_URL_HOST));
    if (!in_array($requestHost, $allowedHosts, true)) {
        http_response_code(403);
        exit('Forbidden');
    }
}

$returnPath = prom_clean_text($_POST['source_page'] ?? '/contacts/', 260);
if (!preg_match('#^/[A-Za-z0-9/_-]*$#', $returnPath) || str_contains($returnPath, '..')) {
    $returnPath = '/contacts/';
}

// Silent honeypot response: avoid notifying automated form fillers.
if (trim((string) ($_POST['company_website'] ?? '')) !== '') {
    prom_redirect('/thank-you/');
}

if (!function_exists('mail')) {
    prom_redirect($returnPath, 'delivery');
}

$name = prom_clean_text($_POST['name'] ?? '', 80);
$phone = prom_clean_text($_POST['phone'] ?? '', 24);
$email = trim((string) ($_POST['email'] ?? ''));
$city = prom_clean_text($_POST['city'] ?? '', 120);
$model = prom_clean_text($_POST['model'] ?? '', 180);
$condition = prom_clean_text($_POST['condition'] ?? '', 100);
$message = prom_clean_text($_POST['message'] ?? '', 5000);
$formType = prom_clean_text($_POST['form_type'] ?? 'equipment_quote', 40);
$consent = (string) ($_POST['consent'] ?? '');

if (!in_array($formType, ['contact', 'equipment_quote', 'callback'], true)) {
    $formType = 'equipment_quote';
}
$phoneDigits = preg_replace('/\D+/', '', $phone) ?? '';
if (prom_text_length($name) < 2 || prom_text_length($name) > 80 ||
    strlen($phoneDigits) < 7 || strlen($phoneDigits) > 15 || $consent !== 'yes') {
    prom_redirect($returnPath, 'validation');
}
if ($email !== '' && (strlen($email) > 180 || filter_var($email, FILTER_VALIDATE_EMAIL) === false)) {
    prom_redirect($returnPath, 'validation');
}

$attachments = [];
$totalUploadBytes = 0;
if (isset($_FILES['attachments']) && is_array($_FILES['attachments']['name'] ?? null)) {
    $fileCount = count($_FILES['attachments']['name']);
    if ($fileCount > PROM_MAX_ATTACHMENTS) {
        prom_redirect($returnPath, 'attachment');
    }
    $allowedTypes = [
        'jpg' => 'image/jpeg',
        'jpeg' => 'image/jpeg',
        'png' => 'image/png',
        'webp' => 'image/webp',
        'pdf' => 'application/pdf',
    ];
    $finfo = class_exists('finfo') ? new finfo(FILEINFO_MIME_TYPE) : null;
    if ($finfo === null && $fileCount > 0) {
        prom_redirect($returnPath, 'attachment');
    }
    for ($i = 0; $i < $fileCount; $i++) {
        $error = (int) ($_FILES['attachments']['error'][$i] ?? UPLOAD_ERR_NO_FILE);
        if ($error === UPLOAD_ERR_NO_FILE) {
            continue;
        }
        if ($error !== UPLOAD_ERR_OK) {
            prom_redirect($returnPath, 'attachment');
        }
        $tmp = (string) ($_FILES['attachments']['tmp_name'][$i] ?? '');
        $originalName = basename((string) ($_FILES['attachments']['name'][$i] ?? 'file'));
        $size = (int) ($_FILES['attachments']['size'][$i] ?? 0);
        $extension = strtolower(pathinfo($originalName, PATHINFO_EXTENSION));
        if ($tmp === '' || !is_uploaded_file($tmp) || $size < 1 ||
            !isset($allowedTypes[$extension]) || $size > PROM_MAX_TOTAL_UPLOAD) {
            prom_redirect($returnPath, 'attachment');
        }
        $mime = $finfo->file($tmp);
        if (!is_string($mime) || $mime !== $allowedTypes[$extension]) {
            prom_redirect($returnPath, 'attachment');
        }
        $totalUploadBytes += $size;
        if ($totalUploadBytes > PROM_MAX_TOTAL_UPLOAD) {
            prom_redirect($returnPath, 'attachment');
        }
        $contents = file_get_contents($tmp);
        if (!is_string($contents) || strlen($contents) !== $size) {
            prom_redirect($returnPath, 'attachment');
        }
        $safeName = preg_replace('/[^A-Za-z0-9._-]+/', '_', $originalName) ?: ('attachment.' . $extension);
        $attachments[] = ['name' => $safeName, 'mime' => $mime, 'content' => $contents];
    }
}

$subjectText = $formType === 'contact'
    ? 'Заявка со страницы контактов'
    : ($formType === 'callback' ? 'Запрос на обратный звонок' : 'Заявка на оценку оборудования');
$subject = prom_email_header($subjectText . ' — PROM-SKUPKA');

$fields = [
    'Тип заявки' => $subjectText,
    'Имя' => $name,
    'Телефон' => $phone,
    'Электронная почта' => $email !== '' ? $email : 'Не указана',
    'Город' => $city !== '' ? $city : 'Не указан',
    'Модель / оборудование' => $model !== '' ? $model : 'Не указано',
    'Состояние' => $condition !== '' ? $condition : 'Не указано',
    'Дополнительная информация' => $message !== '' ? $message : 'Не указана',
    'Страница отправки' => $returnPath,
    'Согласие на обработку персональных данных' => 'Получено',
];

$plain = "Новая заявка с сайта PROM-SKUPKA\r\n\r\n";
foreach ($fields as $label => $value) {
    $plain .= $label . ":\r\n" . $value . "\r\n\r\n";
}
if ($attachments) {
    $plain .= "Вложения:\r\n";
    foreach ($attachments as $file) {
        $plain .= "- " . $file['name'] . "\r\n";
    }
}

$rows = '';
foreach ($fields as $label => $value) {
    $rows .= '<tr>'
        . '<td style="padding:11px 14px;border-bottom:1px solid #e4eef5;color:#58738a;font-size:13px;width:34%;vertical-align:top;">' . prom_html($label) . '</td>'
        . '<td style="padding:11px 14px;border-bottom:1px solid #e4eef5;color:#123b60;font-size:14px;white-space:pre-wrap;vertical-align:top;">' . nl2br(prom_html($value)) . '</td>'
        . '</tr>';
}
$fileList = '';
if ($attachments) {
    $fileNames = array_map(static fn(array $f): string => prom_html($f['name']), $attachments);
    $fileList = '<p style="margin:18px 0 0;color:#58738a;font-size:12px;">Прикреплённые файлы: ' . implode(', ', $fileNames) . '</p>';
}
$html = '<!doctype html><html lang="ru"><head><meta charset="UTF-8"></head>'
    . '<body style="margin:0;padding:24px;background:#edf7fd;font-family:Arial,Helvetica,sans-serif;color:#123b60;">'
    . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:680px;margin:0 auto;border-collapse:separate;border-spacing:0;">'
    . '<tr><td style="padding:25px 30px;background:#073b70;border-radius:18px 18px 0 0;">'
    . '<div style="font-size:20px;line-height:1.2;font-weight:800;letter-spacing:.4px;color:#fff;">PROM-SKUPKA</div>'
    . '<div style="margin-top:6px;font-size:10px;letter-spacing:1.5px;font-weight:700;color:#b9e5f7;">ПРОМЫШЛЕННОЕ ХОЛОДИЛЬНОЕ ОБОРУДОВАНИЕ</div>'
    . '</td></tr>'
    . '<tr><td style="padding:30px;background:#fff;border-left:1px solid #cfe5f3;border-right:1px solid #cfe5f3;">'
    . '<div style="display:inline-block;padding:6px 11px;border-radius:20px;background:#fff2df;color:#b96705;font-size:10px;font-weight:800;letter-spacing:1px;">НОВАЯ ЗАЯВКА</div>'
    . '<h1 style="margin:15px 0 8px;color:#052d56;font-size:25px;line-height:1.2;">' . prom_html($subjectText) . '</h1>'
    . '<p style="margin:0 0 20px;color:#58738a;font-size:13px;line-height:1.6;">Данные, отправленные через форму сайта prom-skupka.ru.</p>'
    . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;border:1px solid #e4eef5;">'
    . $rows . '</table>' . $fileList
    . '</td></tr>'
    . '<tr><td style="padding:18px 30px;background:#f5fafe;border:1px solid #cfe5f3;border-top:0;border-radius:0 0 18px 18px;color:#7290a5;font-size:11px;line-height:1.6;">'
    . 'PROM-SKUPKA · <a href="https://prom-skupka.ru/" style="color:#087fc3;text-decoration:none;">prom-skupka.ru</a><br>'
    . 'Это автоматическое уведомление о заявке с сайта.'
    . '</td></tr></table></body></html>';

$sender = 'admin@' . PROM_CANONICAL_DOMAIN;
$replyTo = $email !== '' ? $email : PROM_MAIL_TO;
$boundaryMixed = '=_PROM_' . bin2hex(random_bytes(16));
$boundaryAlt = '=_ALT_' . bin2hex(random_bytes(16));

$mimeBody = '--' . $boundaryMixed . "\r\n";
$mimeBody .= 'Content-Type: multipart/alternative; boundary="' . $boundaryAlt . '"' . "\r\n\r\n";
$mimeBody .= '--' . $boundaryAlt . "\r\n";
$mimeBody .= "Content-Type: text/plain; charset=UTF-8\r\n";
$mimeBody .= "Content-Transfer-Encoding: base64\r\n\r\n";
$mimeBody .= chunk_split(base64_encode($plain)) . "\r\n";
$mimeBody .= '--' . $boundaryAlt . "\r\n";
$mimeBody .= "Content-Type: text/html; charset=UTF-8\r\n";
$mimeBody .= "Content-Transfer-Encoding: base64\r\n\r\n";
$mimeBody .= chunk_split(base64_encode($html)) . "\r\n";
$mimeBody .= '--' . $boundaryAlt . "--\r\n";
foreach ($attachments as $file) {
    $mimeBody .= '--' . $boundaryMixed . "\r\n";
    $mimeBody .= 'Content-Type: ' . $file['mime'] . '; name="' . $file['name'] . '"' . "\r\n";
    $mimeBody .= "Content-Transfer-Encoding: base64\r\n";
    $mimeBody .= 'Content-Disposition: attachment; filename="' . $file['name'] . '"' . "\r\n\r\n";
    $mimeBody .= chunk_split(base64_encode($file['content'])) . "\r\n";
}
$mimeBody .= '--' . $boundaryMixed . "--\r\n";

$headers = [
    'From: ' . prom_email_header('PROM-SKUPKA') . ' <' . $sender . '>',
    'Reply-To: ' . $replyTo,
    'Bcc: ' . PROM_MAIL_BCC,
    'MIME-Version: 1.0',
    'Content-Type: multipart/mixed; boundary="' . $boundaryMixed . '"',
    'X-Mailer: PROM-SKUPKA PHP Mailer',
];

$ip = (string) ($_SERVER['REMOTE_ADDR'] ?? 'unknown');
$ratePath = rtrim(sys_get_temp_dir(), DIRECTORY_SEPARATOR) . DIRECTORY_SEPARATOR
    . 'prom-skupka-mail-' . hash('sha256', $ip . '|prom-skupka.ru|rate-v1') . '.txt';
$rateHandle = @fopen($ratePath, 'c+');
if ($rateHandle !== false) {
    @flock($rateHandle, LOCK_EX);
    rewind($rateHandle);
    $lastSent = (int) trim((string) stream_get_contents($rateHandle));
    if ($lastSent > 0 && (time() - $lastSent) < 30) {
        @flock($rateHandle, LOCK_UN);
        fclose($rateHandle);
        prom_redirect($returnPath, 'rate');
    }
}

$sent = @mail(PROM_MAIL_TO, $subject, $mimeBody, implode("\r\n", $headers), '-f' . $sender);
if ($rateHandle !== false) {
    if ($sent) {
        ftruncate($rateHandle, 0);
        rewind($rateHandle);
        fwrite($rateHandle, (string) time());
        fflush($rateHandle);
    }
    @flock($rateHandle, LOCK_UN);
    fclose($rateHandle);
}
if (!$sent) {
    prom_redirect($returnPath, 'delivery');
}
prom_redirect('/thank-you/');
'''

thank_you_php = r'''<?php
require_once dirname(__DIR__) . '/app/bootstrap.php';
$pageTitle = 'Спасибо за обращение';
$fullPageTitle = 'Заявка отправлена — PROM-SKUPKA';
$pageDescription = 'Спасибо за обращение в PROM-SKUPKA. Ваша заявка принята к обработке.';
$canonicalUrl = 'https://prom-skupka.ru/thank-you/';
$activePage = 'contacts';
$extraStylesheet = 'assets/css/homepage-legacy.css';
require APP_ROOT . '/views/header.php';
?>
<section class="page-hero">
  <div class="container">
    <nav class="breadcrumbs" aria-label="Хлебные крошки">
      <a href="<?= h(preview_url()) ?>">Главная</a>
      <span aria-hidden="true">/</span>
      <span>Спасибо за обращение</span>
    </nav>
    <span class="eyebrow">PROM-SKUPKA · ЗАЯВКА ПРИНЯТА</span>
    <h1>Спасибо! Ваша заявка отправлена</h1>
    <p class="hero-lead">Сообщение передано почтовой системе сайта. Мы свяжемся с вами по указанному телефону или электронной почте.</p>
    <div class="hero-actions">
      <a class="button button-primary" href="<?= h(preview_url()) ?>">Вернуться на главную</a>
      <a class="button button-secondary" href="<?= h(preview_url('contacts/')) ?>">Контакты</a>
    </div>
  </div>
</section>
<section class="section">
  <div class="container content-narrow">
    <div class="notice-panel">
      <strong>Что дальше?</strong>
      <p>Сохраните телефон для связи. При необходимости подготовьте фотографии оборудования, модель и информацию о его состоянии.</p>
    </div>
  </div>
</section>
<div id="legacy-home-content">
  <?php require APP_ROOT . '/views/partials/service-area.php'; ?>
</div>
<?php require APP_ROOT . '/views/footer.php'; ?>
'''

try:
    # 1. Read-only preflight and capability checks.
    handler = api.handler_capabilities()
    if not api.ping():
        raise RuntimeError("Site Files API preflight failed.")
    capabilities = api.capabilities(refresh=True)
    features = capabilities.get("features", {}) if isinstance(capabilities, dict) else {}
    if not isinstance(features, dict) or features.get("resumable_upload") is not True:
        raise RuntimeError("Site Handler does not provide verified resumable_upload support.")
    database = {"configured": features.get("database") is True, "checked": False, "connected": None}
    if database["configured"]:
        db = api.db_ping()
        database.update({"checked": True, "connected": db.get("connected") is True})

    # 2. Capture exact current files and enforce the audited source baseline.
    for path in TARGETS:
        raw = api.read_bytes(path)
        digest = sha(raw)
        if path in EXPECTED and digest != EXPECTED[path]:
            raise RuntimeError("Live source changed since audit; refusing to overwrite: " + path)
        if live_sha(path) != digest:
            raise RuntimeError("Source checksum changed during read: " + path)
        existing[path] = raw
        original_hashes[path] = digest

    site_config = read_text("app/config/site.php")
    pages_source = read_text("app/config/pages.php")
    content_page = read_text("app/views/content-page.php")
    footer = read_text("app/views/footer.php")
    homepage = read_text("app/views/homepage-legacy-content.php")
    homepage_scripts = read_text("app/views/homepage-legacy-scripts.php")
    city_page = read_text("app/views/city-page.php")
    service_area = read_text("app/views/partials/service-area.php")
    site_css = read_text("assets/css/site.css")
    static_html = read_text("index.html")

    # 3. Inspect root and destination directories. No blind overwrite of new targets.
    root_items = api.list_dir("", limit=1000).get("items", [])
    root_names = {str(x.get("name")) for x in root_items if isinstance(x, dict)}
    if "send-mail.php" in root_names:
        raise RuntimeError("A mail endpoint already exists; refusing to overwrite.")
    # A previous fully rolled-back attempt may leave an empty thank-you directory.
    if "thank-you" in root_names:
        thank_you_items = api.list_dir("thank-you", limit=100).get("items", [])
        thank_you_names = {
            str(x.get("name")) for x in thank_you_items if isinstance(x, dict)
        }
        if thank_you_names:
            raise RuntimeError("A thank-you route already contains files; refusing to overwrite.")
    partial_items = api.list_dir("app/views/partials", limit=500).get("items", [])
    partial_names = {str(x.get("name")) for x in partial_items if isinstance(x, dict)}
    if "quote-modal.php" in partial_names:
        raise RuntimeError("The shared quote modal partial already exists.")
    js_items = api.list_dir("assets/js", limit=200).get("items", [])
    js_names = {str(x.get("name")) for x in js_items if isinstance(x, dict)}
    if "mail-forms.js" in js_names:
        raise RuntimeError("assets/js/mail-forms.js already exists.")
    route_items = api.list_dir("contacts", limit=100)
    if not any(str(x.get("name")) == "index.php" for x in route_items.get("items", []) if isinstance(x, dict)):
        raise RuntimeError("Could not verify the current /contacts/ route entrypoint.")

    # 4. Set one primary contact mailbox in the shared site configuration.
    email_pattern = re.compile(r"(['\"]email['\"]\s*=>\s*['\"])([^'\"]+)(['\"])", re.I)
    site_config_new, email_count = email_pattern.subn(
        lambda m: m.group(1) + "alex_stroy2015@mail.ru" + m.group(3), site_config
    )
    if email_count != 1:
        raise RuntimeError("Expected exactly one site email setting; found " + str(email_count))
    if "zakaz@promskupka.ru" in site_config_new:
        raise RuntimeError("The old email remains in app/config/site.php.")

    # 5. Update the contacts-page data and remove the old placeholder notice.
    pages_source_new = put_once(
        pages_source,
        "'text' => 'zakaz@promskupka.ru'",
        "'text' => 'alex_stroy2015@mail.ru'",
        "old contacts email value",
    )
    old_notice = "'notice' => 'Интерактивная форма отправки заявок будет подключена отдельным этапом после согласования способа приёма и хранения обращений. Сейчас доступны прямые контакты.',"
    pages_source_new = put_once(pages_source_new, old_notice, "'notice' => '',", "old contact form placeholder notice")

    # 6. Add the real /contacts/ form. Every form posts to the same send-mail.php endpoint.
    old_contact_details = """      <div class="contact-details">
        <a href="tel:<?= h($siteConfig['phone_link']) ?>"><span>Телефон</span><strong><?= h($siteConfig['phone_display']) ?></strong></a>
        <a href="mailto:<?= h($siteConfig['email']) ?>"><span>Электронная почта</span><strong><?= h($siteConfig['email']) ?></strong></a>
        <a href="<?= h($siteConfig['whatsapp_url']) ?>" target="_blank" rel="noopener noreferrer"><span>Мессенджер</span><strong>WhatsApp</strong></a>
      </div>"""
    content_page_new = put_once(
        content_page,
        old_contact_details,
        old_contact_details + "\n" + contact_form_markup,
        "contacts contact-details block",
    )

    # 7. Move the quote dialog out of the homepage into a shared partial included on every page.
    modal_start_marker = '<div class="lead-modal-overlay" id="lead-modal-overlay"'
    if homepage.count(modal_start_marker) != 1:
        raise RuntimeError("Could not locate the one existing homepage lead modal.")
    modal_start = homepage.index(modal_start_marker)
    modal_close = homepage.find("</section>\n</div>", modal_start)
    if modal_close < 0:
        raise RuntimeError("Could not locate the complete closing boundary of the old homepage modal.")
    modal_end = modal_close + len("</section>\n</div>")
    homepage_new, banner_cta_count = replace_mailto_cta(homepage, "homepage banner CTA")
    if banner_cta_count < 1:
        raise RuntimeError("Could not locate any legacy mailto CTA to replace; found " + str(banner_cta_count))
    # Recalculate offsets after mailbox/CTA replacements: replacing addresses changes source length.
    modal_start_new = homepage_new.find(modal_start_marker)
    if modal_start_new < 0:
        raise RuntimeError("Could not relocate the legacy modal after the mailto cleanup.")
    modal_close_new = homepage_new.find("</section>\n</div>", modal_start_new)
    if modal_close_new < 0:
        raise RuntimeError("Could not relocate the legacy modal closing boundary after the mailto cleanup.")
    modal_end_new = modal_close_new + len("</section>\n</div>")
    homepage_new = homepage_new[:modal_start_new] + homepage_new[modal_end_new:]
    if "lead-modal-overlay" in homepage_new or "zakaz@promskupka.ru" in homepage_new:
        raise RuntimeError("The old mailto modal remains in homepage source.")

    # Remove the old homepage-only modal script, which constructed a mailto URL.
    marker = "var overlay=document.getElementById('lead-modal-overlay');"
    if homepage_scripts.count(marker) != 1:
        raise RuntimeError("Could not identify the old homepage mailto form script.")
    script_pos = homepage_scripts.index(marker)
    script_start = homepage_scripts.rfind("<script", 0, script_pos)
    script_end_pos = homepage_scripts.find("</script>", script_pos)
    if script_start < 0 or script_end_pos < 0:
        raise RuntimeError("Could not isolate the old modal JavaScript block.")
    script_end = script_end_pos + len("</script>")
    old_script_block = homepage_scripts[script_start:script_end]
    if "mailto:" not in old_script_block or "lead-modal-form" not in old_script_block:
        raise RuntimeError("The script block is not the expected old mailto modal handler.")
    homepage_scripts_new = homepage_scripts[:script_start] + homepage_scripts[script_end:]
    if "mailto:zakaz@promskupka.ru" in homepage_scripts_new:
        raise RuntimeError("An old homepage mailto handler remains after refactoring.")

    # 8. City pages and service-area CTA now open the shared modal instead of a mail app.
    city_email_start = city_page.find("$cityEmailSubject =")
    city_email_end_marker = "$cityEmailHref = 'mailto:' . $siteConfig['email']\n    . '?subject=' . $cityEmailSubject . '&body=' . $cityEmailBody;\n"
    if city_email_start < 0 or city_page.count(city_email_end_marker) != 1:
        raise RuntimeError("Could not safely remove the city-specific mailto builder.")
    city_email_end = city_page.index(city_email_end_marker, city_email_start) + len(city_email_end_marker)
    city_page_new = city_page[:city_email_start] + city_page[city_email_end:]
    city_cta_old = 'href="<?= h($cityEmailHref) ?>"'
    if city_page_new.count(city_cta_old) != 2:
        raise RuntimeError("Expected two city assessment CTAs; found " + str(city_page_new.count(city_cta_old)))
    city_page_new = city_page_new.replace(
        city_cta_old,
        'href="#site-quote-modal" data-open-quote',
    )

    # Remove the mailto data builder from the shared service-area component.
    area_php_end = service_area.find("?>")
    if not service_area.startswith("<?php") or area_php_end < 0:
        raise RuntimeError("The shared service-area partial does not have the expected PHP header.")
    area_php_header = service_area[:area_php_end + 2]
    if "$areaMailHref" not in area_php_header or "$areaSubject" not in area_php_header:
        raise RuntimeError("The service-area mailto builder was not found in its PHP header.")
    service_area_new = service_area[area_php_end + 2:]
    area_cta_old = 'class="area-bottom-button" href="<?= h($areaMailHref) ?>"'
    service_area_new = put_once(
        service_area_new,
        area_cta_old,
        'class="area-bottom-button" href="#site-quote-modal" data-open-quote',
        "service-area assessment button",
    )

    # 9. Shared footer includes the global modal and global JS on all routes.
    quote_include = "<?php require APP_ROOT . '/views/partials/quote-modal.php'; ?>\n"
    site_script_tag = '<script src="<?= h(preview_url(\'assets/js/site.js\')) ?>" defer></script>'
    if footer.count(site_script_tag) != 1:
        raise RuntimeError("Could not find the shared footer site.js include exactly once.")
    footer_new = footer.replace(
        site_script_tag,
        quote_include + site_script_tag + "\n<script src=\"<?= h(preview_url('assets/js/mail-forms.js')) ?>\" defer></script>",
        1,
    )
    drawer_mail_anchor = '  <a class="button button-primary drawer-button" href="<?= h($siteConfig[\'whatsapp_url\']) ?>"'
    if footer_new.count(drawer_mail_anchor) != 1:
        raise RuntimeError("Could not locate the drawer WhatsApp action.")
    footer_new = footer_new.replace(
        drawer_mail_anchor,
        '  <button class="button button-primary drawer-button" type="button" data-open-quote>Оценить оборудование</button>\n' + drawer_mail_anchor,
        1,
    )

    # 10. Add global modal styles to site.css (all non-homepage pages load this file too).
    css_sentinel = "/* Central mail forms and equipment quote modal */"
    if css_sentinel in site_css:
        raise RuntimeError("Mail form CSS is already present; refusing to append a second copy.")
    site_css_new = site_css.rstrip() + "\n\n" + quote_modal_css.strip() + "\n"

    # 11. Keep the directly addressable legacy /index.html copy consistent.
    static_new = static_html.replace("zakaz@promskupka.ru", "alex_stroy2015@mail.ru")
    static_new, static_cta_count = re.subn(
        r'href="mailto:alex_stroy2015@mail\.ru\?[^"]*"',
        'href="#lead-modal-overlay"',
        static_new,
    )
    if static_cta_count < 3:
        raise RuntimeError("The legacy static homepage did not contain the expected legacy mailto CTAs.")
    old_form_open = '<form class="lead-modal-form" id="lead-modal-form">'
    new_form_open = '<form class="lead-modal-form" id="lead-modal-form" action="/send-mail.php" method="post" enctype="multipart/form-data">'
    static_new = put_once(static_new, old_form_open, new_form_open, "legacy static homepage quote form")
    hidden_static_fields = (
        '<input type="hidden" name="form_type" value="equipment_quote">'
        '<input type="hidden" name="source_page" value="/">'
        '<div class="site-honeypot" aria-hidden="true"><label>Не заполняйте это поле<input type="text" name="company_website" value="" tabindex="-1" autocomplete="off"></label></div>'
    )
    form_insert_anchor = new_form_open
    static_new = static_new.replace(form_insert_anchor, form_insert_anchor + hidden_static_fields, 1)

    static_mailto_marker = "window.location.href=url;"
    if static_new.count(static_mailto_marker) != 1:
        raise RuntimeError("Could not find the static homepage's old mailto submit handler.")
    static_script_pos = static_new.index(static_mailto_marker)
    static_form_listener = static_new.rfind("form.addEventListener('submit',function(event){", 0, static_script_pos)
    static_listener_end = static_new.find("\n  });", static_script_pos)
    if static_form_listener < 0 or static_listener_end < 0:
        raise RuntimeError("Could not safely isolate the static homepage mailto submit handler.")
    # Keep the existing modal open/close code; remove only its mailto submit interception so the
    # native multipart form posts to /send-mail.php.
    static_new = static_new[:static_form_listener] + static_new[static_listener_end + len("\n  });"):]
    static_new = static_new.replace(
        "После нажатия откроется почтовое приложение с подготовленной заявкой для alex_stroy2015@mail.ru.",
        "Заявка будет отправлена менеджерам PROM-SKUPKA. После отправки откроется страница подтверждения.",
    )
    if "zakaz@promskupka.ru" in static_new or "mailto:zakaz@" in static_new or "window.location.href=url" in static_new:
        raise RuntimeError("The legacy static homepage still contains the old email flow.")

    # 12. Generate the one server-side Mail PHP endpoint.
    new_files = {
        "send-mail.php": send_mail_php.encode("utf-8"),
        "app/views/partials/quote-modal.php": quote_modal_php.encode("utf-8"),
        "assets/js/mail-forms.js": mail_forms_js.encode("utf-8"),
        "thank-you/index.php": thank_you_php.encode("utf-8"),
    }
    proposed = {
        "app/config/site.php": site_config_new.encode("utf-8"),
        "app/config/pages.php": pages_source_new.encode("utf-8"),
        "app/views/content-page.php": content_page_new.encode("utf-8"),
        "app/views/footer.php": footer_new.encode("utf-8"),
        "app/views/homepage-legacy-content.php": homepage_new.encode("utf-8"),
        "app/views/homepage-legacy-scripts.php": homepage_scripts_new.encode("utf-8"),
        "app/views/city-page.php": city_page_new.encode("utf-8"),
        "app/views/partials/service-area.php": service_area_new.encode("utf-8"),
        "assets/css/site.css": site_css_new.encode("utf-8"),
        "index.html": static_new.encode("utf-8"),
    }

    # Validate that the obsolete address is absent from every changed source file.
    for path, data in proposed.items():
        content = data.decode("utf-8", "strict")
        if "zakaz@promskupka.ru" in content:
            raise RuntimeError("Old mailbox remains in proposed source: " + path)
    for path, data in new_files.items():
        content = data.decode("utf-8", "strict")
        if "zakaz@promskupka.ru" in content:
            raise RuntimeError("Old mailbox accidentally entered new file: " + path)

    # 13. Save and verify exact backups before any live file is changed.
    backup_originals()

    # 14. Guarded in-place updates; create-only writes for new files.
    for path in TARGETS:
        new_bytes = proposed[path]
        old_bytes = existing[path]
        before = original_hashes[path]
        new_digest = sha(new_bytes)
        result = api.upload_file(
            path,
            io.BytesIO(new_bytes),
            overwrite=True,
            expected_target_sha256=before,
            create_parents=False,
        )
        current = live_sha(path)
        if current == new_digest:
            updated[path] = {
                "original_bytes": old_bytes,
                "original_sha256": before,
                "new_sha256": new_digest,
            }
        if result.get("committed") is False or current != new_digest:
            raise RuntimeError("Guarded update did not verify: " + path)

    for path, data in new_files.items():
        result = api.upload_file(path, io.BytesIO(data), overwrite=False, create_parents=True)
        digest = sha(data)
        if live_sha(path) != digest or result.get("committed") is False:
            raise RuntimeError("Create-only file did not verify: " + path)
        created[path] = digest
    if live_sha("send-mail.php") != sha(new_files["send-mail.php"]):
        raise RuntimeError("send-mail.php checksum verification failed.")

    # 15. Browser QA: real pages, email, one global modal, the new contact form and thank-you page.
    existing_routes = [
        "/", "/about/", "/equipment/", "/equipment/compressors/",
        "/equipment/evaporators/", "/equipment/condensers/",
        "/equipment/refrigeration/", "/services/", "/prices/", "/gallery/",
        "/geography/", "/contacts/", "/privacy-policy/",
        "/personal-data-consent/", "/site-owner-info/",
    ]
    qa = {
        "routes": [],
        "city_routes": [],
        "mobile": [],
        "mail_health": {},
        "modal": {},
    }
    with sync_playwright() as p:
        chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"
        if not chrome.is_file():
            chrome = Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
        if not chrome.is_file():
            raise RuntimeError("Google Chrome is unavailable for final browser verification.")
        browser = p.chromium.launch(executable_path=str(chrome), headless=True)
        page = browser.new_page(viewport={"width": 1365, "height": 900})

        # Probe the endpoint without sending email or changing any data.
        health = page.request.get(BASE_URL + "/send-mail.php?health=1", timeout=30000)
        if health.status != 200:
            raise RuntimeError("The new PHP mail endpoint health check did not return HTTP 200.")
        health_json = health.json()
        if health_json.get("status") != "ok":
            raise RuntimeError("The PHP mail endpoint health response is invalid.")
        qa["mail_health"] = health_json

        method_check = page.request.get(BASE_URL + "/send-mail.php", timeout=30000)
        if method_check.status != 405:
            raise RuntimeError("The PHP mail endpoint must reject GET submissions with HTTP 405.")

        thank_you = page.goto(BASE_URL + "/thank-you/", wait_until="domcontentloaded", timeout=45000)
        if thank_you is None or thank_you.status != 200:
            raise RuntimeError("The new thank-you page failed HTTP 200.")
        if page.locator("h1").count() != 1 or "Спасибо" not in page.locator("h1").inner_text():
            raise RuntimeError("The thank-you page does not display its confirmation heading.")

        for route in existing_routes:
            response = page.goto(BASE_URL + route, wait_until="domcontentloaded", timeout=35000)
            if response is None or response.status != 200:
                raise RuntimeError("Existing route failed HTTP 200 after mail-form deployment: " + route)
            state = page.evaluate("""() => ({
                title:document.title,
                quoteModalCount:document.querySelectorAll('#site-quote-modal').length,
                quoteFormCount:document.querySelectorAll('#site-quote-modal form[action*="send-mail.php"]').length,
                serviceAreaCount:document.querySelectorAll('.service-area').length,
                cityLinks:document.querySelectorAll('.service-area .area-city-link').length,
                oldMailboxVisible:document.body.innerText.includes('zakaz@promskupka.ru'),
                oldMailtoVisible:!!document.querySelector('a[href^="mailto:zakaz@promskupka.ru"]')
            })""")
            if state["quoteModalCount"] != 1 or state["quoteFormCount"] != 1:
                raise RuntimeError("The shared quote modal/form is missing or duplicated on " + route)
            if state["oldMailboxVisible"] or state["oldMailtoVisible"]:
                raise RuntimeError("The old mailbox is visible on " + route)
            if state["serviceAreaCount"] != 1 or state["cityLinks"] != 76:
                raise RuntimeError("The shared service-area block was changed unexpectedly on " + route)
            if route == "/contacts/":
                if page.locator(".site-contact-form[action*='send-mail.php']").count() != 1:
                    raise RuntimeError("The /contacts/ page form is missing.")
                if "alex_stroy2015@mail.ru" not in page.locator("body").inner_text():
                    raise RuntimeError("The primary mailbox is not displayed on /contacts/.")
            qa["routes"].append({"path": route, "http": response.status, **state})

        # The city template must open the same global modal and no longer contain mailto CTAs.
        for route in ["/balashiha/", "/himki/", "/naro-fominsk/"]:
            response = page.goto(BASE_URL + route, wait_until="domcontentloaded", timeout=35000)
            if response is None or response.status != 200:
                raise RuntimeError("City page failed HTTP 200: " + route)
            if page.locator(".city-page-hero [data-open-quote], .city-page-cta [data-open-quote]").count() < 1:
                raise RuntimeError("City assessment CTA does not open the shared quote modal: " + route)
            if page.locator(".city-page-hero a[href^='mailto:'], .city-page-cta a[href^='mailto:']").count() != 0:
                raise RuntimeError("A city assessment CTA still uses mailto: " + route)
            qa["city_routes"].append({"path": route, "http": response.status, "quote_ctas": page.locator("[data-open-quote]").count()})

        # Verify the specified area-bottom-button opens the modal and the form posts to send-mail.php.
        response = page.goto(BASE_URL + "/balashiha/", wait_until="domcontentloaded", timeout=35000)
        if response is None or response.status != 200:
            raise RuntimeError("Could not load a city page for modal interaction testing.")
        area_button = page.locator(".area-bottom-button").first
        if area_button.count() != 1:
            raise RuntimeError("Could not find the shared .area-bottom-button.")
        area_button.click()
        page.locator("#site-quote-modal.is-open").wait_for(state="visible", timeout=5000)
        modal_state = page.evaluate("""() => ({
            visible:!document.querySelector('#site-quote-modal').hidden,
            formAction:document.querySelector('#site-quote-modal form')?.getAttribute('action'),
            fileInput:!!document.querySelector('#site-quote-modal input[type=file][name="attachments[]"]'),
            city:document.querySelector('#site-quote-modal input[name="city"]')?.value
        })""")
        if not modal_state["visible"] or "send-mail.php" not in (modal_state["formAction"] or "") or not modal_state["fileInput"]:
            raise RuntimeError("The area-bottom-button did not open a working assessment modal.")
        qa["modal"] = modal_state
        page.locator("[data-close-quote]").click()

        # Mobile contact and quote form layout must have no horizontal overflow.
        mobile = browser.new_page(viewport={"width": 390, "height": 844})
        for route in ["/contacts/", "/services/", "/balashiha/", "/thank-you/"]:
            response = mobile.goto(BASE_URL + route, wait_until="domcontentloaded", timeout=35000)
            if response is None or response.status != 200:
                raise RuntimeError("Mobile route failed HTTP 200: " + route)
            state = mobile.evaluate("""() => ({
                width:innerWidth,
                scrollWidth:document.documentElement.scrollWidth,
                quoteModal:document.querySelectorAll('#site-quote-modal').length,
                contactForm:document.querySelectorAll('.site-contact-form').length
            })""")
            if state["scrollWidth"] > state["width"] or state["quoteModal"] != 1:
                raise RuntimeError("Mobile mail-form layout check failed on " + route)
            qa["mobile"].append({"path": route, "http": response.status, **state})
        mobile.close()
        browser.close()

    # Final source and protected-scope integrity checks.
    for path, data in proposed.items():
        if live_sha(path) != sha(data):
            raise RuntimeError("Final source checksum mismatch: " + path)
    for path, data in new_files.items():
        if live_sha(path) != sha(data):
            raise RuntimeError("Final new-file checksum mismatch: " + path)
    if live_sha(".htaccess") != "83182e2c69d8e9c8cb6fad08be5890461d894a4b16fd25c597f5f4adde38a8c1":
        raise RuntimeError("Root .htaccess changed unexpectedly.")
    # Re-read the actual live bytes after deployment; read_text() intentionally refers
    # to the pre-deployment snapshots used for backups and must not be used here.
    live_site_config = api.read_bytes("app/config/site.php").decode("utf-8-sig", "strict")
    live_pages_config = api.read_bytes("app/config/pages.php").decode("utf-8-sig", "strict")
    live_static_home = api.read_bytes("index.html").decode("utf-8-sig", "strict")
    if any("zakaz@promskupka.ru" in content for content in [live_site_config, live_pages_config, live_static_home]):
        raise RuntimeError("The old mailbox remains in active site configuration or the legacy homepage.")

    nested = handler.get("capabilities", {}) if isinstance(handler, dict) else {}
    hmeta = nested.get("handler", {}) if isinstance(nested, dict) else {}
    report = {
        "status": "central_php_mailer_and_forms_deployed",
        "site": BASE_URL + "/",
        "handler_version": hmeta.get("version") if isinstance(hmeta, dict) else None,
        "mail_to_primary": "alex_stroy2015@mail.ru",
        "mail_bcc_secondary": "5954399@mail.ru",
        "mail_from": "admin@" + "prom-skupka.ru",
        "mail_transport": "PHP mail()",
        "mail_available": qa["mail_health"].get("mail_available") is True,
        "mail_test_message_sent": False,
        "database_modified": False,
        "database": database,
        "single_mail_endpoint": "/send-mail.php",
        "thank_you_page": "/thank-you/",
        "contacts_form": "/contacts/#contact-form",
        "global_quote_modal": "app/views/partials/quote-modal.php",
        "shared_mail_handler": "send-mail.php",
        "attachments": {"max_files": 5, "max_total_bytes": 8388608, "mime_types": ["image/jpeg", "image/png", "image/webp", "application/pdf"]},
        "routes_checked": qa["routes"],
        "city_routes_checked": qa["city_routes"],
        "mobile_checks": qa["mobile"],
        "modal_interaction": qa["modal"],
        "source_hashes": {path: {"before": original_hashes[path], "after": sha(proposed[path])} for path in proposed},
        "new_files": {path: sha(data) for path, data in new_files.items()},
        "backups": backup_paths,
        "old_mailbox_absent_from_active_contact_sources": True,
        "site_handler_reachable": True,
        "site_files_modified": True,
        "config_directory_modified": False,
        "credentials_emitted": False,
        "rollback_performed": False,
    }
    (ARTIFACTS / "central-mail-forms-deployment-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CENTRAL_PHP_MAILER_AND_FORMS=SUCCESS")
    print(json.dumps(report, ensure_ascii=False, indent=2))

except Exception as exc:
    rollback = {
        "attempted": False,
        "restored_existing_files": [],
        "deleted_new_files": [],
        "removed_directories": [],
        "errors": [],
    }
    for path, state in reversed(list(updated.items())):
        try:
            current = live_sha(path)
            if current == state["new_sha256"]:
                restored = api.upload_file(
                    path, io.BytesIO(state["original_bytes"]),
                    overwrite=True, expected_target_sha256=state["new_sha256"],
                    create_parents=False,
                )
                if restored.get("committed") is False or live_sha(path) != state["original_sha256"]:
                    raise RuntimeError("restored checksum did not verify")
                rollback["restored_existing_files"].append(path)
            elif current == state["original_sha256"]:
                rollback["restored_existing_files"].append(path + " (already original)")
            else:
                rollback["errors"].append(path + ": live checksum differs; not overwritten")
        except Exception as restore_exc:
            rollback["errors"].append(path + ": " + type(restore_exc).__name__ + ": " + str(restore_exc)[:300])
    for path, digest in reversed(list(created.items())):
        try:
            if live_sha(path) == digest:
                api.delete(path)
                rollback["deleted_new_files"].append(path)
            else:
                rollback["errors"].append(path + ": new file checksum differs; not deleted")
        except SiteFileNotFoundError:
            pass
        except Exception as delete_exc:
            rollback["errors"].append(path + ": " + type(delete_exc).__name__ + ": " + str(delete_exc)[:300])
    for path in reversed(created_dirs):
        try:
            children = api.list_dir(path, limit=50).get("items", [])
            if not children:
                api.rmdir(path)
                rollback["removed_directories"].append(path)
        except Exception as dir_exc:
            rollback["errors"].append(path + ": " + type(dir_exc).__name__ + ": " + str(dir_exc)[:250])
    rollback["attempted"] = bool(updated or created)
    failure = {
        "status": "failed_rolled_back" if not rollback["errors"] else "failed_rollback_incomplete",
        "error_type": type(exc).__name__,
        "error": str(exc)[:2500],
        "backup_paths": backup_paths,
        "rollback": rollback,
        "database_modified": False,
        "credentials_emitted": False,
    }
    (ARTIFACTS / "central-mail-forms-deployment-report.json").write_text(
        json.dumps(failure, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("CENTRAL_PHP_MAILER_AND_FORMS=FAILED")
    print(json.dumps(failure, ensure_ascii=False, indent=2))
    raise
