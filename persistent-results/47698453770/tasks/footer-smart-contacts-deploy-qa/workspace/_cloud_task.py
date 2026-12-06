from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_INDEX_SHA256 = "e3f3823ca8f6bde0bdba66bc4653cd585998dfbbbf2bfbf31965729f9158d2e5"
REFERENCE_ASSETS = {
    "whatsapp.svg": "https://servis-remstroi.ru/assets/images/icons/social-whatsapp.svg",
    "max.svg": "https://servis-remstroi.ru/assets/images/icons/social-max.svg",
}
WHATSAPP_URL = "https://wa.me/79152925564"
MAX_URL = "https://max.ru/"
PHONE_DISPLAY = "+7 (915) 292-55-64"
PHONE_TEL = "tel:+79152925564"
EMAIL = "zakaz@promskupka.ru"

HEADER_HTML = r"""
<header class="header" id="site-header">
  <div class="wrap head">
    <a class="brand" href="#top" aria-label="prom-skupka — главная">
      <span class="mark" aria-hidden="true">❄</span>
      <span><b>prom-<span>skupka</span></b><small>Выкуп промышленного холодильного оборудования</small></span>
    </a>
    <nav class="nav" aria-label="Основная навигация">
      <a href="#equipment">Что выкупаем</a>
      <a href="#equipment-gallery">Фото работ</a>
      <a href="#nomenclature">Номенклатуры</a>
      <a href="#geography">Города</a>
      <a href="#process">Как работаем</a>
      <a href="#advantages">Почему мы</a>
      <a href="#contacts">Контакты</a>
    </nav>
    <div class="header-actions">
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
    </div>
    <details class="mobile">
      <summary aria-label="Открыть меню">Меню</summary>
      <nav class="mobile-links" aria-label="Мобильная навигация">
        <a href="#equipment">Что выкупаем</a>
        <a href="#equipment-gallery">Фото работ</a>
        <a href="#nomenclature">Номенклатуры и серии</a>
        <a href="#geography">Города выезда</a>
        <a href="#process">Как работаем</a>
        <a href="#advantages">Почему мы</a>
        <a href="#contacts">Контакты</a>
        <button type="button" data-open-contacts>+7 (915) 292-55-64 · Связаться</button>
      </nav>
    </details>
  </div>
</header>
"""

FOOTER_HTML = r"""
<footer class="footer site-footer" id="site-footer">
  <div class="footer-glow" aria-hidden="true"></div>
  <div class="wrap footer-wrap">
    <div class="footer-layout">
      <div class="footer-brand-block">
        <a class="footer-brand-link" href="#top" aria-label="prom-skupka — наверх">
          <span class="footer-mark" aria-hidden="true">❄</span>
          <span class="footer-brand-name">prom-<b>skupka</b></span>
        </a>
        <p>Выкупаем промышленное холодильное оборудование, компрессорные агрегаты, испарители и конденсаторы. Помогаем с оценкой, демонтажем, погрузкой и вывозом.</p>
        <div class="footer-region"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/></svg><span>РАБОТАЕМ ПО ВСЕЙ РОССИИ</span></div>
      </div>

      <div class="footer-column">
        <span class="footer-heading">НАВИГАЦИЯ</span>
        <nav class="footer-nav" aria-label="Навигация в подвале">
          <a href="#equipment">Что выкупаем</a>
          <a href="#equipment-gallery">Фото работ</a>
          <a href="#nomenclature">Номенклатуры и серии</a>
          <a href="#geography">Города выезда</a>
          <a href="#process">Как работаем</a>
          <a href="#advantages">Почему мы</a>
          <a href="#contacts">Контакты</a>
        </nav>
      </div>

      <div class="footer-column footer-contact-column">
        <span class="footer-heading">СВЯЖИТЕСЬ С НАМИ</span>
        <a class="footer-phone" href="tel:+79152925564"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5.2 3.8h3.1l1.5 4.1-2 1.8a15 15 0 0 0 6.5 6.5l1.8-2 4.1 1.5v3.1c0 1-.8 1.8-1.8 1.8A15.4 15.4 0 0 1 3.4 5.6c0-1 .8-1.8 1.8-1.8Z"/></svg>+7 (915) 292-55-64</a>
        <a class="footer-email" href="mailto:zakaz@promskupka.ru">zakaz@promskupka.ru</a>
        <button class="footer-drawer-link" type="button" data-open-contacts>Все способы связи <span aria-hidden="true">→</span></button>
        <div class="footer-socials" aria-label="Мессенджеры">
          <a href="https://wa.me/79152925564" target="_blank" rel="noopener noreferrer" aria-label="Написать в WhatsApp"><img src="/assets/contact-ui/whatsapp.svg" alt="" width="27" height="27"><span>WhatsApp</span></a>
          <a href="https://max.ru/" target="_blank" rel="noopener noreferrer" aria-label="Открыть MAX"><img src="/assets/contact-ui/max.svg" alt="" width="27" height="27"><span>MAX</span></a>
        </div>
      </div>

      <div class="footer-offer-column">
        <span class="footer-heading">ПРОДАТЬ ОБОРУДОВАНИЕ</span>
        <div class="footer-offer-card">
          <span class="footer-offer-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 5h16v14H4zM8 9h8M8 13h5"/><path d="m15 17 2 2 4-5"/></svg></span>
          <strong>Есть оборудование на выкуп?</strong>
          <p>Расскажите о модели и состоянии — обсудим оценку и дальнейшие действия.</p>
          <a href="mailto:zakaz@promskupka.ru?subject=Оценка%20холодильного%20оборудования&body=Здравствуйте!%20Прошу%20оценить%20оборудование.%0A%0AМодель:%20%0AГород:%20%0AСостояние:%20%0AТелефон%20для%20связи:%20">Отправить запрос <b aria-hidden="true">→</b></a>
        </div>
      </div>
    </div>

    <div class="footer-bottom-line">
      <span>© <span data-current-year>2026</span> prom-skupka.ru. Все права защищены.</span>
      <a href="#top">Наверх страницы ↑</a>
    </div>
  </div>
</footer>
"""

CONTACT_UI_HTML = r"""
<button class="contact-backdrop" type="button" data-close-contacts aria-label="Закрыть панель контактов" hidden></button>

<aside class="contact-drawer" id="contact-drawer" role="dialog" aria-modal="true" aria-labelledby="contact-drawer-title" aria-hidden="true">
  <div class="drawer-head">
    <div>
      <span class="drawer-eyebrow">PROM-SKUPKA · СВЯЗЬ</span>
      <h2 id="contact-drawer-title">Свяжитесь с нами</h2>
      <p>Обсудим выкуп, оценку и организацию вывоза оборудования</p>
    </div>
    <button class="drawer-close" type="button" data-close-contacts aria-label="Закрыть контакты">×</button>
  </div>
  <div class="drawer-body">
    <div class="drawer-phone-card">
      <span class="drawer-label">ПОЗВОНИТЕ НАМ</span>
      <a class="drawer-phone" href="tel:+79152925564">+7 (915) 292-55-64</a>
      <span class="drawer-hint">Нажмите на номер, чтобы позвонить</span>
    </div>

    <a class="drawer-contact-row" href="mailto:zakaz@promskupka.ru">
      <span class="drawer-row-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/></svg></span>
      <span><small>ЭЛЕКТРОННАЯ ПОЧТА</small><strong>zakaz@promskupka.ru</strong></span>
      <span class="drawer-row-arrow" aria-hidden="true">↗</span>
    </a>

    <div class="drawer-social-heading">НАПИСАТЬ В МЕССЕНДЖЕРЕ</div>
    <div class="drawer-socials">
      <a class="drawer-social drawer-social-wa" href="https://wa.me/79152925564" target="_blank" rel="noopener noreferrer">
        <img src="/assets/contact-ui/whatsapp.svg" alt="" width="29" height="29"><span>WhatsApp</span><b aria-hidden="true">↗</b>
      </a>
      <a class="drawer-social drawer-social-max" href="https://max.ru/" target="_blank" rel="noopener noreferrer">
        <img src="/assets/contact-ui/max.svg" alt="" width="29" height="29"><span>MAX</span><b aria-hidden="true">↗</b>
      </a>
    </div>

    <div class="drawer-service-note">
      <span class="drawer-service-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5 3h14v18H5zM8 7h8M8 11h8M8 15h5"/><path d="m14 19 2 2 4-5"/></svg></span>
      <div><strong>Что можно обсудить</strong><p>Оценку по фото, выезд и осмотр, демонтаж, погрузку и вывоз оборудования.</p></div>
    </div>

    <a class="drawer-main-cta" href="mailto:zakaz@promskupka.ru?subject=Запрос%20на%20оценку%20оборудования&body=Здравствуйте!%20Прошу%20связаться%20со%20мной%20по%20вопросу%20выкупа%20оборудования.%0A%0AМодель:%20%0AГород:%20%0AСостояние:%20%0AДополнительная%20информация:%20">Написать запрос <span aria-hidden="true">→</span></a>
  </div>
</aside>

<div class="floating-actions" aria-label="Быстрые контакты">
  <button class="floating-action floating-phone" type="button" data-open-contacts aria-label="Открыть контакты" aria-haspopup="dialog" aria-controls="contact-drawer" aria-expanded="false">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5.2 3.8h3.1l1.5 4.1-2 1.8a15 15 0 0 0 6.5 6.5l1.8-2 4.1 1.5v3.1c0 1-.8 1.8-1.8 1.8A15.4 15.4 0 0 1 3.4 5.6c0-1 .8-1.8 1.8-1.8Z"/></svg>
  </button>
  <a class="floating-action floating-whatsapp" href="https://wa.me/79152925564" target="_blank" rel="noopener noreferrer" aria-label="Написать в WhatsApp">
    <img src="/assets/contact-ui/whatsapp.svg" alt="" width="27" height="27">
  </a>
  <a class="floating-action floating-max" href="https://max.ru/" target="_blank" rel="noopener noreferrer" aria-label="Открыть MAX">
    <img src="/assets/contact-ui/max.svg" alt="" width="27" height="27">
  </a>
  <button class="floating-action floating-top" type="button" aria-label="Наверх" title="Наверх">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 14 7-7 7 7M12 7v12"/></svg>
  </button>
</div>
"""

UI_CSS = r"""
/* Smart floating navigation and contact experience */
.header{transition:transform .32s cubic-bezier(.2,.8,.2,1),box-shadow .22s ease,border-color .22s ease}
.header.is-scrolled{box-shadow:0 10px 28px rgba(5,45,86,.12);border-bottom-color:rgba(127,183,213,.62);background:rgba(255,255,255,.94);-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px)}
.header.is-hidden{transform:translateY(calc(-100% - 4px))}
.header .head{gap:15px}
.header .brand{flex:none}
.header .nav{display:flex;align-items:center;justify-content:center;flex:1;gap:clamp(9px,1.15vw,18px);min-width:0}
.header .nav a{white-space:nowrap;color:#244b6b;text-decoration:none;font-size:clamp(10px,.87vw,12px);font-weight:780;transition:color .16s ease}
.header .nav a:hover,.header .nav a:focus-visible{color:var(--orange)}
.header-actions{display:flex;align-items:center;justify-content:flex-end;gap:7px;flex:none}
.header-contact-trigger{display:inline-flex;align-items:center;gap:8px;min-height:43px;padding:5px 10px;border:1px solid #cfe5f3;border-radius:14px;color:#073b70;background:linear-gradient(145deg,#fff,#f3faff);font:inherit;cursor:pointer;box-shadow:0 4px 12px rgba(7,59,112,.06);transition:transform .18s ease,border-color .18s ease,background .18s ease}
.header-contact-trigger:hover{transform:translateY(-2px);border-color:#8fc9e7;background:#fff}
.header-phone-symbol{display:grid;place-items:center;width:32px;height:32px;flex:none;border-radius:10px;color:#fff;background:linear-gradient(145deg,#0d91ce,#073b70)}
.header-phone-symbol svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
.header-contact-copy{display:flex;flex-direction:column;align-items:flex-start;gap:1px;white-space:nowrap}
.header-contact-copy strong{font-size:12px;font-weight:900;line-height:1.2}
.header-contact-copy small{color:#688198;font-size:9px;font-weight:700;line-height:1.2}
.header-social{display:grid;place-items:center;width:38px;height:38px;flex:none;padding:0;border:1px solid #d5e8f4;border-radius:12px;background:#fff;text-decoration:none;transition:transform .18s ease,border-color .18s ease,background .18s ease}
.header-social:hover{transform:translateY(-2px);border-color:#8fc9e7;background:#f3faff}
.header-social img{display:block;width:25px;height:25px;object-fit:contain}
.header-social-max{border-color:#cfe0e8;background:#f8fbfd}
.header .mobile{display:none}
.header .mobile summary{display:grid;place-items:center;width:42px;height:42px;padding:0;border:1px solid #b9d8eb;border-radius:13px;color:#073b70;background:#f4fbff;font-size:0;cursor:pointer;list-style:none}
.header .mobile summary:before{content:"";width:18px;height:12px;border-top:2px solid currentColor;border-bottom:2px solid currentColor;position:relative}
.header .mobile summary:after{content:"";position:absolute;width:18px;height:2px;background:currentColor}
.header .mobile summary::-webkit-details-marker{display:none}
.header .mobile[open] summary{color:#fff;border-color:#0b7eb8;background:#087fc3}
.header .mobile[open] .mobile-links{position:absolute;top:calc(100% + 10px);right:0;z-index:20;display:grid;gap:3px;width:min(290px,calc(100vw - 32px));padding:12px;border:1px solid #d4e7f2;border-radius:17px;background:#fff;box-shadow:0 18px 42px rgba(5,45,86,.18)}
.header .mobile-links a,.header .mobile-links button{display:flex;align-items:center;min-height:40px;padding:9px 11px;border:0;border-radius:10px;color:#244b6b;background:transparent;text-decoration:none;text-align:left;font:750 13px/1.35 inherit;cursor:pointer}
.header .mobile-links a:hover,.header .mobile-links button:hover{color:#075b91;background:#eef8fe}
.header .mobile-links button{margin-top:5px;color:#fff;background:linear-gradient(120deg,#087fc3,#073b70)}
@media(max-width:1180px){
  .header .nav{display:none}
  .header .mobile{display:block;position:relative;flex:none}
  .header .head{gap:12px}
  .header-actions{margin-left:auto}
}
@media(max-width:760px){
  .header .head{min-height:68px;gap:10px}
  .header .brand b{font-size:20px}
  .header .brand small{font-size:9px}
  .header .mark{width:42px;height:42px}
  .header-contact-trigger{width:42px;min-width:42px;height:42px;justify-content:center;padding:4px;border-radius:12px}
  .header-contact-copy,.header-social{display:none}
  .header .mobile summary{width:42px;height:42px}
}
@media(max-width:380px){
  .header .head{gap:7px}
  .header .brand{gap:7px}
  .header .brand b{font-size:18px}
  .header .brand small{font-size:8px;max-width:160px}
  .header .mark{width:38px;height:38px;font-size:25px;border-radius:12px}
  .header-contact-trigger,.header .mobile summary{width:39px;min-width:39px;height:39px}
}

/* Footer — deep blue, matching the site's technical visual language */
.site-footer{position:relative;isolation:isolate;overflow:hidden;padding:0;color:#d9ecf7;background:radial-gradient(ellipse at 86% 0%,rgba(24,151,204,.22),transparent 34%),linear-gradient(125deg,#031d35 0%,#052f56 52%,#073b70 100%)}
.site-footer:before{content:"";position:absolute;z-index:-1;inset:0;opacity:.13;background-image:linear-gradient(rgba(185,224,242,.24) 1px,transparent 1px),linear-gradient(90deg,rgba(185,224,242,.24) 1px,transparent 1px);background-size:42px 42px;mask-image:linear-gradient(90deg,#000,transparent 95%)}
.footer-glow{position:absolute;z-index:-1;top:-200px;right:-110px;width:470px;height:470px;border:1px solid rgba(151,221,250,.16);border-radius:50%;box-shadow:0 0 0 32px rgba(151,221,250,.025),0 0 0 72px rgba(151,221,250,.02)}
.footer-wrap{position:relative;padding-top:55px;padding-bottom:19px}
.footer-layout{display:grid;grid-template-columns:1.18fr .9fr 1.05fr 1.18fr;gap:28px;padding-bottom:32px}
.footer-brand-block,.footer-column,.footer-offer-column{min-width:0}
.footer-brand-link{display:inline-flex;align-items:center;gap:11px;color:#fff;text-decoration:none}
.footer-mark{display:grid;place-items:center;width:45px;height:45px;border:1px solid rgba(169,224,246,.35);border-radius:14px;color:#fff;background:linear-gradient(145deg,#0b8dca,#063764);font-size:28px}
.footer-brand-name{color:#fff;font-size:23px;font-weight:900;letter-spacing:-.7px}
.footer-brand-name b{color:#ffb13c}
.footer-brand-block>p{max-width:300px;margin:17px 0 18px;color:#b8d2e3;font-size:12px;line-height:1.7}
.footer-region{display:flex;align-items:center;gap:8px;color:#93cde8;font-size:9px;font-weight:900;letter-spacing:1.05px}
.footer-region svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.footer-heading{display:block;margin:6px 0 16px;color:#ffbd5b;font-size:10px;font-weight:900;letter-spacing:1.25px}
.footer-nav{display:grid;justify-items:start;gap:9px}
.footer-nav a{color:#d0e3ef;text-decoration:none;font-size:12px;font-weight:650;transition:color .16s ease,transform .16s ease}
.footer-nav a:hover{color:#ffbf62;transform:translateX(3px)}
.footer-phone{display:flex;align-items:center;gap:9px;color:#fff;text-decoration:none;font-size:16px;font-weight:900;white-space:nowrap}
.footer-phone svg{width:18px;height:18px;flex:none;fill:none;stroke:#8ed8f5;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.footer-email{display:inline-block;margin:10px 0 0;color:#9cddf5;text-decoration:none;font-size:12px;font-weight:750}
.footer-email:hover{color:#fff;text-decoration:underline;text-underline-offset:3px}
.footer-drawer-link{display:flex;align-items:center;gap:9px;margin:13px 0 15px;padding:0;border:0;color:#d2eaf5;background:none;font:750 11px/1.4 inherit;cursor:pointer}
.footer-drawer-link span{color:#ffb13c;font-size:17px;transition:transform .18s ease}
.footer-drawer-link:hover span{transform:translateX(4px)}
.footer-socials{display:flex;flex-wrap:wrap;gap:9px}
.footer-socials a{display:inline-flex;align-items:center;gap:8px;min-height:40px;padding:6px 10px;border:1px solid rgba(176,216,235,.22);border-radius:12px;color:#d9ecf7;background:rgba(255,255,255,.055);text-decoration:none;font-size:11px;font-weight:800;transition:background .18s ease,border-color .18s ease}
.footer-socials a:hover{border-color:rgba(255,190,92,.5);background:rgba(255,255,255,.11)}
.footer-socials img{width:22px;height:22px;object-fit:contain;flex:none}
.footer-offer-card{padding:18px;border:1px solid rgba(158,212,237,.24);border-radius:17px;background:linear-gradient(145deg,rgba(255,255,255,.09),rgba(255,255,255,.035));}
.footer-offer-icon{display:grid;place-items:center;width:38px;height:38px;margin-bottom:12px;border:1px solid rgba(153,219,245,.25);border-radius:12px;color:#9de2fa;background:rgba(255,255,255,.07)}
.footer-offer-icon svg{width:21px;height:21px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.footer-offer-card strong{display:block;color:#fff;font-size:14px;line-height:1.35}
.footer-offer-card p{margin:8px 0 14px;color:#b7d1e2;font-size:11px;line-height:1.6}
.footer-offer-card>a{display:flex;align-items:center;justify-content:space-between;gap:9px;min-height:40px;padding:9px 12px;border:1px solid #f6a32c;border-radius:12px;color:#173c5b;background:linear-gradient(135deg,#ffc15c,#f28a0a);text-decoration:none;font-size:11px;font-weight:900;transition:transform .18s ease,filter .18s ease}
.footer-offer-card>a:hover{transform:translateY(-2px);filter:brightness(1.05)}
.footer-offer-card>a b{font-size:16px}
.footer-bottom-line{display:flex;align-items:center;justify-content:space-between;gap:16px;padding-top:16px;border-top:1px solid rgba(188,222,239,.16);color:#89acc3;font-size:10px}
.footer-bottom-line a{color:#abd8eb;text-decoration:none}
.footer-bottom-line a:hover{color:#ffbd5b}
@media(max-width:1000px){.footer-layout{grid-template-columns:1fr 1fr;gap:28px 36px}}
@media(max-width:560px){.footer-wrap{padding-top:42px}.footer-layout{grid-template-columns:1fr;gap:23px;padding-bottom:26px}.footer-brand-block>p{max-width:430px}.footer-heading{margin-bottom:11px}.footer-nav{grid-template-columns:1fr 1fr;column-gap:18px}.footer-bottom-line{align-items:flex-start;flex-direction:column;gap:7px}}

/* Sliding contact drawer and floating quick actions */
.contact-backdrop[hidden]{display:none!important}
.contact-backdrop{position:fixed;inset:0;z-index:1200;width:100%;height:100%;padding:0;border:0;opacity:0;visibility:hidden;background:rgba(2,20,37,.58);backdrop-filter:blur(3px);-webkit-backdrop-filter:blur(3px);cursor:default;transition:opacity .28s ease,visibility .28s ease}
.contact-backdrop.is-visible{opacity:1;visibility:visible}
.contact-drawer{position:fixed;top:0;right:0;bottom:0;z-index:1201;display:flex;flex-direction:column;width:min(460px,100vw);overflow:hidden;border-left:1px solid rgba(175,219,239,.3);color:#173e5d;background:#f8fcff;box-shadow:-22px 0 65px rgba(0,20,40,.28);transform:translateX(105%);visibility:hidden;transition:transform .36s cubic-bezier(.2,.8,.2,1),visibility .36s ease}
.contact-drawer.is-open{transform:translateX(0);visibility:visible}
.drawer-head{position:relative;display:flex;align-items:flex-start;justify-content:space-between;gap:16px;padding:27px 27px 23px;color:#fff;background:radial-gradient(ellipse at 90% 10%,rgba(65,188,235,.32),transparent 40%),linear-gradient(128deg,#041f39,#073b70 68%,#0875a9)}
.drawer-head:after{content:"";position:absolute;right:-70px;top:-110px;width:240px;height:240px;border:1px solid rgba(174,227,247,.22);border-radius:50%;box-shadow:0 0 0 22px rgba(174,227,247,.035),0 0 0 48px rgba(174,227,247,.025);pointer-events:none}
.drawer-eyebrow{display:block;margin-bottom:9px;color:#ffca76;font-size:9px;font-weight:900;letter-spacing:1.6px}
.drawer-head h2{margin:0 0 8px;color:#fff;font-size:28px;line-height:1.1;letter-spacing:-.5px}
.drawer-head p{max-width:330px;margin:0;color:#c7e0ef;font-size:12px;line-height:1.55}
.drawer-close{position:relative;z-index:1;display:grid;place-items:center;width:39px;height:39px;flex:none;padding:0;border:1px solid rgba(222,241,250,.34);border-radius:50%;color:#fff;background:rgba(255,255,255,.09);font:300 28px/1 Arial,sans-serif;cursor:pointer;transition:background .18s ease,transform .18s ease}
.drawer-close:hover{transform:rotate(90deg);background:rgba(255,255,255,.2)}
.drawer-body{display:flex;flex-direction:column;gap:14px;min-height:0;overflow-y:auto;overscroll-behavior:contain;padding:22px 25px 28px}
.drawer-phone-card{display:flex;flex-direction:column;gap:5px;padding:17px 19px;border:1px solid #d6e8f3;border-radius:17px;background:linear-gradient(130deg,#eaf7fe,#fff 82%)}
.drawer-label,.drawer-contact-row small{color:#7890a3;font-size:9px;font-weight:900;letter-spacing:1.1px}
.drawer-phone{color:#073b70;text-decoration:none;font-size:27px;font-weight:950;line-height:1.2;letter-spacing:-.6px}
.drawer-hint{color:#648198;font-size:10px;font-weight:650}
.drawer-contact-row{display:flex;align-items:center;gap:12px;min-height:62px;padding:11px 13px;border:1px solid #dcebf4;border-radius:14px;color:#214a68;background:#fff;text-decoration:none;transition:border-color .18s ease,transform .18s ease}
.drawer-contact-row:hover{transform:translateY(-1px);border-color:#8cc9e6}
.drawer-contact-row>span:nth-child(2){display:grid;gap:4px;min-width:0}
.drawer-contact-row strong{overflow-wrap:anywhere;color:#073b70;font-size:12px}
.drawer-row-icon{display:grid;place-items:center;width:37px;height:37px;flex:none;border-radius:11px;color:#087fc3;background:#eaf7fd}
.drawer-row-icon svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.drawer-row-arrow{margin-left:auto;color:#f28a0a;font-size:18px}
.drawer-social-heading{margin:2px 0 -4px;color:#6b879b;font-size:9px;font-weight:900;letter-spacing:1.2px}
.drawer-socials{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.drawer-social{display:flex;align-items:center;gap:8px;min-height:56px;padding:10px 12px;border:1px solid #dcebf4;border-radius:14px;color:#234e70;background:#fff;text-decoration:none;font-size:12px;font-weight:850;transition:transform .18s ease,border-color .18s ease}
.drawer-social:hover{transform:translateY(-2px);border-color:#8fc9e7}
.drawer-social img{width:26px;height:26px;flex:none;object-fit:contain}
.drawer-social b{margin-left:auto;color:#f28a0a;font-size:16px}
.drawer-service-note{display:flex;gap:12px;padding:14px;border:1px solid #d6e9f4;border-radius:15px;background:#edf7fd}
.drawer-service-icon{display:grid;place-items:center;width:39px;height:39px;flex:none;border-radius:12px;color:#087fc3;background:#fff}
.drawer-service-icon svg{width:21px;height:21px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.drawer-service-note strong{display:block;color:#073b70;font-size:12px}
.drawer-service-note p{margin:5px 0 0;color:#58738a;font-size:10px;line-height:1.55}
.drawer-main-cta{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:48px;margin-top:1px;padding:12px 16px;border:1px solid #ef9b24;border-radius:30px;color:#173c5b;background:linear-gradient(135deg,#ffc15c,#f28a0a);text-decoration:none;font-size:12px;font-weight:900;transition:transform .18s ease,filter .18s ease}
.drawer-main-cta:hover{transform:translateY(-2px);filter:brightness(1.05)}
.drawer-main-cta span{font-size:18px}
.floating-actions{position:fixed;right:22px;bottom:22px;z-index:1180;display:flex;flex-direction:column;align-items:center;gap:10px}
.floating-action{display:grid;place-items:center;width:54px;height:54px;flex:none;padding:0;border:1px solid transparent;border-radius:50%;color:#fff;text-decoration:none;cursor:pointer;box-shadow:0 9px 24px rgba(2,27,49,.24);transition:transform .2s ease,box-shadow .2s ease,opacity .2s ease,visibility .2s ease}
.floating-action:hover{transform:translateY(-3px);box-shadow:0 13px 30px rgba(2,27,49,.3)}
.floating-action svg{width:23px;height:23px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.floating-action img{display:block;width:29px;height:29px;object-fit:contain}
.floating-phone{background:linear-gradient(145deg,#0b91ce,#073b70)}
.floating-whatsapp,.floating-max{border-color:#dbe9f1;background:#fff}
.floating-top{width:44px;height:44px;border-color:#dbe9f1;color:#075b91;background:#fff;opacity:0;visibility:hidden;pointer-events:none;transform:translateY(8px)}
.floating-top.is-visible{opacity:1;visibility:visible;pointer-events:auto;transform:translateY(0)}
body.contacts-open{overflow:hidden}
.contact-drawer button:focus-visible,.contact-drawer a:focus-visible,.floating-action:focus-visible,.header-contact-trigger:focus-visible{outline:3px solid #79c9ec;outline-offset:3px}
@media(max-width:760px){
 .contact-drawer{width:min(440px,100vw)}
 .drawer-head{padding:23px 20px 19px}
 .drawer-head h2{font-size:25px}
 .drawer-body{padding:17px 18px calc(22px + env(safe-area-inset-bottom))}
 .drawer-phone{font-size:24px}
 .floating-actions{right:12px;bottom:calc(13px + env(safe-area-inset-bottom));gap:8px}
 .floating-action{width:48px;height:48px}
 .floating-action img{width:26px;height:26px}
 .floating-top{width:41px;height:41px}
}
@media(prefers-reduced-motion:reduce){
 .header,.contact-drawer,.contact-backdrop,.floating-action,.header-social,.header-contact-trigger,.footer-nav a{transition:none!important}
}
"""

UI_JS = r"""
(function(){
  'use strict';
  var header=document.getElementById('site-header');
  var mobileMenu=header?header.querySelector('.mobile'):null;
  var topButton=document.querySelector('.floating-top');
  var lastY=window.scrollY||0;
  var scrollQueued=false;

  function onScroll(){
    var y=window.scrollY||0;
    var menuOpen=!!(mobileMenu&&mobileMenu.open);
    var contactsOpen=document.body.classList.contains('contacts-open');
    if(header){
      header.classList.toggle('is-scrolled',y>18);
      if(y<90||menuOpen||contactsOpen||y<lastY-3){
        header.classList.remove('is-hidden');
      }else if(y>lastY+5&&y>180){
        header.classList.add('is-hidden');
      }
    }
    if(topButton)topButton.classList.toggle('is-visible',y>420);
    lastY=y;
  }
  window.addEventListener('scroll',function(){
    if(!scrollQueued){
      scrollQueued=true;
      window.requestAnimationFrame(function(){onScroll();scrollQueued=false;});
    }
  },{passive:true});
  if(mobileMenu){
    mobileMenu.addEventListener('toggle',function(){
      if(mobileMenu.open&&header)header.classList.remove('is-hidden');
    });
    mobileMenu.querySelectorAll('a').forEach(function(link){
      link.addEventListener('click',function(){mobileMenu.open=false;});
    });
  }

  var drawer=document.getElementById('contact-drawer');
  var backdrop=document.querySelector('.contact-backdrop');
  var openButtons=Array.prototype.slice.call(document.querySelectorAll('[data-open-contacts]'));
  var closeButtons=Array.prototype.slice.call(document.querySelectorAll('[data-close-contacts]'));
  var previousFocus=null;
  var previousOverflow='';
  var drawerOpen=false;

  function openDrawer(){
    if(!drawer||!backdrop||drawerOpen)return;
    previousFocus=document.activeElement;
    previousOverflow=document.body.style.overflow;
    drawerOpen=true;
    backdrop.hidden=false;
    document.body.classList.add('contacts-open');
    document.body.style.overflow='hidden';
    drawer.setAttribute('aria-hidden','false');
    drawer.classList.add('is-open');
    openButtons.forEach(function(button){button.setAttribute('aria-expanded','true');});
    window.requestAnimationFrame(function(){backdrop.classList.add('is-visible');});
    var close=drawer.querySelector('.drawer-close');
    if(close)close.focus();
  }
  function closeDrawer(){
    if(!drawer||!backdrop||!drawerOpen)return;
    drawerOpen=false;
    backdrop.classList.remove('is-visible');
    drawer.classList.remove('is-open');
    drawer.setAttribute('aria-hidden','true');
    document.body.classList.remove('contacts-open');
    document.body.style.overflow=previousOverflow;
    openButtons.forEach(function(button){button.setAttribute('aria-expanded','false');});
    if(previousFocus&&typeof previousFocus.focus==='function')previousFocus.focus();
  }
  openButtons.forEach(function(button){
    button.addEventListener('click',function(){
      if(mobileMenu&&mobileMenu.open)mobileMenu.open=false;
      openDrawer();
    });
  });
  closeButtons.forEach(function(button){button.addEventListener('click',closeDrawer);});
  if(topButton)topButton.addEventListener('click',function(){window.scrollTo({top:0,behavior:'smooth'});});
  document.addEventListener('keydown',function(event){
    if(!drawerOpen)return;
    if(event.key==='Escape'){event.preventDefault();closeDrawer();return;}
    if(event.key==='Tab'&&drawer){
      var nodes=Array.prototype.slice.call(drawer.querySelectorAll('a[href],button:not([disabled]),[tabindex]:not([tabindex="-1"])')).filter(function(el){return el.offsetWidth||el.offsetHeight||el.getClientRects().length;});
      if(!nodes.length)return;
      var first=nodes[0],last=nodes[nodes.length-1];
      if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
      else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
    }
  });
  onScroll();
  var year=document.querySelector('[data-current-year]');
  if(year)year.textContent=String(new Date().getFullYear());
})();
"""

def download_reference_asset(url: str, max_bytes: int = 120_000) -> tuple[bytes, str]:
    host = urlsplit(url).hostname
    if host != "servis-remstroi.ru":
        raise RuntimeError(f"Unapproved reference asset host: {host}")
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; PromSkupkaUI/1.0)"})
    with urllib.request.urlopen(request, timeout=40) as response:
        data = response.read(max_bytes + 1)
        if response.status != 200:
            raise RuntimeError(f"Reference icon HTTP status {response.status}: {url}")
        if len(data) > max_bytes:
            raise RuntimeError(f"Reference icon unexpectedly large: {url}")
        content_type = response.headers.get("Content-Type", "")
        if b"<svg" not in data[:1000].lower() or b"</svg>" not in data.lower():
            raise RuntimeError(f"Reference asset is not a self-contained SVG: {url}")
        return data, content_type

def replace_once(text: str, pattern: str, replacement: str, label: str, *, regex: bool = False) -> str:
    if regex:
        updated, count = re.subn(pattern, lambda _: replacement, text, count=1, flags=re.S)
    else:
        count = text.count(pattern)
        updated = text.replace(pattern, replacement, 1) if count == 1 else text
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label}; found {count}.")
    return updated

def main() -> int:
    artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    artifacts.mkdir(parents=True, exist_ok=True)
    api = SiteFilesApiClient.from_environment()

    # Preflight and exact content snapshot.
    handler = api.handler_capabilities()
    ping = api.ping()
    capabilities = api.capabilities(refresh=True)
    features = capabilities.get("features", {}) if isinstance(capabilities, dict) else {}
    if not isinstance(ping, dict):
        raise RuntimeError("Site Files API is unreachable; no deployment attempted.")
    if not isinstance(features, dict) or features.get("resumable_upload") is not True:
        raise RuntimeError("Site Handler does not advertise resumable upload; no deployment attempted.")

    current = api.read_bytes("index.html")
    current_sha = hashlib.sha256(current).hexdigest()
    (artifacts / "index-before.html").write_bytes(current)
    if current_sha != EXPECTED_INDEX_SHA256:
        raise RuntimeError(f"Live index conflict: expected {EXPECTED_INDEX_SHA256}, got {current_sha}. No writes attempted.")
    html = current.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")

    # Download the exact WhatsApp and MAX SVG assets used by the reference website.
    local_assets = []
    for filename, url in REFERENCE_ASSETS.items():
        data, content_type = download_reference_asset(url)
        local = artifacts / filename
        local.write_bytes(data)
        local_assets.append({
            "filename": filename,
            "remote": f"assets/contact-ui/{filename}",
            "local": local,
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "source_url": url,
            "source_content_type": content_type,
        })

    # Ensure no unrelated assets are overwritten.
    assets_listing = api.list_dir("assets", limit=1000)
    root_items = assets_listing.get("items", []) if isinstance(assets_listing, dict) else []
    if any(item.get("name") == "contact-ui" and item.get("type") == "dir" for item in root_items if isinstance(item, dict)):
        raise RuntimeError("assets/contact-ui already exists; deployment stopped rather than overwrite existing files.")
    api.mkdir("assets/contact-ui", parents=True)

    uploaded_assets = []
    for item in local_assets:
        upload = api.upload_file(item["remote"], item["local"], overwrite=False)
        server_hash = api.hash(item["remote"])
        if server_hash.get("sha256") != item["sha256"] or server_hash.get("size") != item["bytes"]:
            raise RuntimeError(f"Reference SVG asset SHA/size check failed: {item['remote']}")
        uploaded_assets.append({
            "path": item["remote"],
            "sha256": item["sha256"],
            "bytes": item["bytes"],
            "upload_committed": upload.get("committed"),
            "reference_url": item["source_url"],
        })

    # Replace the existing compact header and footer with expanded versions for this site.
    html = replace_once(
        html,
        r'<header class="header">.*?</header>',
        HEADER_HTML.strip(),
        "existing header",
        regex=True,
    )
    html = replace_once(
        html,
        r'<footer class="footer">.*?</footer>',
        FOOTER_HTML.strip(),
        "existing footer",
        regex=True,
    )
    html = replace_once(html, "</style>", UI_CSS + "\n</style>", "style closing tag")
    html = replace_once(html, "</body>", CONTACT_UI_HTML + "\n<script>\n" + UI_JS + "\n</script>\n</body>", "body closing tag")

    expected_anchors = ["equipment", "equipment-gallery", "nomenclature", "geography", "process", "advantages", "contacts"]
    for anchor in expected_anchors:
        if f'id="{anchor}"' not in html:
            raise RuntimeError(f"Navigation target #{anchor} is absent from the source page.")
    checks = {
        "one_header": html.count('id="site-header"') == 1,
        "one_footer": html.count('id="site-footer"') == 1,
        "one_contact_drawer": html.count('id="contact-drawer"') == 1,
        "one_floating_actions": html.count('class="floating-actions"') == 1,
        "whatsapp_target": html.count(WHATSAPP_URL) >= 3,
        "max_target": html.count(MAX_URL) >= 3,
        "phone_target": html.count(PHONE_TEL) >= 3,
        "email_target": html.count(EMAIL) >= 3,
        "footer_menu_targets": all(f'href="#{a}"' in FOOTER_HTML for a in expected_anchors),
    }
    if not all(checks.values()):
        raise RuntimeError(f"Generated page failed structural source checks: {checks}")

    staged = artifacts / "index-after.html"
    staged.write_text(html, encoding="utf-8", newline="\n")
    staged_bytes = staged.read_bytes()
    target_sha = hashlib.sha256(staged_bytes).hexdigest()

    # Publish only the requested page and the two referenced messenger icons.
    page_upload = api.upload_file(
        "index.html",
        staged,
        overwrite=True,
        expected_target_sha256=EXPECTED_INDEX_SHA256,
    )
    server_hash = api.hash("index.html")
    readback = api.read_bytes("index.html")
    readback_sha = hashlib.sha256(readback).hexdigest()
    if readback_sha != target_sha or server_hash.get("sha256") != target_sha:
        raise RuntimeError(f"Published page hash mismatch: expected {target_sha}, raw {readback_sha}, API {server_hash.get('sha256')}.")
    (artifacts / "index-published.html").write_bytes(readback)

    deployment = {
        "status": "published_and_hash_verified",
        "file": "index.html",
        "before_sha256": current_sha,
        "after_sha256": target_sha,
        "before_bytes": len(current),
        "after_bytes": len(readback),
        "private_backup": page_upload.get("backup") or page_upload.get("backup_id") or page_upload.get("backup_path"),
        "page_upload_committed": page_upload.get("committed"),
        "uploaded_reference_assets": uploaded_assets,
        "header": "Smart sticky navigation: hides while scrolling down and reappears when scrolling up; mobile menu stays accessible",
        "footer": "Modern four-column footer with all page anchors, phone, email, WhatsApp and MAX",
        "contact_drawer": "Right-side slide-in panel, opened from header phone and floating phone, with phone/email/WhatsApp/MAX",
        "floating_actions": ["phone / contacts drawer", "WhatsApp", "MAX", "back to top"],
        "database_configured": features.get("database") is True,
        "database_modified": False,
    }
    (artifacts / "footer-contact-ui-deployment.json").write_text(json.dumps(deployment, ensure_ascii=False, indent=2), encoding="utf-8")

    # Responsive and interaction QA in Chrome on live page.
    from playwright.sync_api import sync_playwright
    viewports = {
        "desktop": {"width": 1440, "height": 1050},
        "tablet": {"width": 900, "height": 1000},
        "mobile": {"width": 390, "height": 844},
    }
    qa = {"status": "passed", "expected_nav_anchors": expected_anchors, "viewports": {}}
    with sync_playwright() as p:
        chrome = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Google", "Chrome", "Application", "chrome.exe")
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        for label, viewport in viewports.items():
            page = browser.new_page(viewport=viewport, device_scale_factor=1)
            page_errors = []
            console_errors = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            response = page.goto("https://prom-skupka.ru/?footer-contact-qa=20261206", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#site-footer .footer-nav a", timeout=30000)
            page.wait_for_timeout(250)
            layout = page.evaluate("""() => {
              const header=document.querySelector('#site-header');
              const footer=document.querySelector('#site-footer');
              const drawer=document.querySelector('#contact-drawer');
              const floating=document.querySelector('.floating-actions');
              const footerLinks=[...footer.querySelectorAll('.footer-nav a')].map(a=>a.getAttribute('href'));
              const expected=['#equipment','#equipment-gallery','#nomenclature','#geography','#process','#advantages','#contacts'];
              const icons=[...document.querySelectorAll('#site-header .header-social img,#site-footer .footer-socials img,.drawer-social img,.floating-action img')].map(img=>({src:img.getAttribute('src'),complete:img.complete,width:img.naturalWidth}));
              const targets=expected.map(x=>({href:x,exists:!!document.querySelector(x)}));
              const rect=floating.getBoundingClientRect();
              return {
                title:document.title,
                footerColumns:getComputedStyle(footer.querySelector('.footer-layout')).gridTemplateColumns,
                footerLinks,
                footerTargets:targets,
                headerNavVisible:getComputedStyle(header.querySelector('.nav')).display!=='none',
                mobileMenuVisible:getComputedStyle(header.querySelector('.mobile')).display!=='none',
                phoneTrigger:!!header.querySelector('[data-open-contacts]'),
                floatingActions:[...floating.querySelectorAll('.floating-action')].map(el=>({cls:el.className,visible:el.getBoundingClientRect().width>0,href:el.getAttribute('href'),aria:el.getAttribute('aria-label')})),
                floatingPosition:{right:Math.round(innerWidth-rect.right),bottom:Math.round(innerHeight-rect.bottom),width:Math.round(rect.width),height:Math.round(rect.height)},
                drawerExists:!!drawer,
                messengerIcons:icons,
                horizontalOverflow:document.documentElement.scrollWidth>innerWidth,
                scrollWidth:document.documentElement.scrollWidth,
                viewportWidth:innerWidth
              };
            }""")
            issues = []
            if response is None or response.status != 200: issues.append("Page did not return HTTP 200")
            if len(layout["footerLinks"]) != 7 or any(not t["exists"] for t in layout["footerTargets"]): issues.append("Footer menu contains a missing or incorrect target")
            if not layout["phoneTrigger"] or not layout["drawerExists"]: issues.append("Phone contact drawer control missing")
            if len(layout["floatingActions"]) != 4 or any(not x["visible"] for x in layout["floatingActions"][:3]): issues.append("Floating phone/WhatsApp/MAX actions missing")
            if any(not x["complete"] or x["width"] == 0 for x in layout["messengerIcons"]): issues.append("A WhatsApp or MAX icon did not load")
            if layout["horizontalOverflow"]: issues.append("Horizontal overflow")
            (artifacts / f"footer-contact-{label}.png")
            page.screenshot(path=str(artifacts / f"footer-contact-{label}.png"), full_page=True, animations="disabled")

            # Header smart hide/reveal by scroll direction.
            page.evaluate("window.scrollTo(0, 260)")
            page.wait_for_timeout(450)
            header_down = page.locator("#site-header").get_attribute("class") or ""
            page.evaluate("window.scrollTo(0, 170)")
            page.wait_for_timeout(450)
            header_up = page.locator("#site-header").get_attribute("class") or ""
            if "is-hidden" not in header_down: issues.append("Smart header did not hide on downward scroll")
            if "is-hidden" in header_up or "is-scrolled" not in header_up: issues.append("Smart header did not reappear on upward scroll")

            # The header phone opens the right panel. Verify drawer is visible at right edge.
            page.locator("#site-header [data-open-contacts]").click(timeout=5000)
            page.wait_for_function("() => document.querySelector('#contact-drawer')?.classList.contains('is-open')", timeout=5000)
            drawer_state = page.evaluate("""() => {
              const d=document.querySelector('#contact-drawer');
              const r=d.getBoundingClientRect();
              return {
                hidden:d.getAttribute('aria-hidden'),
                right:Math.round(innerWidth-r.right),
                width:Math.round(r.width),
                phone:d.querySelector('.drawer-phone')?.getAttribute('href'),
                email:d.querySelector('.drawer-contact-row')?.getAttribute('href'),
                messenger:[...d.querySelectorAll('.drawer-social')].map(a=>a.getAttribute('href')),
                title:d.querySelector('h2')?.textContent.trim()
              };
            }""")
            if drawer_state["hidden"] != "false" or drawer_state["right"] != 0: issues.append("Right contact drawer did not slide into place")
            if drawer_state["phone"] != PHONE_TEL or drawer_state["email"] != "mailto:"+EMAIL: issues.append("Contact drawer phone or email link incorrect")
            if WHATSAPP_URL not in drawer_state["messenger"] or MAX_URL not in drawer_state["messenger"]: issues.append("Contact drawer WhatsApp/MAX links incorrect")
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)
            if page.locator("#contact-drawer").get_attribute("aria-hidden") != "true": issues.append("Escape did not close the contact panel")

            # Floating phone also opens panel; overlay and close button close it.
            page.locator(".floating-phone").click(timeout=5000)
            page.wait_for_function("() => document.querySelector('#contact-drawer')?.classList.contains('is-open')", timeout=5000)
            page.locator(".drawer-close").click()
            page.wait_for_timeout(200)
            if page.locator("#contact-drawer").get_attribute("aria-hidden") != "true": issues.append("Floating phone drawer close failed")

            # Mobile menu must not disappear while open and links must remain usable.
            mobile_menu_state = None
            if label == "mobile":
                page.locator("#site-header .mobile summary").click()
                page.wait_for_timeout(100)
                mobile_menu_state = page.locator("#site-header .mobile").evaluate("(el)=>({open:el.open,links:el.querySelectorAll('a').length,visible:getComputedStyle(el.querySelector('.mobile-links')).display!=='none'})")
                page.evaluate("window.scrollTo(0, 280)")
                page.wait_for_timeout(250)
                still_open = page.locator("#site-header .mobile").evaluate("(el)=>el.open")
                if not mobile_menu_state["open"] or not mobile_menu_state["visible"] or mobile_menu_state["links"] != 7 or not still_open: issues.append("Smart mobile menu did not stay visible while open")
                page.locator("#site-header .mobile summary").click()

            # Top button must appear after scrolling and smoothly return to top.
            page.evaluate("window.scrollTo(0, 680)")
            page.wait_for_timeout(350)
            top_visible = "is-visible" in (page.locator(".floating-top").get_attribute("class") or "")
            if not top_visible: issues.append("Back-to-top action did not appear after scrolling")

            if page_errors: issues.append("JavaScript page errors: "+str(page_errors[:4]))
            if console_errors: issues.append("Console errors: "+str(console_errors[:4]))
            qa["viewports"][label] = {
                "httpStatus": response.status if response else None,
                "layout": layout,
                "smartHeaderDownClass": header_down,
                "smartHeaderUpClass": header_up,
                "drawer": drawer_state,
                "mobileMenu": mobile_menu_state,
                "backToTopVisibleAfterScroll": top_visible,
                "pageErrors": page_errors,
                "consoleErrors": console_errors,
                "issues": issues
            }
            page.close()
        browser.close()
    failed = [name for name, result in qa["viewports"].items() if result["issues"]]
    if failed:
        qa["status"] = "needs_review"
        qa["failed_viewports"] = failed
    (artifacts / "footer-contact-ui-browser-qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FOOTER_CONTACT_UI_DEPLOYMENT=SUCCESS")
    print(json.dumps(deployment, ensure_ascii=False, indent=2))
    print("FOOTER_CONTACT_UI_BROWSER_QA=" + qa["status"].upper())
    print(json.dumps(qa, ensure_ascii=False, indent=2))
    return 0 if qa["status"] == "passed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
