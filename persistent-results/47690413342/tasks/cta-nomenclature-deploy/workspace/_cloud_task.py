from __future__ import annotations
import hashlib, io, json, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_SHA256 = "7ddcd4150d3d78b9890a8358eb1b89f7c2a2a540a5c5fbe4484404e3014ddc40"

api = SiteFilesApiClient.from_environment()
current_hash = api.hash("index.html")
if current_hash.get("sha256") != EXPECTED_SHA256:
    raise RuntimeError("Guarded update aborted: live index.html has changed since the audited version.")
before = api.read_bytes("index.html")
if hashlib.sha256(before).hexdigest() != EXPECTED_SHA256:
    raise RuntimeError("Guarded update aborted: SHA-256 does not match the reviewed homepage.")
html = before.decode("utf-8-sig")

old_banner = '<section class="banner"><div class="wrap banner-inner"><div><h2>Продайте оборудование быстро и выгодно</h2><p>Расскажите, что хотите продать — обсудим условия и следующий шаг.</p></div><a class="btn" href="mailto:zakaz@promskupka.ru?subject=Заявка%20на%20выкуп%20оборудования">Получить оценку →</a></div></section>'
if html.count(old_banner) != 1:
    raise RuntimeError("The reviewed CTA banner was not found exactly once.")
if 'id="nomenclature"' in html:
    raise RuntimeError("A nomenclature section already exists; refusing to insert a duplicate.")

new_banner = """<section class="banner" aria-label="Предложение о выкупе промышленного оборудования">
<div class="wrap banner-inner">
  <div class="banner-copy">
    <p class="banner-kicker"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 2.8v18.4M4 7.4l16 9.2M4 16.6l16-9.2M7.4 4l9.2 16M16.6 4l-9.2 16"/></svg>Выкуп промышленного оборудования по всей России</p>
    <h2>Продайте холодильное оборудование <span>выгодно — без хлопот с демонтажем и вывозом</span></h2>
    <p class="banner-lead">Оценим вашу технику, согласуем стоимость и организуем весь процесс: от демонтажа и погрузки до самовывоза. Вам не придётся искать бригаду, транспорт и самостоятельно разбирать оборудование.</p>
    <div class="banner-points">
      <span><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m5 12.5 4.2 4.2L19 7"/></svg>Оценка по фото или при осмотре</span>
      <span><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M3 7h11v10H3z"/><path d="M14 10h3.2l3.3 3.2V17H14z"/><circle cx="7" cy="18" r="1.5"/><circle cx="17.5" cy="18" r="1.5"/></svg>Демонтаж, погрузка и вывоз</span>
      <span><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="9"/><path d="m8 12.2 2.5 2.5 5.5-5.5"/></svg>Условия согласуем заранее</span>
    </div>
  </div>
  <div class="banner-offer">
    <div class="banner-offer-icon" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M7 9h.01M17 15h.01M12 8v8m2-6c0-1.1-.9-1.8-2-1.8S10 9.1 10 10s.9 1.5 2 1.5 2 .4 2 1.5-.9 1.8-2 1.8-2-.7-2-1.8"/></svg></div>
    <p class="banner-offer-label">Начните с простой заявки</p>
    <p class="banner-offer-copy">Пришлите название модели или фотографии оборудования — обсудим состояние и подготовим предложение по выкупу.</p>
    <a class="banner-action" href="mailto:zakaz@promskupka.ru?subject=Оценка%20промышленного%20холодильного%20оборудования&body=Здравствуйте!%20Прошу%20оценить%20оборудование.%0A%0AМодель%20и%20описание:%20%0AГород:%20%0AСостояние:%20%0AКонтактный%20телефон:%20">
      <span>Получить предложение</span>
      <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 12h15"/><path d="m13 6 6 6-6 6"/></svg>
    </a>
    <a class="banner-phone" href="tel:+79152925564"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M7 3.5h3l1.5 4-2 1.5a15 15 0 0 0 5.5 5.5l1.5-2 4 1.5v3c0 1.1-.9 2-2 2C10 19 5 14 5 5.5c0-1.1.9-2 2-2z"/></svg>+7 (915) 292-55-64</a>
    <span class="banner-offer-note">Обсудим вашу модель и дальнейшие действия</span>
  </div>
</div>
</section>"""

def icon(markup: str) -> str:
    return '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + markup + '</svg>'

series_groups = [
    {
        "title":"Серии ФУУ и ФУ",
        "description":"Обозначения моделей и исполнений из группы ФУУ / ФУ.",
        "codes":["ФУУ-40","ФУУ-80","ФУУ-200","ФУУ-350","ФУУ-400","ХМ-ФУУ80","ФУ 175"],
        "icon":'<path d="M12 3v18M3 12h18M5.6 5.6l12.8 12.8M18.4 5.6 5.6 18.4"/><circle cx="12" cy="12" r="4.2"/>'
    },
    {
        "title":"ХМ, ХМВ, МВТ и ФМВ",
        "description":"Маркировки холодильных машин и близких серий из исходного перечня.",
        "codes":["ХМ-22ФУ200","ХМ-22ФУУ400","ХМВ36","МВТ18","ФМВ18"],
        "icon":'<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 8h8v8H8zM2 12h2m16 0h2M12 2v2m0 16v2"/>'
    },
    {
        "title":"Серии ТХМВ и ТКФ",
        "description":"В перечне встречаются несколько типоразмеров и исполнений этих серий.",
        "codes":["10ТХМВ-2000","30ТХМВ-4000","ТХМВ-2000","ТХМВ-4000","10ТХМВ-8000","ТКФ-2000"],
        "icon":'<path d="M4 7h16M4 12h16M4 17h16"/><circle cx="8" cy="7" r="1.5"/><circle cx="16" cy="12" r="1.5"/><circle cx="10" cy="17" r="1.5"/>'
    },
    {
        "title":"ХТМФ, ШХТМ и ТХТМ",
        "description":"Группа обозначений, приведённая на старом сайте для холодильного оборудования.",
        "codes":["ХТМФ","ХТМФ-125-1000","ХТМФ-235М-2000","ХТМФ-248-4000","ХТМФ-348-4000","ШХТМ-1300","ТХТМ-2000"],
        "icon":'<path d="M12 3v18M4.2 7.5l15.6 9M4.2 16.5l15.6-9"/><circle cx="12" cy="12" r="3"/>'
    },
    {
        "title":"Серия МКТ",
        "description":"Оставили оба варианта записи индексов — с дефисом и без него, как в исходном списке.",
        "codes":["МКТ40","МКТ80","МКТ110","МКТ220","МКТ14","МКТ20","МКТ28","МКТ-40","МКТ-80","МКТ-110","МКТ-220","МКТ-280","МКТ-350"],
        "icon":'<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="3.2"/><path d="M12 2v3M12 19v3M2 12h3m14 0h3"/>'
    },
    {
        "title":"Серии ФМ, ФМВ и ФК",
        "description":"Включены основные обозначения из номенклатурного списка старого сайта.",
        "codes":["ФМ14","ФМВ25","ФМ22","ФМ45","ФМ90","ФК22","ФК45","ФК90"],
        "icon":'<path d="M4 19V5h16v14zM8 15V9m4 6V7m4 8v-4"/><path d="M2 22h20"/>'
    }
]
cards = []
for number, group in enumerate(series_groups, start=1):
    chips = "".join(f'<span class="nom-code">{code}</span>' for code in group["codes"])
    svg = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + group["icon"] + '</svg>'
    cards.append(
        '<article class="nom-card">'
        '<div class="nom-card-top">'
        f'<span class="nom-icon">{svg}</span>'
        f'<span class="nom-index">СЕРИЯ {number:02d}</span>'
        '</div>'
        f'<h3>{group["title"]}</h3>'
        f'<p>{group["description"]}</p>'
        f'<div class="nom-codes">{chips}</div>'
        '</article>'
    )

new_nomenclature = (
    '<section class="nomenclature-section" id="nomenclature">'
    '<div class="wrap">'
    '<div class="nom-heading">'
    '<p class="nom-kicker"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 5h16M4 12h16M4 19h10"/><circle cx="18" cy="19" r="2"/></svg>Заводские обозначения и модели</p>'
    '<h2>Номенклатуры и серии</h2>'
    '<p>Ниже собраны маркировки, которые были указаны на старом сайте. Сверьте обозначение с табличкой на корпусе — так мы быстрее определим модель и подготовим предложение по выкупу.</p>'
    '</div>'
    '<div class="nom-grid">'
    + "".join(cards) +
    '</div>'
    '<div class="nom-explainer">'
    '<span class="nom-explainer-icon"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6m-6 4h6"/><path d="m3 8 1.5 1.5L7 7"/></svg></span>'
    '<div><h3>Как разобраться в обозначении?</h3><p>Буквенная часть помогает определить семейство или серию, а цифры и дополнительные индексы уточняют конкретную модель и исполнение. Система маркировки у разных линеек отличается, поэтому точные характеристики мы сверяем по заводской табличке и фотографиям оборудования.</p></div>'
    '</div>'
    '<div class="nom-bottom-cta">'
    '<div class="nom-bottom-copy"><span class="nom-bottom-label">Не нашли свою модель?</span><h3>Это не повод отказываться от оценки</h3><p>Пришлите фото шильдика или всего агрегата. Рассмотрим и другие серии, модификации и промышленное холодильное оборудование.</p></div>'
    '<a class="nom-action" href="mailto:zakaz@promskupka.ru?subject=Оценка%20модели%20холодильного%20оборудования&body=Здравствуйте!%20Прошу%20оценить%20моё%20оборудование.%0A%0AОбозначение%20модели:%20%0AГород:%20%0AСостояние:%20%0AКонтакт:%20"><span>Отправить модель на оценку</span><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 12h15"/><path d="m13 6 6 6-6 6"/></svg></a>'
    '</div>'
    '</div>'
    '</section>'
)

# Insert the new section immediately after the refreshed CTA.
new_content = new_banner + new_nomenclature
html = html.replace(old_banner, new_content, 1)

css = r"""
/* Premium CTA banner */
.banner{position:relative;isolation:isolate;overflow:hidden;padding:76px 0;color:#f5fbff;background:radial-gradient(ellipse at 82% 18%,rgba(44,171,226,.32),transparent 36%),radial-gradient(ellipse at 8% 100%,rgba(8,127,195,.25),transparent 42%),linear-gradient(118deg,#041f39 0%,#073b70 54%,#07527c 100%)}
.banner:before{content:"";position:absolute;z-index:-1;inset:0;opacity:.19;background-image:linear-gradient(rgba(255,255,255,.12) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.12) 1px,transparent 1px);background-size:46px 46px;mask-image:linear-gradient(90deg,#000 0%,transparent 93%)}
.banner:after{content:"";position:absolute;z-index:-1;right:-180px;top:-250px;width:620px;height:620px;border:1px solid rgba(151,221,250,.22);border-radius:50%;box-shadow:0 0 0 34px rgba(151,221,250,.035),0 0 0 70px rgba(151,221,250,.025),0 0 0 112px rgba(151,221,250,.018);pointer-events:none}
.banner-inner{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(310px,.65fr);align-items:center;gap:52px;position:relative;z-index:1}
.banner-copy{max-width:760px}
.banner-kicker{display:inline-flex!important;align-items:center;gap:9px;margin:0 0 19px!important;padding:8px 13px;border:1px solid rgba(169,225,249,.3);border-radius:30px;color:#c5edff!important;background:rgba(255,255,255,.075);font-size:11px!important;font-weight:850;letter-spacing:1.05px;text-transform:uppercase}
.banner-kicker svg{width:16px;height:16px;stroke:#ffb33b;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.banner-copy h2{max-width:760px;margin:0;color:#fff;font-size:clamp(34px,4.1vw,53px);line-height:1.06;letter-spacing:-1.55px}
.banner-copy h2 span{color:#ffb13b}
.banner-copy .banner-lead{max-width:700px;margin:20px 0 0;color:#d4e8f6;font-size:16px;line-height:1.7}
.banner-points{display:flex;flex-wrap:wrap;gap:12px 22px;margin-top:27px}
.banner-points span{display:inline-flex;align-items:center;gap:8px;color:#f1f8fd;font-size:12px;font-weight:750}
.banner-points svg{width:19px;height:19px;flex:none;padding:3px;border-radius:50%;color:#0b4b73;background:#9bdcf6;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.banner-offer{position:relative;overflow:hidden;padding:29px 27px 25px;border:1px solid rgba(255,255,255,.45);border-radius:24px 8px 24px 8px;color:#123b60;background:linear-gradient(145deg,rgba(255,255,255,.97),rgba(231,246,254,.94));box-shadow:0 22px 60px rgba(0,13,31,.27)}
.banner-offer:before{content:"";position:absolute;right:-56px;top:-80px;width:190px;height:190px;border:1px solid rgba(8,127,195,.14);border-radius:50%;box-shadow:0 0 0 18px rgba(8,127,195,.035),0 0 0 39px rgba(8,127,195,.025);pointer-events:none}
.banner-offer-icon{position:relative;display:grid;place-items:center;width:52px;height:52px;margin-bottom:19px;border-radius:16px;color:#fff;background:linear-gradient(145deg,#0e9bd5,#07518a);box-shadow:0 8px 20px rgba(7,95,151,.22)}
.banner-offer-icon svg{width:27px;height:27px;stroke:currentColor;fill:none;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
.banner .banner-offer-label{position:relative;margin:0 0 7px;color:#087fc3;font-size:10px;font-weight:900;letter-spacing:1.25px;text-transform:uppercase}
.banner .banner-offer-copy{position:relative;margin:0 0 20px;color:#466780;font-size:13px;line-height:1.6}
.banner-action,.nom-action{position:relative;isolation:isolate;display:flex;align-items:center;justify-content:center;gap:12px;min-height:54px;padding:14px 19px;overflow:hidden;border:1px solid #ed8a12;border-radius:40px;color:#fff;text-align:center;text-decoration:none;background:linear-gradient(135deg,#ffb83d 0%,#f28a0a 58%,#e97800 100%);box-shadow:0 9px 22px rgba(226,122,0,.24);font-size:13px;font-weight:900;transition:transform .2s ease,box-shadow .2s ease,filter .2s ease}
.banner-action svg,.nom-action svg{position:relative;z-index:2;width:18px;height:18px;flex:none;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.banner-action span,.nom-action span{position:relative;z-index:2}
.banner-action:after,.nom-action:after{content:"";position:absolute;z-index:1;top:-50%;left:-85%;width:42%;height:200%;transform:skewX(-23deg);background:linear-gradient(90deg,transparent,rgba(255,255,255,.82),transparent);transition:left .68s cubic-bezier(.2,.7,.25,1);pointer-events:none}
.banner-action:hover,.nom-action:hover{transform:translateY(-3px);filter:saturate(1.08);box-shadow:0 14px 27px rgba(226,122,0,.34)}
.banner-action:hover:after,.nom-action:hover:after{left:145%}
.banner-phone{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:15px;color:#0a5688;text-decoration:none;font-size:14px;font-weight:900}
.banner-phone svg{width:17px;height:17px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.banner .banner-offer-note{display:block;margin-top:13px;color:#7890a2;text-align:center;font-size:10px}

/* Model nomenclature and series */
.nomenclature-section{position:relative;overflow:hidden;padding:82px 0 86px;background:radial-gradient(ellipse at 6% 10%,rgba(104,195,232,.16),transparent 32%),radial-gradient(ellipse at 95% 85%,rgba(8,127,195,.09),transparent 34%),linear-gradient(180deg,#f1f8fc 0%,#f8fbfd 58%,#edf6fb 100%)}
.nomenclature-section:before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.22;background-image:radial-gradient(#9cc7df 1px,transparent 1px);background-size:22px 22px;mask-image:linear-gradient(180deg,#000,transparent 60%)}
.nomenclature-section .wrap{position:relative;z-index:1}
.nom-heading{max-width:850px;margin:0 auto 34px;text-align:center}
.nom-kicker{display:inline-flex;align-items:center;gap:8px;margin:0 0 12px;color:#0a83bd;font-size:11px;font-weight:900;letter-spacing:1.35px;text-transform:uppercase}
.nom-kicker svg{width:17px;height:17px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.nom-heading h2{margin:0;color:#073b70;font-size:clamp(31px,3.8vw,45px);line-height:1.12;letter-spacing:-1.15px}
.nom-heading>p:last-child{max-width:760px;margin:14px auto 0;color:#59778d;font-size:14px;line-height:1.7}
.nom-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;align-items:stretch}
.nom-card{position:relative;display:flex;flex-direction:column;min-width:0;overflow:hidden;padding:22px 21px 20px;border:1px solid #d5e7f2;border-radius:19px;background:linear-gradient(155deg,#fff 0%,#fbfdff 100%);box-shadow:0 10px 28px rgba(7,59,112,.065);transition:transform .22s ease,border-color .22s ease,box-shadow .22s ease}
.nom-card:before{content:"";position:absolute;left:0;right:0;top:0;height:3px;background:linear-gradient(90deg,#0b8ac4,#72c8e9,#ffb13b);opacity:.88}
.nom-card:hover{transform:translateY(-4px);border-color:#a9d2e8;box-shadow:0 17px 37px rgba(7,59,112,.12)}
.nom-card-top{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:17px}
.nom-icon{display:grid;place-items:center;width:47px;height:47px;flex:none;border:1px solid #d1e9f6;border-radius:14px;color:#0a83bd;background:linear-gradient(145deg,#eff9fe,#dff1fa)}
.nom-icon svg{width:25px;height:25px;stroke:currentColor;fill:none;stroke-width:1.65;stroke-linecap:round;stroke-linejoin:round}
.nom-index{padding:6px 9px;border:1px solid #dcecf5;border-radius:30px;color:#6b879b;background:#f5fafe;font-size:9px;font-weight:900;letter-spacing:.8px}
.nom-card h3{margin:0;color:#073b70;font-size:18px;line-height:1.25;letter-spacing:-.25px}
.nom-card>p{min-height:40px;margin:8px 0 15px;color:#607d92;font-size:11px;line-height:1.55}
.nom-codes{display:flex;flex-wrap:wrap;align-content:flex-start;gap:7px;margin-top:auto}
.nom-code{display:inline-flex;align-items:center;min-height:29px;padding:6px 9px;border:1px solid #d8eaf4;border-radius:8px;color:#164e75;background:#f1f8fc;font-family:inherit;font-size:11px;font-weight:850;line-height:1.15;letter-spacing:.05px;overflow-wrap:anywhere}
.nom-explainer{display:flex;align-items:flex-start;gap:17px;margin-top:25px;padding:21px 23px;border:1px solid #cfe4f1;border-radius:17px;background:linear-gradient(105deg,rgba(224,243,252,.9),rgba(255,255,255,.95));box-shadow:0 8px 22px rgba(7,59,112,.045)}
.nom-explainer-icon{display:grid;place-items:center;width:43px;height:43px;flex:none;border-radius:13px;color:#fff;background:linear-gradient(145deg,#0c91ca,#07518a)}
.nom-explainer-icon svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.nom-explainer h3{margin:1px 0 5px;color:#073b70;font-size:15px}
.nom-explainer p{margin:0;color:#58768d;font-size:12px;line-height:1.65}
.nom-bottom-cta{display:flex;align-items:center;justify-content:space-between;gap:26px;margin-top:22px;padding:26px 28px;border:1px solid rgba(145,207,236,.28);border-radius:20px 8px 20px 8px;color:#fff;background:radial-gradient(ellipse at 85% 20%,rgba(37,161,211,.25),transparent 42%),linear-gradient(112deg,#052b4c,#073b70 65%,#07527c);box-shadow:0 16px 38px rgba(7,59,112,.13)}
.nom-bottom-copy{max-width:690px}
.nom-bottom-label{display:block;margin-bottom:7px;color:#ffbd55;font-size:10px;font-weight:900;letter-spacing:1.15px;text-transform:uppercase}
.nom-bottom-copy h3{margin:0;color:#fff;font-size:clamp(20px,2.4vw,27px);line-height:1.18}
.nom-bottom-copy p{margin:8px 0 0;color:#d0e7f4;font-size:12px;line-height:1.55}
.nom-action{min-width:250px;flex:none}
@media(max-width:1050px){
  .banner-inner{grid-template-columns:minmax(0,1fr) minmax(280px,.72fr);gap:28px}
  .banner{padding:64px 0}
  .nom-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:15px}
}
@media(max-width:760px){
  .banner{padding:45px 0}
  .banner-inner{grid-template-columns:1fr;gap:27px}
  .banner-copy h2{font-size:clamp(31px,7vw,41px);letter-spacing:-1px}
  .banner-copy .banner-lead{font-size:14px}
  .banner-points{display:grid;grid-template-columns:1fr;gap:11px;margin-top:21px}
  .banner-offer{padding:23px 20px;border-radius:19px 7px}
  .nomenclature-section{padding:58px 0 62px}
  .nom-heading{margin-bottom:26px}
  .nom-heading>p:last-child{font-size:13px}
  .nom-grid{grid-template-columns:1fr;gap:13px}
  .nom-card{padding:19px}
  .nom-card>p{min-height:0}
  .nom-bottom-cta{align-items:stretch;flex-direction:column;gap:18px;padding:22px}
  .nom-action{width:100%;min-width:0}
}
@media(max-width:480px){
  .banner{padding:38px 0}
  .banner-kicker{font-size:9px!important;letter-spacing:.7px}
  .banner-copy h2{font-size:31px}
  .banner-points span{font-size:11px}
  .nom-explainer{gap:12px;padding:17px}
  .nom-explainer-icon{width:38px;height:38px}
  .nom-code{font-size:10px;padding:6px 8px}
}
@media(prefers-reduced-motion:reduce){
  .banner-action,.nom-action,.nom-card{transition:none!important}
  .banner-action:after,.nom-action:after{transition:none!important}
}
"""
if html.count("</style>") != 1:
    raise RuntimeError("Expected one closing style tag.")
html = html.replace("</style>", css + "\n</style>", 1)

# Insertion and source preservation assertions.
if html.count('<section class="banner"') != 1 or html.count('id="nomenclature"') != 1:
    raise RuntimeError("CTA or nomenclature section count is incorrect.")
if html.index('<section class="banner"') > html.index('id="nomenclature"'):
    raise RuntimeError("Nomenclature section is not after the CTA.")
if html.index('id="nomenclature"') > html.index('id="process"'):
    raise RuntimeError("Nomenclature section must remain before the process section.")
if html.count('<article class="nom-card">') != 6:
    raise RuntimeError("Expected six nomenclature groups.")
all_codes = [
    "ФУУ-40","ФУУ-80","ФУУ-200","ФУУ-350","ФУУ-400","ХМ-ФУУ80","ФУ 175",
    "ХМ-22ФУ200","ХМ-22ФУУ400","ХМВ36","МВТ18","ФМВ18",
    "10ТХМВ-2000","30ТХМВ-4000","ТХМВ-2000","ТХМВ-4000","10ТХМВ-8000","ТКФ-2000",
    "ХТМФ","ХТМФ-125-1000","ХТМФ-235М-2000","ХТМФ-248-4000","ХТМФ-348-4000","ШХТМ-1300","ТХТМ-2000",
    "МКТ40","МКТ80","МКТ110","МКТ220","МКТ14","МКТ20","МКТ28","МКТ-40","МКТ-80","МКТ-110","МКТ-220","МКТ-280","МКТ-350",
    "ФМ14","ФМВ25","ФМ22","ФМ45","ФМ90","ФК22","ФК45","ФК90"
]
missing = [code for code in all_codes if f'>{code}<' not in html]
if missing:
    raise RuntimeError("A legacy nomenclature code is missing: " + ", ".join(missing))

new_bytes = html.encode("utf-8")
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"index-before.html").write_bytes(before)
(out/"index-after.html").write_bytes(new_bytes)

# Site Handler performs an automatic private backup and SHA-guarded atomic overwrite.
write_result = api.upload_file(
    "index.html",
    io.BytesIO(new_bytes),
    overwrite=True,
    expected_target_sha256=EXPECTED_SHA256,
    create_parents=False
)
verified = api.read_bytes("index.html")
after_sha = hashlib.sha256(verified).hexdigest()
if verified != new_bytes:
    raise RuntimeError("Post-write verification failed: live index.html differs from the intended bytes.")
if api.hash("index.html").get("sha256") != after_sha:
    raise RuntimeError("Site Handler hash verification failed after upload.")

report = {
    "status":"published_and_verified",
    "file":"index.html",
    "before_sha256":EXPECTED_SHA256,
    "after_sha256":after_sha,
    "before_bytes":len(before),
    "after_bytes":len(verified),
    "backup":write_result.get("backup"),
    "upload":write_result,
    "cta": {
        "strong_headline":"Продайте холодильное оборудование выгодно — без хлопот с демонтажем и вывозом",
        "dark_technical_background":True,
        "decorative_layers":True,
        "svg_icons":4,
        "email_cta":True,
        "phone_link":True
    },
    "nomenclature": {
        "id":"nomenclature",
        "position":"immediately_after_banner_before_process",
        "groups":len(series_groups),
        "code_count":len(all_codes),
        "codes_from_legacy_source_preserved":True,
        "explanatory_note":True,
        "mailto_order_button":True,
        "svg_icons":len(series_groups)+2
    },
    "database_modified":False
}
(out/"cta-nomenclature-deployment-report.json").write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
print("CTA_NOMENCLATURE_DEPLOYMENT=SUCCESS")
print(json.dumps(report,ensure_ascii=True,indent=2))

# Browser checks on desktop, tablet and mobile, including exact section order and button sheen.
qa_viewports = {}
with sync_playwright() as p:
    chrome_path = os.path.join(os.environ.get("ProgramFiles",r"C:\Program Files"),"Google","Chrome","Application","chrome.exe")
    browser = p.chromium.launch(executable_path=chrome_path,headless=True)
    for label,width,height,cols in [
        ("desktop",1440,1000,3),
        ("tablet",820,1000,2),
        ("mobile",390,844,1)
    ]:
        page = browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
        response = page.goto("https://prom-skupka.ru/",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_selector("#nomenclature .nom-card",timeout=20000)
        page.locator("#nomenclature .nom-card").last.scroll_into_view_if_needed()
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(250)
        info = page.evaluate("""() => {
          const banner=document.querySelector('.banner');
          const nom=document.querySelector('#nomenclature');
          const process=document.querySelector('#process');
          const grid=document.querySelector('.nom-grid');
          const action=document.querySelector('.banner-action');
          const nomAction=document.querySelector('.nom-action');
          return {
            bannerHeading:document.querySelector('.banner-copy h2')?.innerText || '',
            bannerBackground:getComputedStyle(banner).backgroundImage,
            bannerColumns:getComputedStyle(document.querySelector('.banner-inner')).gridTemplateColumns.split(' ').length,
            bannerButtonCount:document.querySelectorAll('.banner-action').length,
            bannerPhone:document.querySelector('.banner-phone')?.getAttribute('href'),
            nomenclatureCards:document.querySelectorAll('#nomenclature .nom-card').length,
            nomenclatureColumns:getComputedStyle(grid).gridTemplateColumns.split(' ').length,
            nomenclatureCodes:document.querySelectorAll('#nomenclature .nom-code').length,
            nomenclatureSvgs:document.querySelectorAll('#nomenclature svg').length,
            orderButtonCount:document.querySelectorAll('#nomenclature .nom-action').length,
            orderMailtoOk:nomAction?.getAttribute('href')?.startsWith('mailto:zakaz@promskupka.ru'),
            sectionOrder:banner.compareDocumentPosition(nom) & Node.DOCUMENT_POSITION_FOLLOWING ? (nom.compareDocumentPosition(process) & Node.DOCUMENT_POSITION_FOLLOWING ? 'banner-nomenclature-process' : 'incorrect') : 'incorrect',
            noOverflow:document.documentElement.scrollWidth <= innerWidth,
            scrollWidth:document.documentElement.scrollWidth,
            viewportWidth:innerWidth
          };
        }""")
        page.hover(".banner-action")
        page.wait_for_timeout(720)
        shine_banner = page.evaluate("""() => {
          const s=getComputedStyle(document.querySelector('.banner-action'),'::after');
          return {left:s.left,background:s.backgroundImage};
        }""")
        page.hover(".nom-action")
        page.wait_for_timeout(720)
        shine_nom = page.evaluate("""() => {
          const s=getComputedStyle(document.querySelector('.nom-action'),'::after');
          return {left:s.left,background:s.backgroundImage};
        }""")
        qa_viewports[label] = {
            "httpStatus":response.status if response else None,
            **info,
            "bannerHoverShine":shine_banner,
            "nomenclatureHoverShine":shine_nom
        }
        if label == "desktop":
            page.screenshot(path=str(out/"cta-nomenclature-desktop.png"),full_page=True)
        if label == "mobile":
            page.screenshot(path=str(out/"cta-nomenclature-mobile.png"),full_page=True)
        page.close()
    browser.close()

passed = True
for label,result in qa_viewports.items():
    expected_cols={"desktop":3,"tablet":2,"mobile":1}[label]
    passed = passed and (
        result["httpStatus"] == 200 and result["nomenclatureCards"] == 6 and
        result["nomenclatureColumns"] == expected_cols and
        result["nomenclatureCodes"] == 46 and result["orderButtonCount"] == 1 and
        result["orderMailtoOk"] is True and result["bannerButtonCount"] == 1 and
        result["bannerPhone"] == "tel:+79152925564" and
        result["sectionOrder"] == "banner-nomenclature-process" and result["noOverflow"] and
        "radial-gradient" in result["bannerBackground"] and
        "linear-gradient" in result["bannerHoverShine"]["background"] and
        "linear-gradient" in result["nomenclatureHoverShine"]["background"]
    )
qa = {"status":"passed" if passed else "needs_review","page_sha256":after_sha,"viewports":qa_viewports}
(out/"cta-nomenclature-browser-qa.json").write_text(json.dumps(qa,ensure_ascii=True,indent=2),encoding="utf-8")
print("CTA_NOMENCLATURE_BROWSER_QA=" + qa["status"])
print(json.dumps(qa,ensure_ascii=True,indent=2))
if not passed:
    raise RuntimeError("One or more CTA/nomenclature browser QA checks failed.")
