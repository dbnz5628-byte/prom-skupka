from __future__ import annotations
import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

EXPECTED = [
"Балашиха","Химки","Подольск","Королёв","Люберцы","Мытищи","Электросталь","Коломна","Одинцово","Железнодорожный","Серпухов","Красногорск","Орехово-Зуево","Щёлково","Сергиев Посад","Жуковский","Пушкино","Ногинск","Домодедово",
"Раменское","Долгопрудный","Воскресенск","Реутов","Клин","Лобня","Дубна","Егорьевск","Ступино","Павловский Посад","Наро-Фоминск","Дмитров","Чехов","Ивантеевка","Видное","Климовск","Фрязино","Лыткарино","Солнечногорск",
"Дзержинский","Троицк","Кашира","Протвино","Краснознаменск","Котельники","Истра","Щербинка","Юбилейный","Шатура","Можайск","Ликино-Дулёво","Луховицы","Дедовск","Красноармейск","Озёры","Зарайск","Лосино-Петровский","Волоколамск","Электрогорск","Кубинка","Старая Купавна","Куровское","Хотьково","Бронницы","Черноголовка","Рошаль","Пущино","Электроугли","Апрелевка","Московский","Голицыно","Звенигород","Пересвет","Руза","Талдом","Краснозаводск","Яхрома"
]

def main():
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    viewports = {
        "desktop": (1440, 1100),
        "tablet": (820, 1180),
        "mobile": (390, 844),
    }
    report = {
        "status": "passed",
        "expected_city_count": len(EXPECTED),
        "expected_city_names_unique": len(set(EXPECTED)) == len(EXPECTED),
        "viewports": {},
    }
    with sync_playwright() as p:
        chrome_path = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Google", "Chrome", "Application", "chrome.exe")
        browser = p.chromium.launch(executable_path=chrome_path, headless=True)
        for label, (width, height) in viewports.items():
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            response = page.goto("https://prom-skupka.ru/?geography-final-qa=20261206", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#geography .area-city-list li", timeout=30000)
            page.wait_for_timeout(350)
            data = page.evaluate("""() => {
              const section = document.querySelector('#geography');
              const nom = document.querySelector('#nomenclature');
              const process = document.querySelector('#process');
              const cities = [...section.querySelectorAll('.area-city-list li')].map(x => x.textContent.trim());
              const groups = [...section.querySelectorAll('.area-city-group')].map(x => x.querySelectorAll('li').length);
              const services = [...section.querySelectorAll('.area-service-card')].map(x => x.querySelector('strong')?.textContent.trim());
              const styles = getComputedStyle(section);
              const map = section.querySelector('.area-map-visual');
              const cta = section.querySelector('.area-bottom-button');
              const cityGrid = section.querySelector('.area-city-groups');
              return {
                title: section.querySelector('h2')?.textContent.trim(),
                cities,
                cityCount: cities.length,
                uniqueCityCount: new Set(cities).size,
                groups,
                services,
                mapVisible: !!map && map.getBoundingClientRect().width > 0 && map.getBoundingClientRect().height > 0,
                mapSvg: !!section.querySelector('.area-map-svg'),
                mapBackground: getComputedStyle(map).backgroundImage + " " + getComputedStyle(map).backgroundColor,
                sectionBackground: styles.backgroundImage + " " + styles.backgroundColor,
                sectionOrder: !!(nom && process && (nom.compareDocumentPosition(section) & Node.DOCUMENT_POSITION_FOLLOWING) && (section.compareDocumentPosition(process) & Node.DOCUMENT_POSITION_FOLLOWING)),
                cityGroupColumns: getComputedStyle(cityGrid).gridTemplateColumns,
                serviceGridColumns: getComputedStyle(section.querySelector('.area-service-grid')).gridTemplateColumns,
                ctaHref: cta?.getAttribute('href'),
                horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth,
                scrollWidth: document.documentElement.scrollWidth,
                viewportWidth: window.innerWidth,
                longCityItemsFit: [...section.querySelectorAll('.area-city-list li')].every(x => x.scrollWidth <= x.clientWidth + 1)
              };
            }""")
            issues = []
            if response is None or response.status != 200: issues.append("HTTP response is not 200")
            if data["cityCount"] != 76 or data["uniqueCityCount"] != 76: issues.append("Expected 76 unique city names")
            if data["groups"] != [19,19,38]: issues.append("Expected groups 19/19/38")
            if set(data["cities"]) != set(EXPECTED): issues.append("City names differ from the source list")
            if len(data["services"]) != 3: issues.append("Service cards missing")
            if not data["mapVisible"] or not data["mapSvg"]: issues.append("Map illustration not visible")
            if not data["sectionOrder"]: issues.append("Section is not between nomenclature and process")
            if not data["ctaHref"].startswith("mailto:zakaz@promskupka.ru"): issues.append("Assessment email CTA incorrect")
            if data["horizontalOverflow"]: issues.append("Horizontal page overflow")
            if not data["longCityItemsFit"]: issues.append("At least one city chip exceeds its container")
            screenshot = out / f"geography-final-{label}.png"
            page.screenshot(path=str(screenshot), full_page=True, animations="disabled")
            report["viewports"][label] = {
                "httpStatus": response.status if response else None,
                "result": data,
                "issues": issues,
                "screenshot": screenshot.name
            }
            page.close()
        browser.close()
    failed = [name for name, result in report["viewports"].items() if result["issues"]]
    if failed:
        report["status"] = "needs_review"
        report["failed_viewports"] = failed
    (out / "geography-final-browser-qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("GEOGRAPHY_FINAL_BROWSER_QA=" + report["status"].upper())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
