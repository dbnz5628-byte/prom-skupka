import os, sys, json, re, hashlib, subprocess, shutil, tempfile, time
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
from playwright.sync_api import sync_playwright
GEO_PARTIAL = "<?php\n$geoCityData = <<<'GEO_CITIES'\n[\n  {\n    \"title\": \"Крупные города\",\n    \"cities\": [\n      {\n        \"name\": \"Балашиха\",\n        \"href\": \"/balashiha/\"\n      },\n      {\n        \"name\": \"Химки\",\n        \"href\": \"/himki/\"\n      },\n      {\n        \"name\": \"Подольск\",\n        \"href\": \"/podolsk/\"\n      },\n      {\n        \"name\": \"Королёв\",\n        \"href\": \"/korolev/\"\n      },\n      {\n        \"name\": \"Люберцы\",\n        \"href\": \"/lyubertsy/\"\n      },\n      {\n        \"name\": \"Мытищи\",\n        \"href\": \"/mytishchi/\"\n      },\n      {\n        \"name\": \"Электросталь\",\n        \"href\": \"/elektrostal/\"\n      },\n      {\n        \"name\": \"Коломна\",\n        \"href\": \"/kolomna/\"\n      },\n      {\n        \"name\": \"Одинцово\",\n        \"href\": \"/odintsovo/\"\n      },\n      {\n        \"name\": \"Железнодорожный\",\n        \"href\": \"/zheleznodorozhnyy/\"\n      },\n      {\n        \"name\": \"Серпухов\",\n        \"href\": \"/serpuhov/\"\n      },\n      {\n        \"name\": \"Красногорск\",\n        \"href\": \"/krasnogorsk/\"\n      },\n      {\n        \"name\": \"Орехово-Зуево\",\n        \"href\": \"/orehovo-zuevo/\"\n      },\n      {\n        \"name\": \"Щёлково\",\n        \"href\": \"/shchelkovo/\"\n      },\n      {\n        \"name\": \"Сергиев Посад\",\n        \"href\": \"/sergiev-posad/\"\n      },\n      {\n        \"name\": \"Жуковский\",\n        \"href\": \"/zhukovskiy/\"\n      },\n      {\n        \"name\": \"Пушкино\",\n        \"href\": \"/pushkino/\"\n      },\n      {\n        \"name\": \"Ногинск\",\n        \"href\": \"/noginsk/\"\n      },\n      {\n        \"name\": \"Домодедово\",\n        \"href\": \"/domodedovo/\"\n      }\n    ]\n  },\n  {\n    \"title\": \"Средние города\",\n    \"cities\": [\n      {\n        \"name\": \"Раменское\",\n        \"href\": \"/ramenskoe/\"\n      },\n      {\n        \"name\": \"Долгопрудный\",\n        \"href\": \"/dolgoprudnyy/\"\n      },\n      {\n        \"name\": \"Воскресенск\",\n        \"href\": \"/voskresensk/\"\n      },\n      {\n        \"name\": \"Реутов\",\n        \"href\": \"/reutov/\"\n      },\n      {\n        \"name\": \"Клин\",\n        \"href\": \"/klin/\"\n      },\n      {\n        \"name\": \"Лобня\",\n        \"href\": \"/lobnya/\"\n      },\n      {\n        \"name\": \"Дубна\",\n        \"href\": \"/dubna/\"\n      },\n      {\n        \"name\": \"Егорьевск\",\n        \"href\": \"/egorevsk/\"\n      },\n      {\n        \"name\": \"Ступино\",\n        \"href\": \"/stupino/\"\n      },\n      {\n        \"name\": \"Павловский Посад\",\n        \"href\": \"/pavlovskiy-posad/\"\n      },\n      {\n        \"name\": \"Наро-Фоминск\",\n        \"href\": \"/naro-fominsk/\"\n      },\n      {\n        \"name\": \"Дмитров\",\n        \"href\": \"/dmitrov/\"\n      },\n      {\n        \"name\": \"Чехов\",\n        \"href\": \"/chehov/\"\n      },\n      {\n        \"name\": \"Ивантеевка\",\n        \"href\": \"/ivanteevka/\"\n      },\n      {\n        \"name\": \"Видное\",\n        \"href\": \"/vidnoe/\"\n      },\n      {\n        \"name\": \"Климовск\",\n        \"href\": \"/klimovsk/\"\n      },\n      {\n        \"name\": \"Фрязино\",\n        \"href\": \"/fryazino/\"\n      },\n      {\n        \"name\": \"Лыткарино\",\n        \"href\": \"/lytkarino/\"\n      },\n      {\n        \"name\": \"Солнечногорск\",\n        \"href\": \"/solnechnogorsk/\"\n      }\n    ]\n  },\n  {\n    \"title\": \"Малые города\",\n    \"cities\": [\n      {\n        \"name\": \"Дзержинский\",\n        \"href\": \"/dzerzhinskiy/\"\n      },\n      {\n        \"name\": \"Троицк\",\n        \"href\": \"/troitsk/\"\n      },\n      {\n        \"name\": \"Кашира\",\n        \"href\": \"/kashira/\"\n      },\n      {\n        \"name\": \"Протвино\",\n        \"href\": \"/protvino/\"\n      },\n      {\n        \"name\": \"Краснознаменск\",\n        \"href\": \"/krasnoznamensk/\"\n      },\n      {\n        \"name\": \"Котельники\",\n        \"href\": \"/kotelniki/\"\n      },\n      {\n        \"name\": \"Истра\",\n        \"href\": \"/istra/\"\n      },\n      {\n        \"name\": \"Щербинка\",\n        \"href\": \"/shcherbinka/\"\n      },\n      {\n        \"name\": \"Юбилейный\",\n        \"href\": \"/yubileynyy/\"\n      },\n      {\n        \"name\": \"Шатура\",\n        \"href\": \"/shatura/\"\n      },\n      {\n        \"name\": \"Можайск\",\n        \"href\": \"/mozhaysk/\"\n      },\n      {\n        \"name\": \"Ликино-Дулёво\",\n        \"href\": \"/likino-dulevo/\"\n      },\n      {\n        \"name\": \"Луховицы\",\n        \"href\": \"/luhovitsy/\"\n      },\n      {\n        \"name\": \"Дедовск\",\n        \"href\": \"/dedovsk/\"\n      },\n      {\n        \"name\": \"Красноармейск\",\n        \"href\": \"/krasnoarmeysk/\"\n      },\n      {\n        \"name\": \"Озёры\",\n        \"href\": \"/ozery/\"\n      },\n      {\n        \"name\": \"Зарайск\",\n        \"href\": \"/zaraysk/\"\n      },\n      {\n        \"name\": \"Лосино-Петровский\",\n        \"href\": \"/losino-petrovskiy/\"\n      },\n      {\n        \"name\": \"Волоколамск\",\n        \"href\": \"/volokolamsk/\"\n      },\n      {\n        \"name\": \"Электрогорск\",\n        \"href\": \"/elektrogorsk/\"\n      },\n      {\n        \"name\": \"Кубинка\",\n        \"href\": \"/kubinka/\"\n      },\n      {\n        \"name\": \"Старая Купавна\",\n        \"href\": \"/staraya-kupavna/\"\n      },\n      {\n        \"name\": \"Куровское\",\n        \"href\": \"/kurovskoe/\"\n      },\n      {\n        \"name\": \"Хотьково\",\n        \"href\": \"/hotkovo/\"\n      },\n      {\n        \"name\": \"Бронницы\",\n        \"href\": \"/bronnitsy/\"\n      },\n      {\n        \"name\": \"Черноголовка\",\n        \"href\": \"/chernogolovka/\"\n      },\n      {\n        \"name\": \"Рошаль\",\n        \"href\": \"/roshal/\"\n      },\n      {\n        \"name\": \"Пущино\",\n        \"href\": \"/pushchino/\"\n      },\n      {\n        \"name\": \"Электроугли\",\n        \"href\": \"/elektrougli/\"\n      },\n      {\n        \"name\": \"Апрелевка\",\n        \"href\": \"/aprelevka/\"\n      },\n      {\n        \"name\": \"Московский\",\n        \"href\": \"/moskovskiy/\"\n      },\n      {\n        \"name\": \"Голицыно\",\n        \"href\": \"/golitsyno/\"\n      },\n      {\n        \"name\": \"Звенигород\",\n        \"href\": \"/zvenigorod/\"\n      },\n      {\n        \"name\": \"Пересвет\",\n        \"href\": \"/peresvet/\"\n      },\n      {\n        \"name\": \"Руза\",\n        \"href\": \"/ruza/\"\n      },\n      {\n        \"name\": \"Талдом\",\n        \"href\": \"/taldom/\"\n      },\n      {\n        \"name\": \"Краснозаводск\",\n        \"href\": \"/krasnozavodsk/\"\n      },\n      {\n        \"name\": \"Яхрома\",\n        \"href\": \"/yahroma/\"\n      }\n    ]\n  }\n]\nGEO_CITIES;\n$geographyCityGroups = json_decode($geoCityData, true, 512, JSON_THROW_ON_ERROR);\n$geoCityTotal = 0;\nforeach ($geographyCityGroups as $geoGroup) {\n    $geoCityTotal += count($geoGroup['cities']);\n}\n?>\n<section class=\"section geo-coverage-section\" aria-labelledby=\"geo-coverage-title\">\n  <div class=\"container geo-page-container\">\n    <div class=\"geo-route-banner\">\n      <div class=\"geo-route-copy\">\n        <span class=\"geo-kicker\">ГЕОГРАФИЯ ВЫЕЗДА · МОСКОВСКАЯ ОБЛАСТЬ</span>\n        <h2 id=\"geo-coverage-title\">Оборудование в любом городе области — обсудим выезд</h2>\n        <p>Рассматриваем заявки по всему региону. Начать можно дистанционно: по фотографиям, маркировке и краткому описанию объекта.</p>\n        <div class=\"geo-route-benefits\">\n          <span><i aria-hidden=\"true\">✓</i> Оценка по фото</span>\n          <span><i aria-hidden=\"true\">✓</i> Осмотр на объекте</span>\n          <span><i aria-hidden=\"true\">✓</i> Демонтаж и вывоз</span>\n        </div>\n      </div>\n      <div class=\"geo-route-stat\" aria-label=\"76 городов в перечне\">\n        <strong><?= h((string) $geoCityTotal) ?></strong>\n        <span>городов</span>\n        <small>в перечне выездов</small>\n      </div>\n      <span class=\"geo-route-orbit geo-route-orbit-one\" aria-hidden=\"true\"></span>\n      <span class=\"geo-route-orbit geo-route-orbit-two\" aria-hidden=\"true\"></span>\n    </div>\n\n    <div class=\"geo-directory-panel\">\n      <div class=\"geo-directory-heading\">\n        <div>\n          <span class=\"geo-kicker geo-kicker-light\">КАРТА ПРИСУТСТВИЯ</span>\n          <h2>Города, где мы готовы рассмотреть оборудование</h2>\n        </div>\n        <p>Выберите населённый пункт, чтобы открыть страницу города, или сразу отправьте заявку на оценку ниже.</p>\n      </div>\n\n      <div class=\"geo-city-groups\">\n        <?php foreach ($geographyCityGroups as $groupIndex => $group): ?>\n          <section class=\"geo-city-group\" aria-labelledby=\"geo-city-group-<?= h((string) $groupIndex) ?>\">\n            <div class=\"geo-city-group-heading\">\n              <span class=\"geo-group-number\"><?= h(str_pad((string) ($groupIndex + 1), 2, '0', STR_PAD_LEFT)) ?></span>\n              <div>\n                <h3 id=\"geo-city-group-<?= h((string) $groupIndex) ?>\"><?= h($group['title']) ?></h3>\n                <span><?= h((string) count($group['cities'])) ?> городов</span>\n              </div>\n            </div>\n            <div class=\"geo-city-tags\">\n              <?php foreach ($group['cities'] as $city): ?>\n                <a class=\"geo-city-chip\" href=\"<?= h(preview_url(ltrim($city['href'], '/'))) ?>\">\n                  <span><?= h($city['name']) ?></span><i aria-hidden=\"true\">↗</i>\n                </a>\n              <?php endforeach; ?>\n            </div>\n          </section>\n        <?php endforeach; ?>\n      </div>\n\n      <div class=\"geo-directory-foot\">\n        <span class=\"geo-directory-foot-mark\" aria-hidden=\"true\">+</span>\n        <p><strong>Вашего города нет в списке?</strong> Всё равно отправьте заявку — возможность работы с объектом в другом населённом пункте обсудим отдельно.</p>\n        <a href=\"#geo-equipment-form\">Перейти к форме <span aria-hidden=\"true\">↓</span></a>\n      </div>\n    </div>\n  </div>\n</section>\n\n<section class=\"section geo-assessment-section\" id=\"geo-equipment-form\" aria-labelledby=\"geo-assessment-title\">\n  <div class=\"container geo-page-container\">\n    <div class=\"geo-assessment-heading\">\n      <span class=\"eyebrow\">ПРЕДВАРИТЕЛЬНАЯ ОЦЕНКА</span>\n      <h2 id=\"geo-assessment-title\">Расскажите об оборудовании — подготовим оценку</h2>\n      <p>Укажите, что находится на объекте, и оставьте контакты. Фотографии и данные с шильдика помогут быстрее определить возможные условия выкупа.</p>\n    </div>\n\n    <div class=\"geo-assessment-layout\">\n      <aside class=\"geo-assessment-aside\">\n        <span class=\"geo-aside-kicker\">КАК ЭТО РАБОТАЕТ</span>\n        <h3>Для первого расчёта достаточно основных сведений</h3>\n        <ol class=\"geo-assessment-steps\">\n          <li><span>01</span><div><strong>Опишите оборудование</strong><small>Тип, модель, количество и комплектность — всё, что известно на данный момент.</small></div></li>\n          <li><span>02</span><div><strong>Укажите местонахождение</strong><small>Город и особенности доступа к объекту, если они есть.</small></div></li>\n          <li><span>03</span><div><strong>Добавьте фотографии</strong><small>Общий вид и заводская табличка особенно полезны для оценки.</small></div></li>\n        </ol>\n        <div class=\"geo-aside-note\"><span aria-hidden=\"true\">i</span><p>Не знаете точную модель или состояние? Оставьте известные данные — менеджер уточнит детали при обратной связи.</p></div>\n      </aside>\n\n      <div class=\"geo-assessment-card\">\n        <div class=\"geo-form-card-heading\">\n          <span class=\"geo-form-card-icon\" aria-hidden=\"true\">PS</span>\n          <div><strong>Заявка на оценку</strong><small>Ответим по указанному телефону</small></div>\n        </div>\n        <?php if (!empty($_GET['form_error'])): ?>\n          <p class=\"site-form-error\" role=\"alert\">Не удалось отправить заявку. Проверьте заполнение полей и попробуйте ещё раз.</p>\n        <?php endif; ?>\n        <form class=\"site-contact-form geo-assessment-form\" action=\"<?= h(preview_url('send-mail.php')) ?>\" method=\"post\" enctype=\"multipart/form-data\">\n          <input type=\"hidden\" name=\"form_type\" value=\"equipment_quote\">\n          <input type=\"hidden\" name=\"source_page\" value=\"/geography/\">\n          <div class=\"site-honeypot\" aria-hidden=\"true\">\n            <label>Не заполняйте это поле<input type=\"text\" name=\"company_website\" value=\"\" tabindex=\"-1\" autocomplete=\"off\"></label>\n          </div>\n\n          <div class=\"site-quote-grid\">\n            <label class=\"site-quote-field\">Ваше имя\n              <input type=\"text\" name=\"name\" autocomplete=\"name\" minlength=\"2\" maxlength=\"80\" placeholder=\"Как к вам обращаться\" required>\n            </label>\n            <label class=\"site-quote-field\">Номер телефона\n              <input type=\"tel\" name=\"phone\" autocomplete=\"tel\" inputmode=\"tel\" minlength=\"7\" maxlength=\"24\" placeholder=\"+7 (___) ___-__-__\" required>\n            </label>\n            <label class=\"site-quote-field\">Город или населённый пункт\n              <input type=\"text\" name=\"city\" maxlength=\"120\" placeholder=\"Где находится оборудование\" required>\n            </label>\n            <label class=\"site-quote-field\">Электронная почта\n              <input type=\"email\" name=\"email\" autocomplete=\"email\" maxlength=\"180\" placeholder=\"name@example.com\">\n            </label>\n            <label class=\"site-quote-field\">Тип и модель оборудования\n              <input type=\"text\" name=\"model\" maxlength=\"180\" placeholder=\"Например, компрессор Bitzer\">\n            </label>\n            <label class=\"site-quote-field\">Состояние оборудования\n              <select name=\"condition\">\n                <option value=\"\">Выберите состояние</option>\n                <option value=\"Рабочее\">Рабочее</option>\n                <option value=\"Неисправное\">Неисправное</option>\n                <option value=\"Не подключено / неизвестно\">Не подключено / неизвестно</option>\n                <option value=\"Новое\">Новое</option>\n                <option value=\"На запчасти\">На запчасти</option>\n              </select>\n            </label>\n          </div>\n\n          <label class=\"site-quote-field\">Количество и дополнительные сведения\n            <textarea name=\"message\" rows=\"4\" maxlength=\"5000\" placeholder=\"Количество единиц, комплектность, адрес или условия доступа, необходимость демонтажа и вывоза\"></textarea>\n          </label>\n          <label class=\"site-quote-field site-quote-upload\">Фотографии и документы\n            <input type=\"file\" name=\"attachments[]\" accept=\".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf\" multiple>\n            <small>До 5 файлов JPG, PNG, WEBP или PDF. Общий размер — до 8 МБ.</small>\n          </label>\n          <label class=\"site-quote-consent\">\n            <input type=\"checkbox\" name=\"consent\" value=\"yes\" required>\n            <span>Соглашаюсь на обработку персональных данных в соответствии с <a href=\"<?= h(preview_url('privacy-policy/')) ?>\" target=\"_blank\" rel=\"noopener noreferrer\">политикой обработки персональных данных</a>.</span>\n          </label>\n          <button class=\"site-quote-submit\" type=\"submit\"><span>Отправить на оценку</span><span aria-hidden=\"true\">→</span></button>\n          <p class=\"site-quote-note\">Заявка поступит менеджерам PROM-SKUPKA. После отправки откроется страница подтверждения.</p>\n        </form>\n      </div>\n    </div>\n  </div>\n</section>\n"
GEO_CSS = "\n/* Geography page — isolated coverage directory and equipment valuation form */\n.geo-page-container{display:grid;gap:26px}\n.geo-coverage-section{padding:48px 0 58px;background:linear-gradient(180deg,#f3f8fc 0%,#fff 100%)}\n.geo-route-banner{position:relative;isolation:isolate;display:grid;grid-template-columns:minmax(0,1fr) 190px;gap:32px;align-items:center;overflow:hidden;padding:38px 42px;border-radius:25px;background:linear-gradient(118deg,#062e55 0%,#075181 58%,#087eaf 100%);box-shadow:0 20px 46px rgba(5,48,84,.18);color:#fff}\n.geo-route-copy{position:relative;z-index:2;max-width:740px}\n.geo-kicker{display:inline-block;color:#9cddf5;font-size:10px;font-weight:900;letter-spacing:1.35px}\n.geo-route-copy h2{max-width:700px;margin:12px 0;color:#fff;font-size:clamp(25px,3.8vw,39px);line-height:1.13;letter-spacing:-.7px}\n.geo-route-copy>p{max-width:690px;margin:0;color:#d0e7f4;font-size:14px;line-height:1.7}\n.geo-route-benefits{display:flex;flex-wrap:wrap;gap:9px;margin-top:22px}\n.geo-route-benefits span{display:inline-flex;align-items:center;gap:7px;padding:8px 11px;border:1px solid rgba(202,235,249,.24);border-radius:999px;background:rgba(255,255,255,.08);color:#f2faff;font-size:11px;font-weight:750}\n.geo-route-benefits i{display:grid;place-items:center;width:17px;height:17px;border-radius:50%;background:#ffb34a;color:#173c59;font-size:11px;font-style:normal;font-weight:950}\n.geo-route-stat{position:relative;z-index:2;display:grid;justify-items:center;align-content:center;min-height:164px;padding:18px;border:1px solid rgba(255,255,255,.24);border-radius:21px;background:rgba(255,255,255,.09);backdrop-filter:blur(8px);text-align:center}\n.geo-route-stat strong{color:#ffbd66;font-size:74px;font-weight:950;line-height:.95;letter-spacing:-4px}\n.geo-route-stat span{margin-top:7px;color:#fff;font-size:17px;font-weight:900}\n.geo-route-stat small{margin-top:3px;color:#c5e0ef;font-size:11px}\n.geo-route-orbit{position:absolute;z-index:1;right:110px;border:1px solid rgba(172,226,248,.12);border-radius:50%;pointer-events:none}\n.geo-route-orbit-one{top:-190px;width:460px;height:460px}\n.geo-route-orbit-two{top:-130px;right:40px;width:320px;height:320px}\n.geo-directory-panel{padding:30px 34px 22px;border:1px solid #dce8f0;border-radius:24px;background:#fff;box-shadow:0 12px 35px rgba(7,59,112,.055)}\n.geo-directory-heading{display:flex;align-items:end;justify-content:space-between;gap:28px;padding-bottom:22px}\n.geo-kicker-light{color:#087fc3}\n.geo-directory-heading h2{max-width:560px;margin:8px 0 0;color:#073b70;font-size:clamp(23px,3vw,31px);line-height:1.16;letter-spacing:-.5px}\n.geo-directory-heading>p{max-width:350px;margin:0;color:#6b8192;font-size:13px;line-height:1.6}\n.geo-city-groups{border-top:1px solid #e8eff4}\n.geo-city-group{display:grid;grid-template-columns:205px minmax(0,1fr);gap:22px;padding:22px 0;border-bottom:1px solid #e8eff4}\n.geo-city-group-heading{display:flex;align-items:flex-start;gap:13px}\n.geo-group-number{display:grid;place-items:center;flex:none;width:38px;height:38px;border:1px solid #cfe5f3;border-radius:12px;background:#f1f8fc;color:#087fc3;font-size:12px;font-weight:950}\n.geo-city-group-heading h3{margin:1px 0 4px;color:#123e60;font-size:15px;line-height:1.3}\n.geo-city-group-heading>div>span{color:#8095a5;font-size:11px}\n.geo-city-tags{display:flex;flex-wrap:wrap;gap:8px}\n.geo-city-chip{display:inline-flex;align-items:center;gap:9px;min-height:34px;padding:7px 10px;border:1px solid #e0eaf1;border-radius:9px;background:#f8fbfd;color:#31546d;font-size:12px;font-weight:700;text-decoration:none;transition:background .16s ease,border-color .16s ease,color .16s ease,transform .16s ease}\n.geo-city-chip i{color:#88a6bb;font-size:12px;font-style:normal;transition:transform .16s ease,color .16s ease}\n.geo-city-chip:hover{transform:translateY(-1px);border-color:#b9d9eb;background:#eaf6fc;color:#075b91}\n.geo-city-chip:hover i{transform:translate(2px,-2px);color:#087fc3}\n.geo-directory-foot{display:flex;align-items:center;gap:13px;padding-top:21px}\n.geo-directory-foot-mark{display:grid;place-items:center;flex:none;width:34px;height:34px;border-radius:50%;background:#fff3e1;color:#d57a08;font-size:22px;font-weight:500}\n.geo-directory-foot p{flex:1;margin:0;color:#728698;font-size:12px;line-height:1.55}\n.geo-directory-foot p strong{color:#264c68}\n.geo-directory-foot>a{flex:none;color:#087fc3;font-size:12px;font-weight:850;text-decoration:none}\n.geo-directory-foot>a span{margin-left:4px}\n.geo-assessment-section{padding:66px 0 78px;background:linear-gradient(180deg,#fff 0%,#f2f8fc 100%)}\n.geo-assessment-heading{max-width:760px;margin:0 auto 30px;text-align:center}\n.geo-assessment-heading h2{margin:9px 0 12px;color:#073b70;font-size:clamp(27px,3.7vw,39px);line-height:1.12;letter-spacing:-.8px}\n.geo-assessment-heading>p{max-width:700px;margin:0 auto;color:#687f91;font-size:14px;line-height:1.7}\n.geo-assessment-layout{display:grid;grid-template-columns:minmax(250px,.78fr) minmax(0,1.22fr);gap:22px;align-items:stretch}\n.geo-assessment-aside{position:relative;overflow:hidden;padding:30px;border-radius:22px;background:linear-gradient(150deg,#073b70 0%,#064e7c 100%);color:#fff;box-shadow:0 16px 38px rgba(7,59,112,.14)}\n.geo-aside-kicker{color:#a7dff4;font-size:10px;font-weight:900;letter-spacing:1.2px}\n.geo-assessment-aside h3{margin:10px 0 23px;color:#fff;font-size:24px;line-height:1.2;letter-spacing:-.4px}\n.geo-assessment-steps{display:grid;gap:19px;margin:0;padding:0;list-style:none}\n.geo-assessment-steps li{display:grid;grid-template-columns:37px minmax(0,1fr);gap:12px;align-items:start}\n.geo-assessment-steps li>span{display:grid;place-items:center;width:34px;height:34px;border:1px solid rgba(186,226,244,.35);border-radius:10px;background:rgba(255,255,255,.08);color:#ffbd66;font-size:11px;font-weight:950}\n.geo-assessment-steps strong{display:block;color:#fff;font-size:13px}\n.geo-assessment-steps small{display:block;margin-top:4px;color:#c6dfed;font-size:11px;line-height:1.55}\n.geo-aside-note{display:flex;align-items:flex-start;gap:10px;margin-top:26px;padding:13px;border:1px solid rgba(255,255,255,.16);border-radius:13px;background:rgba(255,255,255,.07)}\n.geo-aside-note>span{display:grid;place-items:center;flex:none;width:20px;height:20px;border-radius:50%;background:#ffbd66;color:#153f5e;font-size:12px;font-weight:950}\n.geo-aside-note p{margin:0;color:#d7e9f3;font-size:11px;line-height:1.55}\n.geo-assessment-card{min-width:0;padding:27px 30px;border:1px solid #d4e5ef;border-radius:22px;background:#fff;box-shadow:0 14px 36px rgba(7,59,112,.07)}\n.geo-form-card-heading{display:flex;align-items:center;gap:12px;margin-bottom:20px;padding-bottom:17px;border-bottom:1px solid #e7eff4}\n.geo-form-card-icon{display:grid;place-items:center;width:42px;height:42px;border-radius:13px;background:linear-gradient(140deg,#087fc3,#073b70);color:#fff;font-size:13px;font-weight:950;letter-spacing:.3px}\n.geo-form-card-heading strong{display:block;color:#073b70;font-size:16px;font-weight:900}\n.geo-form-card-heading small{display:block;margin-top:3px;color:#7a90a1;font-size:11px}\n.geo-assessment-form{gap:13px}\n.geo-assessment-form .site-quote-grid{gap:12px}\n.geo-assessment-form .site-quote-field{font-size:11px}\n.geo-assessment-form .site-quote-field input,.geo-assessment-form .site-quote-field select,.geo-assessment-form .site-quote-field textarea{min-height:45px}\n.geo-assessment-form .site-quote-field textarea{min-height:96px}\n.geo-assessment-form .site-quote-submit{margin-top:2px}\n.geo-assessment-form .site-quote-note{margin-top:-3px}\n@media(max-width:900px){\n .geo-route-banner{grid-template-columns:minmax(0,1fr) 150px;padding:30px}\n .geo-route-stat{min-height:145px}\n .geo-route-stat strong{font-size:64px}\n .geo-directory-panel{padding:26px}\n .geo-city-group{grid-template-columns:175px minmax(0,1fr);gap:15px}\n .geo-assessment-layout{grid-template-columns:1fr}\n .geo-assessment-aside{padding:25px}\n .geo-assessment-steps{grid-template-columns:repeat(3,minmax(0,1fr));gap:13px}\n .geo-assessment-steps li{grid-template-columns:32px minmax(0,1fr);gap:8px}\n .geo-assessment-steps li>span{width:30px;height:30px}\n}\n@media(max-width:620px){\n .geo-coverage-section{padding:28px 0 40px}\n .geo-route-banner{grid-template-columns:1fr;gap:20px;padding:25px 20px;border-radius:19px}\n .geo-route-copy h2{font-size:27px}\n .geo-route-copy>p{font-size:13px}\n .geo-route-benefits{gap:7px;margin-top:17px}\n .geo-route-benefits span{font-size:10px;padding:7px 9px}\n .geo-route-stat{display:flex;justify-content:flex-start;align-items:baseline;gap:8px;min-height:0;padding:12px 14px;text-align:left}\n .geo-route-stat strong{font-size:42px;letter-spacing:-2px}\n .geo-route-stat span{margin:0;font-size:15px}\n .geo-route-stat small{margin:0 0 0 auto;font-size:10px}\n .geo-directory-panel{padding:21px 17px;border-radius:18px}\n .geo-directory-heading{display:block;padding-bottom:16px}\n .geo-directory-heading h2{font-size:23px}\n .geo-directory-heading>p{margin-top:10px;font-size:12px}\n .geo-city-group{grid-template-columns:1fr;gap:12px;padding:17px 0}\n .geo-city-group-heading{align-items:center}\n .geo-city-tags{gap:7px}\n .geo-city-chip{min-height:33px;padding:7px 9px;font-size:11px}\n .geo-directory-foot{align-items:flex-start;flex-wrap:wrap;gap:9px}\n .geo-directory-foot p{flex:1 1 calc(100% - 46px)}\n .geo-directory-foot>a{margin-left:44px}\n .geo-assessment-section{padding:44px 0 54px}\n .geo-assessment-heading{text-align:left;margin-bottom:22px}\n .geo-assessment-heading h2{font-size:29px}\n .geo-assessment-heading>p{font-size:13px}\n .geo-assessment-aside{padding:22px 19px}\n .geo-assessment-aside h3{font-size:21px;margin-bottom:18px}\n .geo-assessment-steps{grid-template-columns:1fr;gap:14px}\n .geo-assessment-card{padding:21px 16px;border-radius:18px}\n}\n@media(prefers-reduced-motion:reduce){\n .geo-city-chip,.geo-city-chip i{transition:none!important}\n .geo-city-chip:hover{transform:none}\n}\n"

api = SiteFilesApiClient.from_environment()
BACKUP_DIR = "storage/backups/geography-contact-redesign-20261207"
CONTENT_PATH = "app/views/content-page.php"
CSS_PATH = "assets/css/site.css"
PARTIAL_PATH = "app/views/partials/geography-content.php"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

originals = {
    CONTENT_PATH: api.read_bytes(CONTENT_PATH),
    CSS_PATH: api.read_bytes(CSS_PATH),
}
if api.exists(PARTIAL_PATH):
    raise RuntimeError("The geography-specific partial already exists; refusing to overwrite it.")

shared_area = api.read_bytes("app/views/partials/service-area.php").decode("utf-8-sig")
group_blocks = re.findall(r'<article class="area-city-group[^"]*">(.*?)</article>', shared_area, re.S)
city_groups = []
for block in group_blocks:
    heading = re.search(r'<h4>(.*?)</h4>', block, re.S)
    if not heading:
        continue
    title = re.sub(r"<[^>]+>", "", heading.group(1)).strip()
    cities = [
        {"name": city_name, "href": href}
        for city_name, href in re.findall(
            r'<a class="area-city-link" data-city="([^"]+)" href="([^"]+)"[^>]*>', block
        )
    ]
    city_groups.append({"title":title,"cities":cities})
if len(city_groups) != 3 or [len(g["cities"]) for g in city_groups] != [19,19,38]:
    raise RuntimeError("The shared city directory is not the expected 19 + 19 + 38 entries.")
if sum(len(g["cities"]) for g in city_groups) != 76:
    raise RuntimeError("The shared city directory did not contain exactly 76 links.")

content_page = originals[CONTENT_PATH].decode("utf-8-sig")
start_marker = '<section class="section">\n  <div class="container content-narrow">'
if content_page.count(start_marker) != 1:
    raise RuntimeError("Could not locate the single generic content section.")
content_page = content_page.replace(
    start_marker,
    "<?php if ($pageKey === 'geography'): ?>\n"
    "<?php require APP_ROOT . '/views/partials/geography-content.php'; ?>\n"
    "<?php else: ?>\n\n" + start_marker, 1
)
old_condition = "<?php if (!empty($page['cards'])): ?>"
if content_page.count(old_condition) != 1:
    raise RuntimeError("Could not locate the generic card renderer.")
content_page = content_page.replace(
    old_condition,
    "<?php if (!empty($page['cards']) && $pageKey !== 'contacts'): ?>", 1
)
footer_marker = "<?php require APP_ROOT . '/views/footer.php'; ?>"
if content_page.count(footer_marker) != 1:
    raise RuntimeError("Could not locate footer include.")
content_page = content_page.replace(footer_marker, "<?php endif; ?>\n\n" + footer_marker, 1)

css = originals[CSS_PATH].decode("utf-8-sig")
if "/* Geography page — isolated coverage directory and equipment valuation form */" in css:
    raise RuntimeError("Geography CSS marker already exists.")
new_css = css.rstrip() + "\n\n" + GEO_CSS + "\n"

new_files = {
    CONTENT_PATH: content_page.encode("utf-8"),
    CSS_PATH: new_css.encode("utf-8"),
    PARTIAL_PATH: GEO_PARTIAL.encode("utf-8"),
}

api.mkdir(BACKUP_DIR, parents=True)
backup_paths = {}
for path, raw in originals.items():
    backup_path = BACKUP_DIR + "/" + path.replace("/", "-") + ".bak"
    if api.exists(backup_path):
        raise RuntimeError("Backup file already exists; refusing to overwrite " + backup_path)
    api.write_bytes(backup_path, raw, create_parents=True)
    backup_check = api.read_bytes(backup_path)
    if sha(backup_check) != sha(raw):
        raise RuntimeError("Backup checksum mismatch for " + path)
    backup_paths[path] = {"path":backup_path,"bytes":len(raw),"sha256":sha(raw)}

php_lint = {"available":False,"note":"Live browser rendering and HTTP status checks validate PHP output."}
php = shutil.which("php")
if php:
    php_lint = {"available":True,"files":{}}
    with tempfile.TemporaryDirectory(prefix="prom-geography-lint-") as tmp:
        for i, (path, raw) in enumerate(new_files.items()):
            if not path.endswith(".php"):
                continue
            local = Path(tmp) / (str(i) + "-" + Path(path).name)
            local.write_bytes(raw)
            proc = subprocess.run([php,"-l",str(local)],capture_output=True,text=True,timeout=30)
            php_lint["files"][path] = {"returncode":proc.returncode,"stdout":proc.stdout[-500:],"stderr":proc.stderr[-500:]}
            if proc.returncode:
                raise RuntimeError("PHP syntax validation failed for " + path)

changed = []
try:
    api.write_bytes(CONTENT_PATH, new_files[CONTENT_PATH], create_parents=False)
    changed.append(CONTENT_PATH)
    api.write_bytes(CSS_PATH, new_files[CSS_PATH], create_parents=False)
    changed.append(CSS_PATH)
    api.write_bytes(PARTIAL_PATH, new_files[PARTIAL_PATH], create_parents=True)
    changed.append(PARTIAL_PATH)

    for path, expected in new_files.items():
        if sha(api.read_bytes(path)) != sha(expected):
            raise RuntimeError("Read-back SHA-256 mismatch for " + path)

    checks = {}
    base = "https://prom-skupka.ru"
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width":1365,"height":900})
        def open_page(route, width=1365):
            page.set_viewport_size({"width":width,"height":900})
            response = page.goto(base + route + "?geo_check=" + str(int(time.time()*1000)), wait_until="domcontentloaded", timeout=60000)
            if response is None or response.status != 200:
                raise RuntimeError("HTTP verification failed for " + route)
            return response.status

        open_page("/contacts/")
        contact_cards = page.locator("main .content-card-grid").count()
        contact_form = page.locator("main #contact-form form.site-contact-form")
        contact_action = contact_form.get_attribute("action") if contact_form.count() else None
        contact_details = page.locator("main .contact-details").count()
        if contact_cards != 0 or contact_form.count() != 1 or contact_details != 1 or not contact_action or "send-mail.php" not in contact_action:
            raise RuntimeError("Contacts page check failed.")
        checks["contacts"] = {
            "http":200,"content_card_grids":contact_cards,
            "contact_form_count":contact_form.count(),"contact_form_action":contact_action,
            "contact_details_count":contact_details
        }

        open_page("/geography/")
        chips = page.locator("main .geo-city-chip")
        geo_form = page.locator("main form.geo-assessment-form")
        form_action = geo_form.get_attribute("action") if geo_form.count() else None
        form_type = geo_form.locator('input[name="form_type"]').get_attribute("value") if geo_form.count() else None
        source_page = geo_form.locator('input[name="source_page"]').get_attribute("value") if geo_form.count() else None
        old_content = {
            "service_area":page.locator("main .service-area").count(),
            "content_intro":page.locator("main .content-intro").count(),
            "card_grid":page.locator("main .content-card-grid").count(),
            "cta_panel":page.locator("main .cta-panel").count(),
            "area_bottom_cta":page.locator("main .area-bottom-button").count()
        }
        if chips.count()!=76 or geo_form.count()!=1 or not form_action or "send-mail.php" not in form_action or form_type!="equipment_quote" or source_page!="/geography/" or any(old_content.values()):
            raise RuntimeError("Geography page structure/form verification failed: " + json.dumps(old_content,ensure_ascii=False))
        city_urls = page.locator("main .geo-city-chip").evaluate_all("(els)=>els.map(a=>a.getAttribute('href'))")
        if len(set(city_urls)) != 76:
            raise RuntimeError("The new geography list contains duplicate city URLs.")
        if geo_form.locator('input[name="attachments[]"]').count()!=1 or geo_form.locator('input[name="consent"]').count()!=1:
            raise RuntimeError("Geography form missing attachments or consent controls.")
        checks["geography"] = {
            "http":200,"city_links":chips.count(),"unique_city_urls":len(set(city_urls)),
            "assessment_form_count":geo_form.count(),"form_action":form_action,
            "form_type":form_type,"source_page":source_page,"legacy_content":old_content
        }

        open_page("/geography/",390)
        geo_mobile_scroll = page.evaluate("document.documentElement.scrollWidth")
        open_page("/contacts/",390)
        contacts_mobile_scroll = page.evaluate("document.documentElement.scrollWidth")
        if geo_mobile_scroll > 390 or contacts_mobile_scroll > 390:
            raise RuntimeError("Mobile horizontal overflow: " + str({"geography":geo_mobile_scroll,"contacts":contacts_mobile_scroll}))
        checks["mobile"] = {"viewport":390,"geography_scroll_width":geo_mobile_scroll,"contacts_scroll_width":contacts_mobile_scroll}

        for route in ["/services/","/about/","/balashiha/"]:
            open_page(route)
            service_area_count = page.locator("main .service-area").count()
            service_city_count = page.locator("main .area-city-link").count()
            if service_area_count != 1 or service_city_count != 76:
                raise RuntimeError("Shared city area changed outside geography: " + route)
            checks[route] = {"http":200,"shared_service_area_count":service_area_count,"shared_city_links":service_city_count}
        browser.close()

except Exception as exc:
    rollback = {}
    for path in [CONTENT_PATH, CSS_PATH]:
        try:
            api.write_bytes(path, originals[path], create_parents=False)
            rollback[path] = sha(api.read_bytes(path)) == sha(originals[path])
        except Exception as rollback_exc:
            rollback[path] = "FAILED:" + type(rollback_exc).__name__
    try:
        if api.exists(PARTIAL_PATH):
            api.delete(PARTIAL_PATH)
        rollback[PARTIAL_PATH] = not api.exists(PARTIAL_PATH)
    except Exception as rollback_exc:
        rollback[PARTIAL_PATH] = "FAILED:" + type(rollback_exc).__name__
    raise RuntimeError("Deployment validation failed; rollback=" + json.dumps(rollback,ensure_ascii=False) + "; cause=" + type(exc).__name__ + ": " + str(exc)) from exc

report = {
    "status":"success",
    "site":"https://prom-skupka.ru",
    "repository":"dbnz5628-byte/prom-skupka",
    "changes":{
        "contacts_cards_removed":True,
        "geography_shared_city_block_replaced_only_on_geography":True,
        "geography_city_links":sum(len(g["cities"]) for g in city_groups),
        "geography_custom_assessment_form":True,
        "mailer_endpoint":"send-mail.php",
        "mailer_type":"equipment_quote",
        "source_page":"/geography/",
        "shared_service_area_unchanged":True
    },
    "backup_files":backup_paths,
    "updated_files":{path:{"bytes":len(raw),"sha256":sha(raw)} for path,raw in new_files.items()},
    "php_lint":php_lint,
    "browser_checks":checks,
    "database_modified":False
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"geography-contact-redesign-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("GEOGRAPHY_CONTACT_REDESIGN=SUCCESS")
print(json.dumps(report,ensure_ascii=False,indent=2))
