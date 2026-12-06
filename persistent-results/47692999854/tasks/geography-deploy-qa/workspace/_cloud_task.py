from __future__ import annotations

import hashlib
import html
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_SHA256 = "384ed5f90ac35bff4caa136f599ef06850e1606524c557f2a44961ce556a2bf4"

GROUPS = [
    ("Крупные города", [
        "Балашиха", "Химки", "Подольск", "Королёв", "Люберцы", "Мытищи",
        "Электросталь", "Коломна", "Одинцово", "Железнодорожный", "Серпухов",
        "Красногорск", "Орехово-Зуево", "Щёлково", "Сергиев Посад",
        "Жуковский", "Пушкино", "Ногинск", "Домодедово"
    ], "01"),
    ("Средние города", [
        "Раменское", "Долгопрудный", "Воскресенск", "Реутов", "Клин", "Лобня",
        "Дубна", "Егорьевск", "Ступино", "Павловский Посад", "Наро-Фоминск",
        "Дмитров", "Чехов", "Ивантеевка", "Видное", "Климовск", "Фрязино",
        "Лыткарино", "Солнечногорск"
    ], "02"),
    ("Малые города", [
        "Дзержинский", "Троицк", "Кашира", "Протвино", "Краснознаменск",
        "Котельники", "Истра", "Щербинка", "Юбилейный", "Шатура", "Можайск",
        "Ликино-Дулёво", "Луховицы", "Дедовск", "Красноармейск", "Озёры",
        "Зарайск", "Лосино-Петровский", "Волоколамск", "Электрогорск",
        "Кубинка", "Старая Купавна", "Куровское", "Хотьково", "Бронницы",
        "Черноголовка", "Рошаль", "Пущино", "Электроугли", "Апрелевка",
        "Московский", "Голицыно", "Звенигород", "Пересвет", "Руза", "Талдом",
        "Краснозаводск", "Яхрома"
    ], "03"),
]

all_cities = [city for _, cities, _ in GROUPS for city in cities]
if len(all_cities) != 76 or len(set(all_cities)) != 76:
    raise RuntimeError(f"City list integrity check failed: total={len(all_cities)}, unique={len(set(all_cities))}")

def city_group_html(title: str, cities: list[str], number: str, wide: bool = False) -> str:
    items = "".join(
        f'<li><span class="area-city-dot" aria-hidden="true"></span>{html.escape(city)}</li>'
        for city in cities
    )
    wide_class = " area-city-group-wide" if wide else ""
    list_class = " area-city-list-wide" if wide else ""
    return (
        f'<article class="area-city-group{wide_class}">'
        f'<div class="area-city-group-head"><div><span class="area-group-number">{number}</span>'
        f'<h4>{html.escape(title)}</h4></div><span class="area-city-count">{len(cities)} городов</span></div>'
        f'<ul class="area-city-list{list_class}">{items}</ul>'
        f'</article>'
    )

group_cards = "".join(
    city_group_html(title, cities, number, wide=(index == 2))
    for index, (title, cities, number) in enumerate(GROUPS)
)

new_section = f"""
<section class="service-area" id="geography" aria-labelledby="area-title">
  <div class="area-background-grid" aria-hidden="true"></div>
  <div class="wrap area-wrap">
    <div class="area-top">
      <div class="area-intro">
        <p class="area-kicker"><span class="area-kicker-dot"></span> География выездов · Московская область</p>
        <h2 id="area-title">Работаем в городах Московской области</h2>
        <p class="area-lead">Выезжаем для осмотра и оценки промышленного холодильного оборудования. Принимаем заявки по всем городам ниже — предварительную оценку можно начать по фотографиям и маркировке.</p>
        <div class="area-facts">
          <div class="area-fact area-fact-main"><strong>76</strong><span>городов в перечне</span></div>
          <div class="area-fact"><span class="area-fact-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/></svg></span><span>Выезд<br>на объект</span></div>
          <div class="area-fact"><span class="area-fact-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4z"/><path d="m7 15 3-3 2 2 3-4 2 2"/><circle cx="9" cy="9" r="1"/></svg></span><span>Оценка<br>по фото</span></div>
        </div>
      </div>
      <div class="area-map-visual" aria-label="Схематичная карта маршрутов выезда по Московской области">
        <div class="area-map-topline"><span>СХЕМА ВЫЕЗДОВ</span><span class="area-map-region"><i></i> МОСКОВСКАЯ ОБЛАСТЬ</span></div>
        <svg class="area-map-svg" viewBox="0 0 560 310" role="img" aria-hidden="true">
          <defs>
            <pattern id="area-map-dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1" fill="#9bd8f5" opacity=".27"/></pattern>
            <linearGradient id="area-route" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="#60d5f4"/><stop offset="1" stop-color="#ffb448"/></linearGradient>
            <filter id="area-glow"><feGaussianBlur stdDeviation="4" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
          </defs>
          <rect x="0" y="0" width="560" height="310" rx="18" fill="url(#area-map-dots)"/>
          <g fill="none" stroke="#75b9de" stroke-width="1.2" opacity=".22">
            <path d="M-20 92C63 28 126 36 183 74s98 39 150 7 110-49 247-12"/>
            <path d="M-12 139c67-36 128-34 180 2s96 53 157 27 131-61 248-24"/>
            <path d="M-18 205c71-54 140-53 207-7s101 57 164 30 125-40 224-8"/>
            <path d="M45 328c44-76 91-107 149-97s103 61 164 36 93-71 167-83"/>
            <path d="M100-20c-5 72 24 112 83 145s85 77 82 206"/>
            <path d="M320-16c-29 69-16 121 34 157s66 87 57 191"/>
          </g>
          <g fill="none" stroke="url(#area-route)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" filter="url(#area-glow)" opacity=".92">
            <path d="M64 226C102 199 119 165 166 157s73 31 117 11 67-70 118-63 66 40 104 8"/>
            <path d="M91 68c36 36 56 52 102 53s72 47 110 75 82 19 113 48 65 23 98 7"/>
            <path d="M170 273c35-45 67-55 106-39s65 6 90-26 52-45 105-43"/>
          </g>
          <g fill="#0c4770" stroke="#79d8f2" stroke-width="2">
            <circle cx="64" cy="226" r="7"/><circle cx="166" cy="157" r="6"/>
            <circle cx="283" cy="168" r="7"/><circle cx="401" cy="105" r="7"/>
            <circle cx="505" cy="113" r="6"/><circle cx="91" cy="68" r="6"/>
            <circle cx="303" cy="196" r="6"/><circle cx="416" cy="244" r="7"/>
            <circle cx="170" cy="273" r="5"/><circle cx="471" cy="165" r="5"/>
          </g>
          <g fill="#fff" opacity=".9">
            <circle cx="64" cy="226" r="2.2"/><circle cx="166" cy="157" r="2"/>
            <circle cx="283" cy="168" r="2.2"/><circle cx="401" cy="105" r="2.2"/>
            <circle cx="505" cy="113" r="2"/><circle cx="91" cy="68" r="2"/>
            <circle cx="303" cy="196" r="2"/><circle cx="416" cy="244" r="2.2"/>
            <circle cx="170" cy="273" r="1.8"/><circle cx="471" cy="165" r="1.8"/>
          </g>
          <g fill="none" stroke="#ffb448" stroke-width="1.5" opacity=".82">
            <circle cx="283" cy="168" r="17"/><circle cx="401" cy="105" r="17"/><circle cx="64" cy="226" r="15"/>
          </g>
        </svg>
        <div class="area-map-legend"><span><i class="area-legend-route"></i> Маршруты выезда</span><span><i class="area-legend-point"></i> Города региона</span></div>
      </div>
    </div>

    <div class="area-service-grid" aria-label="Услуги при работе в городах Московской области">
      <article class="area-service-card">
        <span class="area-service-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/></svg></span>
        <span><strong>Выезд и осмотр</strong><small>Согласуем выезд на объект и осмотр оборудования.</small></span>
      </article>
      <article class="area-service-card">
        <span class="area-service-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4z"/><path d="m7 15 3-3 2 2 3-4 2 2"/><circle cx="9" cy="9" r="1"/></svg></span>
        <span><strong>Предварительная оценка</strong><small>Уточним модель и состояние по фото и заводской табличке.</small></span>
      </article>
      <article class="area-service-card">
        <span class="area-service-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7h11v10H3z"/><path d="M14 10h3.5l3.5 3.5V17h-7z"/><circle cx="7" cy="18" r="1.6"/><circle cx="18" cy="18" r="1.6"/></svg></span>
        <span><strong>Демонтаж и вывоз</strong><small>Обсудим порядок работ, погрузку и логистику заранее.</small></span>
      </article>
    </div>

    <div class="area-cities-panel">
      <div class="area-cities-heading">
        <div><p class="area-cities-kicker">ОХВАТ РЕГИОНА</p><h3>Города, в которых мы работаем</h3></div>
        <p>Найдите свой город в списке и отправьте заявку на оценку оборудования.</p>
      </div>
      <div class="area-city-groups">
        {group_cards}
      </div>
      <div class="area-bottom-cta">
        <div class="area-bottom-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v14H4z"/><path d="m4 7 8 6 8-6"/></svg></div>
        <div class="area-bottom-copy"><span>ЕСТЬ ОБОРУДОВАНИЕ В ОДНОМ ИЗ ЭТИХ ГОРОДОВ?</span><h4>Отправьте город и фотографии — начнём с оценки</h4><p>Уточним модель, состояние и согласуем дальнейшие действия и выезд.</p></div>
        <a class="area-bottom-button" href="mailto:zakaz@promskupka.ru?subject=Оценка%20холодильного%20оборудования%20в%20Московской%20области&amp;body=Здравствуйте!%20Прошу%20оценить%20оборудование.%0AГород:%20%0AМодель:%20%0AСостояние:%20%0AФотографии%20и%20дополнительная%20информация:%20">Оценить оборудование<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15"/><path d="m13 6 6 6-6 6"/></svg></a>
      </div>
      <p class="area-footnote">Выезд, осмотр, условия демонтажа и вывоза согласуем индивидуально до начала работ.</p>
    </div>
  </div>
</section>
"""

css = r"""
/* Service geography — distinctive map-inspired region section */
.service-area{position:relative;isolation:isolate;overflow:hidden;padding:82px 0 86px;color:#eaf6ff;background:radial-gradient(ellipse at 82% 8%,rgba(28,145,194,.24),transparent 34%),radial-gradient(ellipse at 8% 92%,rgba(11,94,151,.27),transparent 38%),linear-gradient(132deg,#041d35 0%,#073b70 54%,#064c73 100%)}
.service-area:before{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;opacity:.34;background-image:linear-gradient(rgba(140,198,226,.13) 1px,transparent 1px),linear-gradient(90deg,rgba(140,198,226,.13) 1px,transparent 1px);background-size:58px 58px;mask-image:linear-gradient(120deg,#000 0%,rgba(0,0,0,.7) 48%,transparent 100%)}
.service-area:after{content:"";position:absolute;z-index:-1;width:700px;height:700px;right:-340px;top:15%;border:1px solid rgba(126,199,230,.12);border-radius:50%;box-shadow:0 0 0 38px rgba(126,199,230,.035),0 0 0 78px rgba(126,199,230,.025),0 0 0 120px rgba(126,199,230,.018);pointer-events:none}
.area-wrap{position:relative;z-index:1}
.area-top{display:grid;grid-template-columns:minmax(0,1.08fr) minmax(340px,.92fr);align-items:center;gap:46px}
.area-intro{max-width:660px}
.area-kicker{display:flex;align-items:center;gap:10px;margin:0 0 15px;color:#91daf0;font-size:10px;font-weight:900;letter-spacing:1.55px;text-transform:uppercase}
.area-kicker-dot{width:8px;height:8px;border-radius:50%;background:#ffb13b;box-shadow:0 0 0 5px rgba(255,177,59,.13),0 0 15px rgba(255,177,59,.7)}
.area-intro h2{max-width:630px;color:#fff;font-size:clamp(32px,4vw,47px);line-height:1.08;letter-spacing:-1.4px}
.area-lead{max-width:620px;margin:17px 0 0;color:#d0e4f2;font-size:14px;line-height:1.75}
.area-facts{display:flex;flex-wrap:wrap;align-items:stretch;gap:11px;margin-top:27px}
.area-fact{display:flex;align-items:center;gap:10px;min-height:60px;padding:10px 14px;border:1px solid rgba(167,213,236,.2);border-radius:13px;background:rgba(255,255,255,.065);box-shadow:inset 0 1px rgba(255,255,255,.07);color:#eaf6ff;font-size:11px;font-weight:750;line-height:1.25}
.area-fact-main{min-width:132px;gap:11px}
.area-fact-main strong{color:#ffb23e;font-size:31px;line-height:1;letter-spacing:-1px}
.area-fact-main span{max-width:70px;color:#c5dbea}
.area-fact-icon{display:grid;place-items:center;width:32px;height:32px;flex:none;border-radius:10px;color:#8bdcf2;background:rgba(84,181,222,.14)}
.area-fact-icon svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.area-map-visual{position:relative;min-width:0;min-height:300px;padding:15px 17px 13px;overflow:hidden;border:1px solid rgba(164,216,240,.25);border-radius:22px;background:linear-gradient(145deg,rgba(9,65,103,.82),rgba(4,34,61,.88));box-shadow:0 24px 60px rgba(0,12,25,.22),inset 0 1px rgba(255,255,255,.11)}
.area-map-visual:before{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at 50% 45%,rgba(48,157,200,.18),transparent 65%)}
.area-map-topline,.area-map-legend{position:relative;z-index:1;display:flex;align-items:center;justify-content:space-between;gap:12px}
.area-map-topline{color:#9bc9df;font-size:9px;font-weight:900;letter-spacing:1.2px}
.area-map-region{display:flex;align-items:center;gap:7px;color:#d1e6f2;font-size:8px;letter-spacing:.8px}
.area-map-region i{width:7px;height:7px;border-radius:50%;background:#ffb13b;box-shadow:0 0 10px #ffb13b}
.area-map-svg{position:relative;z-index:1;display:block;width:100%;height:auto;max-height:245px;margin:5px auto 0}
.area-map-legend{justify-content:flex-start;gap:20px;padding:8px 4px 0;color:#b8d2e2;font-size:9px;font-weight:700}
.area-map-legend span{display:flex;align-items:center;gap:7px}
.area-legend-route{width:18px;height:3px;border-radius:4px;background:linear-gradient(90deg,#61d5f4,#ffb448)}
.area-legend-point{width:7px;height:7px;border:1.5px solid #7bdaf1;border-radius:50%;box-shadow:0 0 0 3px rgba(123,218,241,.12)}
.area-service-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px;margin:30px 0 29px}
.area-service-card{display:flex;align-items:center;gap:13px;min-width:0;min-height:84px;padding:16px 18px;border:1px solid rgba(157,209,234,.2);border-radius:15px;background:rgba(255,255,255,.075);box-shadow:inset 0 1px rgba(255,255,255,.06);backdrop-filter:blur(8px)}
.area-service-icon{display:grid;place-items:center;width:43px;height:43px;flex:none;border:1px solid rgba(134,211,239,.23);border-radius:13px;color:#8adcf3;background:rgba(53,150,194,.16)}
.area-service-icon svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.area-service-card strong{display:block;color:#fff;font-size:13px;line-height:1.3}
.area-service-card small{display:block;margin-top:5px;color:#c0d8e8;font-size:10px;line-height:1.45}
.area-cities-panel{padding:30px;border:1px solid #d5e8f4;border-radius:25px;color:#123b60;background:linear-gradient(145deg,#fbfdff 0%,#edf6fc 100%);box-shadow:0 25px 60px rgba(0,13,28,.2)}
.area-cities-heading{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;margin-bottom:20px}
.area-cities-kicker{margin:0 0 7px;color:#e58a12;font-size:9px;font-weight:900;letter-spacing:1.45px}
.area-cities-heading h3{margin:0;color:#073b70;font-size:clamp(21px,2.4vw,29px);line-height:1.15;letter-spacing:-.6px}
.area-cities-heading>p{max-width:350px;margin:0;color:#698297;font-size:11px;line-height:1.6;text-align:right}
.area-city-groups{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}
.area-city-group{min-width:0;padding:17px 17px 15px;border:1px solid #d9e9f3;border-radius:15px;background:rgba(255,255,255,.82)}
.area-city-group-wide{grid-column:1/-1}
.area-city-group-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px}
.area-city-group-head>div{display:flex;align-items:center;gap:10px;min-width:0}
.area-group-number{display:grid;place-items:center;width:27px;height:27px;flex:none;border-radius:9px;color:#fff;background:linear-gradient(145deg,#0b8dca,#075487);font-size:9px;font-weight:900}
.area-city-group h4{margin:0;color:#0a3f6b;font-size:13px;font-weight:900;line-height:1.25}
.area-city-count{flex:none;padding:5px 8px;border:1px solid #dcebf4;border-radius:20px;color:#668399;background:#f6fafc;font-size:9px;font-weight:800}
.area-city-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 12px;margin:0;padding:0;list-style:none}
.area-city-group-wide .area-city-list{grid-template-columns:repeat(5,minmax(0,1fr))}
.area-city-list li{display:flex;align-items:center;gap:7px;min-width:0;padding:5px 7px;border-radius:7px;color:#355b78;font-size:10px;font-weight:650;line-height:1.3;overflow-wrap:anywhere;transition:background .16s ease,color .16s ease}
.area-city-list li:hover{color:#075b91;background:#e8f4fb}
.area-city-dot{width:5px;height:5px;flex:none;border-radius:50%;background:#0b8cc5;box-shadow:0 0 0 3px rgba(11,140,197,.1)}
.area-bottom-cta{display:flex;align-items:center;gap:15px;margin-top:20px;padding:20px 21px;border:1px solid rgba(145,207,236,.25);border-radius:16px;color:#fff;background:radial-gradient(ellipse at 85% 20%,rgba(37,161,211,.25),transparent 42%),linear-gradient(112deg,#052b4c,#073b70 65%,#07527c)}
.area-bottom-icon{display:grid;place-items:center;width:43px;height:43px;flex:none;border:1px solid rgba(160,218,241,.25);border-radius:13px;color:#9be2f5;background:rgba(255,255,255,.08)}
.area-bottom-icon svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.area-bottom-copy{flex:1;min-width:0}
.area-bottom-copy>span{display:block;margin-bottom:5px;color:#ffbf62;font-size:8px;font-weight:900;letter-spacing:1.2px}
.area-bottom-copy h4{margin:0;color:#fff;font-size:15px;line-height:1.3}
.area-bottom-copy p{margin:5px 0 0;color:#c4dbe9;font-size:10px;line-height:1.5}
.area-bottom-button{position:relative;isolation:isolate;display:inline-flex;align-items:center;justify-content:center;gap:9px;min-height:45px;padding:11px 16px;overflow:hidden;border:1px solid #f6a32c;border-radius:30px;color:#173c5b;background:linear-gradient(135deg,#ffc15c,#f28a0a);box-shadow:0 8px 19px rgba(0,12,25,.2);font-size:11px;font-weight:900;text-decoration:none;white-space:nowrap;transition:transform .18s ease,box-shadow .18s ease}
.area-bottom-button:after{content:"";position:absolute;z-index:0;top:-45%;left:-85%;width:43%;height:190%;transform:skewX(-23deg);background:linear-gradient(90deg,transparent,rgba(255,255,255,.8),transparent);transition:left .62s cubic-bezier(.2,.7,.25,1);pointer-events:none}
.area-bottom-button:hover{transform:translateY(-2px);box-shadow:0 11px 23px rgba(0,12,25,.28)}
.area-bottom-button:hover:after{left:145%}
.area-bottom-button svg{position:relative;z-index:1;width:15px;height:15px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.area-bottom-button{z-index:1}
.area-footnote{margin:12px 0 0;color:#7a92a5;font-size:9px;line-height:1.5;text-align:center}
@media(max-width:1050px){
  .area-top{grid-template-columns:minmax(0,1fr) minmax(290px,.85fr);gap:26px}
  .area-city-group-wide .area-city-list{grid-template-columns:repeat(4,minmax(0,1fr))}
  .area-cities-panel{padding:25px}
}
@media(max-width:800px){
  .service-area{padding:62px 0 66px}
  .area-top{grid-template-columns:1fr;gap:25px}
  .area-intro{max-width:720px}
  .area-map-visual{min-height:250px}
  .area-map-svg{max-height:220px}
  .area-service-grid{gap:9px}
  .area-service-card{padding:13px 12px;gap:10px}
  .area-service-icon{width:38px;height:38px}
  .area-city-group-wide .area-city-list{grid-template-columns:repeat(3,minmax(0,1fr))}
}
@media(max-width:620px){
  .service-area{padding:52px 0 55px}
  .area-intro h2{font-size:clamp(29px,8vw,38px)}
  .area-lead{font-size:12px}
  .area-facts{gap:7px}
  .area-fact{min-height:55px;padding:8px 10px;font-size:10px}
  .area-fact-main{min-width:110px}
  .area-fact-main strong{font-size:27px}
  .area-map-visual{padding:12px 12px 10px;border-radius:17px}
  .area-map-svg{max-height:190px}
  .area-service-grid{grid-template-columns:1fr;margin:22px 0}
  .area-service-card{min-height:72px;padding:12px 14px}
  .area-cities-panel{padding:17px 13px;border-radius:18px}
  .area-cities-heading{display:block;margin-bottom:15px}
  .area-cities-heading>p{margin-top:7px;text-align:left}
  .area-city-groups{grid-template-columns:1fr;gap:10px}
  .area-city-group{padding:14px 12px 12px}
  .area-city-group-wide{grid-column:auto}
  .area-city-group-wide .area-city-list{grid-template-columns:repeat(2,minmax(0,1fr))}
  .area-city-list{gap:5px 7px}
  .area-city-list li{padding:5px 4px;font-size:10px}
  .area-bottom-cta{display:grid;grid-template-columns:40px minmax(0,1fr);gap:10px;padding:15px 13px}
  .area-bottom-icon{width:38px;height:38px}
  .area-bottom-copy h4{font-size:13px}
  .area-bottom-button{grid-column:1/-1;width:100%;min-height:44px}
}
@media(max-width:360px){
  .area-city-list{grid-template-columns:1fr}
  .area-city-group-wide .area-city-list{grid-template-columns:1fr}
  .area-facts{align-items:stretch}
  .area-fact{flex:1}
}
@media(prefers-reduced-motion:reduce){
  .area-city-list li,.area-bottom-button,.area-bottom-button:after{transition:none!important}
}
"""

def main() -> int:
    artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    artifacts.mkdir(parents=True, exist_ok=True)
    api = SiteFilesApiClient.from_environment()

    handler = api.handler_capabilities()
    ping = api.ping()
    capabilities = api.capabilities(refresh=True)
    features = capabilities.get("features", {}) if isinstance(capabilities, dict) else {}
    if not isinstance(features, dict):
        features = {}
    preflight = {
        "handler_version": (
            handler.get("capabilities", {}).get("handler", {}).get("version")
            if isinstance(handler, dict) else None
        ),
        "site_files_api_reachable": isinstance(ping, dict),
        "database_configured": features.get("database") is True,
        "features": sorted(name for name, enabled in features.items() if enabled is True),
        "credentials_emitted": False,
        "database_modified": False,
        "site_files_modified": False,
    }
    (artifacts / "geography-preflight.json").write_text(json.dumps(preflight, ensure_ascii=False, indent=2), encoding="utf-8")
    if not preflight["site_files_api_reachable"]:
        raise RuntimeError("Site Files API is not reachable; deployment stopped.")
    if features.get("resumable_upload") is not True:
        raise RuntimeError("Site Handler does not advertise resumable_upload; deployment stopped.")

    remote_before = api.read_bytes("index.html")
    before_sha = hashlib.sha256(remote_before).hexdigest()
    before_text = remote_before.decode("utf-8-sig")
    (artifacts / "index-before.html").write_bytes(remote_before)

    if before_sha != EXPECTED_SHA256:
        report = {
            "status": "conflict_stopped",
            "expected_sha256": EXPECTED_SHA256,
            "actual_sha256": before_sha,
            "database_modified": False,
            "site_files_modified": False,
        }
        (artifacts / "geography-deployment-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        raise RuntimeError(f"index.html SHA-256 changed; expected {EXPECTED_SHA256}, got {before_sha}. No site write was attempted.")

    if 'id="geography"' in before_text or "/* Service geography — distinctive map-inspired region section */" in before_text:
        raise RuntimeError("The geography section marker already exists; no duplicate insertion was attempted.")
    process_anchor = '<section class="section process" id="process">'
    style_anchor = "</style>"
    if before_text.count(process_anchor) != 1 or before_text.count(style_anchor) != 1:
        raise RuntimeError("Expected unique process/style insertion anchors were not found; no site write was attempted.")
    if before_text.count('id="nomenclature"') != 1:
        raise RuntimeError("Expected exactly one nomenclature section; no site write was attempted.")

    after_text = before_text.replace(style_anchor, css + "\n" + style_anchor, 1)
    after_text = after_text.replace(process_anchor, new_section + "\n" + process_anchor, 1)
    if not (after_text.index('id="nomenclature"') < after_text.index('id="geography"') < after_text.index('id="process"')):
        raise RuntimeError("Section order validation failed before upload.")
    if after_text.count('class="area-city-dot"') != 0:
        raise RuntimeError("Unexpected city marker template condition.")
    if sum(after_text.count(html.escape(city)) for city in all_cities) < len(all_cities):
        raise RuntimeError("Not all city names are present in generated HTML.")
    (artifacts / "index-after.html").write_text(after_text, encoding="utf-8")

    upload = api.upload_file(
        "index.html",
        artifacts / "index-after.html",
        overwrite=True,
        expected_target_sha256=EXPECTED_SHA256,
    )
    post_hash = api.hash("index.html")
    post_sha = post_hash.get("sha256") if isinstance(post_hash, dict) else None
    post_bytes = api.read_bytes("index.html")
    readback_sha = hashlib.sha256(post_bytes).hexdigest()
    if upload.get("committed") is not True or post_sha != hashlib.sha256(after_text.encode("utf-8")).hexdigest() or readback_sha != post_sha:
        raise RuntimeError("Post-upload hash/readback verification failed.")

    report = {
        "status": "published",
        "file": "index.html",
        "before_sha256": before_sha,
        "after_sha256": post_sha,
        "before_bytes": len(remote_before),
        "after_bytes": len(post_bytes),
        "upload": upload,
        "section": {
            "id": "geography",
            "position": "immediately_after_nomenclature_before_process",
            "city_group_counts": [len(group[1]) for group in GROUPS],
            "city_count": len(all_cities),
            "unique_city_count": len(set(all_cities)),
            "services_highlighted": ["Выезд и осмотр", "Предварительная оценка по фото", "Демонтаж и вывоз"],
            "schematic_map_svg": True,
            "mailto_cta": True,
        },
        "database_modified": False,
    }
    (artifacts / "geography-deployment-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # Browser QA against the published page at desktop, tablet and phone widths.
    from playwright.sync_api import sync_playwright

    viewports = {
        "desktop": {"width": 1440, "height": 1100},
        "tablet": {"width": 820, "height": 1180},
        "mobile": {"width": 390, "height": 844},
    }
    expected_cities = all_cities
    qa = {"status": "passed", "page_sha256": post_sha, "viewports": {}}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for name, viewport in viewports.items():
            page = browser.new_page(viewport=viewport, device_scale_factor=1)
            response = page.goto("https://prom-skupka.ru/?geography-qa=20261206", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#geography .area-city-list li", timeout=30000)
            page.wait_for_timeout(500)
            data = page.evaluate("""() => {
              const section = document.querySelector('#geography');
              const nom = document.querySelector('#nomenclature');
              const process = document.querySelector('#process');
              const cityItems = [...section.querySelectorAll('.area-city-list li')];
              const cities = cityItems.map(el => el.textContent.trim());
              const groups = [...section.querySelectorAll('.area-city-group')].map(el => el.querySelectorAll('.area-city-list li').length);
              const cityGrid = section.querySelector('.area-city-groups');
              const styles = getComputedStyle(section);
              const cta = section.querySelector('.area-bottom-button');
              return {
                title: section.querySelector('h2')?.textContent.trim(),
                citiesCount: cities.length,
                uniqueCitiesCount: new Set(cities).size,
                groups,
                cities,
                sectionOrder: nom && process && nom.compareDocumentPosition(section) & Node.DOCUMENT_POSITION_FOLLOWING && section.compareDocumentPosition(process) & Node.DOCUMENT_POSITION_FOLLOWING,
                serviceCards: section.querySelectorAll('.area-service-card').length,
                mapSvg: !!section.querySelector('.area-map-svg'),
                mapVisible: section.querySelector('.area-map-visual').getBoundingClientRect().width > 0,
                cityGridColumns: getComputedStyle(cityGrid).gridTemplateColumns,
                ctaHref: cta?.getAttribute('href'),
                backgroundImage: styles.backgroundImage,
                backgroundColor: styles.backgroundColor,
                scrollWidth: document.documentElement.scrollWidth,
                viewportWidth: window.innerWidth
              };
            }""")
            screenshot_path = artifacts / f"geography-{name}.png"
            page.screenshot(path=str(screenshot_path), full_page=True, animations="disabled")
            issues = []
            if response is None or response.status != 200:
                issues.append(f"HTTP status {response.status if response else 'no response'}")
            if data.get("citiesCount") != 76 or data.get("uniqueCitiesCount") != 76:
                issues.append(f"city count/uniqueness: {data.get('citiesCount')}/{data.get('uniqueCitiesCount')}")
            if data.get("groups") != [19, 19, 38]:
                issues.append(f"group counts: {data.get('groups')}")
            if data.get("serviceCards") != 3 or not data.get("mapSvg") or not data.get("mapVisible"):
                issues.append("map or service feature cards missing")
            if not data.get("ctaHref", "").startswith("mailto:zakaz@promskupka.ru"):
                issues.append("assessment CTA mailto is incorrect")
            if data.get("scrollWidth", 0) > data.get("viewportWidth", 0):
                issues.append("horizontal page overflow")
            if not data.get("sectionOrder"):
                issues.append("geography section order incorrect")
            expected_set = set(expected_cities)
            actual_set = set(data.get("cities", []))
            if actual_set != expected_set:
                issues.append(f"city names mismatch: missing={sorted(expected_set-actual_set)}, unexpected={sorted(actual_set-expected_set)}")
            qa["viewports"][name] = {
                "httpStatus": response.status if response else None,
                "result": data,
                "issues": issues,
                "screenshot": screenshot_path.name,
            }
            page.close()
        browser.close()

    failed = [name for name, item in qa["viewports"].items() if item["issues"]]
    if failed:
        qa["status"] = "needs_review"
        qa["failed_viewports"] = failed
    (artifacts / "geography-browser-qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    print("GEOGRAPHY_DEPLOYMENT=" + report["status"].upper())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("GEOGRAPHY_BROWSER_QA=" + qa["status"].upper())
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "result" or vv.get("citiesCount") is not None} for k, v in qa["viewports"].items()}, ensure_ascii=False, indent=2))
    return 0 if qa["status"] == "passed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
