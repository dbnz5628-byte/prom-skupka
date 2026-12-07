<?php
declare(strict_types=1);

if (!defined('PROM_PREVIEW_BOOTSTRAPPED')) {
    http_response_code(404);
    exit;
}

$cityCatalog = require APP_ROOT . '/config/cities.php';
if (!isset($citySlug, $cityCatalog[$citySlug]) || $citySlug === 'elektrostal') {
    http_response_code(404);
    require APP_ROOT . '/views/404.php';
    exit;
}
$citySeoCatalog = json_decode((string) file_get_contents(APP_ROOT . '/config/city-seo-content.json'), true);
if (!is_array($citySeoCatalog) || !isset($citySeoCatalog[$citySlug])) {
    http_response_code(404);
    require APP_ROOT . '/views/404.php';
    exit;
}

$activeCity = $cityCatalog[$citySlug];
$cityName = (string) $activeCity['name'];
$citySeo = $citySeoCatalog[$citySlug];
$locationPhrase = (string) $citySeo['location_phrase'];
$canonicalUrl = 'https://prom-skupka.ru/' . rawurlencode((string) $activeCity['slug']) . '/';
$pageTitle = (string) $citySeo['title'];
$fullPageTitle = $pageTitle;
$pageDescription = (string) $citySeo['description'];
$activePage = 'geography';
$extraStylesheet = 'assets/css/city-landing.css';
$socialTitle = $fullPageTitle;
$socialDescription = $pageDescription;
$socialUrl = $canonicalUrl;
$socialImage = 'https://prom-skupka.ru/assets/equipment-gallery/equipment-01-full.jpg';
$socialImageAlt = 'Промышленное холодильное оборудование — пример оборудования PROM-SKUPKA';

$equipmentItems = [
    [
        'number' => '01',
        'title' => 'Холодильные машины и чиллеры',
        'description' => 'Промышленные машины для охлаждения воды и технологических контуров. Укажите модель, производительность и состояние агрегата.',
        'href' => 'equipment/chillers/',
        'link' => 'Выкуп холодильных машин',
        'icon' => '<path d="M12 3v18M4.5 7.5l15 9M4.5 16.5l15-9M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/><circle cx="12" cy="12" r="8"/>',
    ],
    [
        'number' => '02',
        'title' => 'Холодильные установки',
        'description' => 'Стационарные системы охлаждения помещений, камер и производственных процессов — в сборе или отдельными позициями.',
        'href' => 'equipment/refrigeration-units/',
        'link' => 'Выкуп холодильных установок',
        'icon' => '<rect x="4" y="5" width="16" height="14" rx="2"/><path d="M8 9h8M8 13h8M8 16h3M17 3v2M7 3v2"/>',
    ],
    [
        'number' => '03',
        'title' => 'Компрессорные установки',
        'description' => 'Компрессорные станции, блоки и сборки с обвязкой. В заявке отметьте состав и комплектующие, которые предлагаются вместе.',
        'href' => 'equipment/compressor-units/',
        'link' => 'Выкуп компрессорных установок',
        'icon' => '<path d="M4 8h4l2-3h5l2 3h3v9h-3l-2 2h-5l-2-2H4z"/><circle cx="12" cy="12.5" r="3"/><path d="M2 11v4M22 11v4"/>',
    ],
    [
        'number' => '04',
        'title' => 'Холодильные агрегаты',
        'description' => 'Компрессорно-конденсаторные агрегаты и узлы в раме. Можно предложить комплектный блок или сохранившиеся компоненты.',
        'href' => 'equipment/refrigeration-aggregates/',
        'link' => 'Выкуп холодильных агрегатов',
        'icon' => '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 10h4v4H7zM14 9h4M14 12h4M14 15h4"/>',
    ],
    [
        'number' => '05',
        'title' => 'Промышленные испарители',
        'description' => 'Воздухоохладители, испарители и теплообменные узлы. Укажите, с какой установкой они работали и предлагаются ли отдельно.',
        'href' => 'equipment/evaporators/',
        'link' => 'Выкуп промышленных испарителей',
        'icon' => '<path d="M5 5h14v14H5zM8 8v8M11 8v8M14 8v8M17 8v8M3 9h2M19 15h2"/>',
    ],
    [
        'number' => '06',
        'title' => 'Промышленные компрессоры',
        'description' => 'Холодильные компрессоры и компрессорные модули. Для первичного рассмотрения пригодятся табличка, модель и описание неисправностей.',
        'href' => 'equipment/compressors/',
        'link' => 'Выкуп промышленных компрессоров',
        'icon' => '<circle cx="12" cy="12" r="8"/><path d="M12 4v4M12 16v4M4 12h4M16 12h4M8 8l2 2M14 14l2 2"/>',
    ],
];

$galleryCaptions = [
    'Промышленная холодильная машина',
    'Холодильная установка в сборе',
    'Компрессорная установка',
    'Промышленный холодильный агрегат',
    'Испаритель холодильной системы',
    'Холодильный компрессор',
    'Узлы промышленного холодильного оборудования',
    'Холодильное оборудование на объекте',
];
$galleryItems = [];
for ($i = 1; $i <= 8; $i++) {
    $number = str_pad((string) $i, 2, '0', STR_PAD_LEFT);
    $galleryItems[] = [
        'index' => $i - 1,
        'preview' => 'assets/equipment-gallery/equipment-' . $number . '-preview.jpg',
        'full' => 'assets/equipment-gallery/equipment-' . $number . '-full.jpg',
        'caption' => $galleryCaptions[$i - 1],
    ];
}

$faqItems = $citySeo['faq'];
$faqSchema = [
    '@context' => 'https://schema.org',
    '@type' => 'FAQPage',
    'mainEntity' => array_map(
        static fn(array $item): array => [
            '@type' => 'Question',
            'name' => $item['question'],
            'acceptedAnswer' => ['@type' => 'Answer', 'text' => $item['answer']],
        ],
        $faqItems
    ),
];
$areaServed = [
    '@type' => (string) $citySeo['geo_type'],
    'name' => (string) $citySeo['geo_name'],
    'containedInPlace' => [
        '@type' => 'AdministrativeArea',
        'name' => (string) $citySeo['geo_parent'],
        'containedInPlace' => ['@type' => 'Country', 'name' => 'Россия'],
    ],
];
$citySeoSchema = [
    '@context' => 'https://schema.org',
    '@graph' => [
        [
            '@type' => 'Organization',
            '@id' => 'https://prom-skupka.ru/#organization',
            'name' => 'PROM-SKUPKA',
            'url' => 'https://prom-skupka.ru/',
            'telephone' => '+7 915 292-55-64',
        ],
        [
            '@type' => 'Service',
            '@id' => $canonicalUrl . '#service',
            'name' => $pageTitle,
            'serviceType' => 'Выкуп промышленного холодильного оборудования',
            'description' => $pageDescription,
            'url' => $canonicalUrl,
            'provider' => ['@id' => 'https://prom-skupka.ru/#organization'],
            'areaServed' => $areaServed,
            'mainEntityOfPage' => ['@id' => $canonicalUrl . '#webpage'],
        ],
        [
            '@type' => 'WebPage',
            '@id' => $canonicalUrl . '#webpage',
            'url' => $canonicalUrl,
            'name' => $fullPageTitle,
            'description' => $pageDescription,
            'inLanguage' => 'ru-RU',
            'mainEntity' => ['@id' => $canonicalUrl . '#service'],
            'breadcrumb' => ['@id' => $canonicalUrl . '#breadcrumb'],
        ],
        [
            '@type' => 'BreadcrumbList',
            '@id' => $canonicalUrl . '#breadcrumb',
            'itemListElement' => [
                ['@type' => 'ListItem', 'position' => 1, 'name' => 'Главная', 'item' => 'https://prom-skupka.ru/'],
                ['@type' => 'ListItem', 'position' => 2, 'name' => 'География выкупа', 'item' => 'https://prom-skupka.ru/geography/'],
                ['@type' => 'ListItem', 'position' => 3, 'name' => $cityName, 'item' => $canonicalUrl],
            ],
        ],
    ],
];

require APP_ROOT . '/views/header.php';
?>
<script type="application/ld+json"><?= json_encode($faqSchema, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?></script>
<script type="application/ld+json"><?= json_encode($citySeoSchema, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?></script>

<div class="city-landing-page elektrostal-page">
  <section class="page-hero electro-hero">
    <div class="container electro-hero-inner">
      <nav class="breadcrumbs electro-breadcrumbs" aria-label="Хлебные крошки">
        <a href="<?= h(preview_url()) ?>">Главная</a>
        <span aria-hidden="true">/</span>
        <a href="<?= h(preview_url('geography/')) ?>">География выкупа</a>
        <span aria-hidden="true">/</span>
        <span><?= h($cityName) ?></span>
      </nav>
      <span class="eyebrow electro-hero-kicker">ВЫКУП ПРОМЫШЛЕННОГО ХОЛОДА · <?= h($cityName) ?></span>
      <h1><?= h($citySeo['h1']) ?></h1>
      <p class="hero-lead electro-hero-lead"><?= h($citySeo['hero_lead']) ?></p>
      <div class="hero-actions electro-hero-actions">
        <a class="button button-primary" href="#city-valuation-form">Оценить оборудование</a>
        <a class="button button-secondary electro-hero-phone" href="tel:<?= h($siteConfig['phone_link']) ?>"><?= h($siteConfig['phone_display']) ?></a>
      </div>
      <div class="electro-hero-points" aria-label="Условия обращения">
        <span><i>✓</i>Рабочее, б/у и неисправное</span>
        <span><i>✓</i>Предварительная оценка по фото</span>
        <span><i>✓</i>Демонтаж и вывоз — по согласованию</span>
      </div>
    </div>
  </section>

  <section class="electro-intro section">
    <div class="container electro-two-column">
      <div class="electro-intro-copy">
        <span class="eyebrow">ПРОМЫШЛЕННОЕ ОБОРУДОВАНИЕ · <?= h($cityName) ?></span>
        <h2><?= h($citySeo['intro_title']) ?></h2>
        <p><?= h($citySeo['intro_paragraphs'][0]) ?></p>
        <p><?= h($citySeo['intro_paragraphs'][1]) ?></p>
        <p><?= h($citySeo['evaluation_note']) ?></p>
      </div>
      <aside class="electro-intro-panel">
        <span class="electro-panel-label">ЧТО ПОМОГАЕТ ДЛЯ ПЕРВИЧНОЙ ОЦЕНКИ</span>
        <div class="electro-panel-item">
          <span class="electro-panel-number">01</span>
          <div><strong>Модель и маркировка</strong><small>Производитель, табличка, тип машины и известные параметры</small></div>
        </div>
        <div class="electro-panel-item">
          <span class="electro-panel-number">02</span>
          <div><strong>Состояние и комплект</strong><small>Рабочее, остановленное, неисправное; какие узлы сохранились</small></div>
        </div>
        <div class="electro-panel-item">
          <span class="electro-panel-number">03</span>
          <div><strong>Местонахождение</strong><small>Точный адрес, габариты, проходы и возможность доступа к оборудованию</small></div>
        </div>
        <a class="electro-panel-link" href="<?= h(preview_url('prices/')) ?>">Как формируется оценка <span aria-hidden="true">→</span></a>
      </aside>
    </div>
  </section>

  <section class="electro-equipment section section-muted" id="equipment">
    <div class="container">
      <div class="section-heading electro-section-heading">
        <span class="eyebrow">КАТЕГОРИИ ОБОРУДОВАНИЯ</span>
        <h2>Какое холодильное оборудование принимаем к рассмотрению <?= h($locationPhrase) ?></h2>
        <p><?= h($citySeo['equipment_intro']) ?> Основной профиль — оборудование промышленного и коммерческого холода.</p>
      </div>
      <div class="electro-equipment-grid">
        <?php foreach ($equipmentItems as $item): ?>
          <article class="electro-equipment-card">
            <div class="electro-equipment-card-top">
              <span class="electro-equipment-number"><?= h($item['number']) ?></span>
              <svg class="electro-equipment-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><?= $item['icon'] ?></svg>
            </div>
            <h3><?= h($item['title']) ?></h3>
            <p><?= h($item['description']) ?></p>
            <a href="<?= h(preview_url($item['href'])) ?>"><?= h($item['link']) ?><span aria-hidden="true"> ↗</span></a>
          </article>
        <?php endforeach; ?>
      </div>
      <div class="electro-equipment-note">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>
        <p><strong>Есть другое оборудование холодильного контура?</strong> Направьте фото конденсатора, теплообменника, автоматики или другого узла. Его можно описать отдельно либо включить в комплект основной установки.</p>
      </div>
    </div>
  </section>

  <section class="electro-gallery section">
    <div class="container">
      <div class="section-heading electro-section-heading electro-gallery-heading">
        <span class="eyebrow">ФОТОГАЛЕРЕЯ ОБОРУДОВАНИЯ</span>
        <h2>Примеры промышленных холодильных машин и агрегатов</h2>
        <p>Посмотрите фотографии оборудования, которое можно направить на рассмотрение. Нажмите на миниатюру, чтобы открыть снимок крупнее.</p>
      </div>
      <div class="electro-mini-gallery">
        <?php foreach ($galleryItems as $item): ?>
          <button class="electro-gallery-card" type="button" data-gallery-open data-gallery-index="<?= h((string) $item['index']) ?>" data-gallery-full="<?= h(preview_url($item['full'])) ?>" data-gallery-caption="<?= h($item['caption']) ?>" aria-label="Открыть фотографию: <?= h($item['caption']) ?>">
            <span class="electro-gallery-image">
              <img src="<?= h(preview_url($item['preview'])) ?>" alt="<?= h($item['caption']) ?>" loading="lazy" decoding="async">
              <span class="electro-gallery-zoom" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 5 5M10.8 7.5v6.6M7.5 10.8h6.6"/></svg></span>
            </span>
            <span class="electro-gallery-caption"><?= h($item['caption']) ?></span>
          </button>
        <?php endforeach; ?>
      </div>
      <div class="electro-gallery-bottom">
        <span>8 фотографий · просмотр оригиналов</span>
        <a href="<?= h(preview_url('gallery/')) ?>">Вся галерея оборудования <span aria-hidden="true">→</span></a>
      </div>
    </div>
  </section>

  <div class="gallery-lightbox" id="gallery-lightbox" hidden>
    <div class="gallery-lightbox-dialog" role="dialog" aria-modal="true" aria-label="Просмотр фотографии">
      <button class="gallery-lightbox-close" type="button" data-gallery-close aria-label="Закрыть галерею"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button>
      <button class="gallery-lightbox-arrow gallery-lightbox-prev" type="button" data-gallery-prev aria-label="Предыдущая фотография"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg></button>
      <div class="gallery-lightbox-stage" data-gallery-stage><img class="gallery-lightbox-image" data-gallery-image src="" alt=""></div>
      <button class="gallery-lightbox-arrow gallery-lightbox-next" type="button" data-gallery-next aria-label="Следующая фотография"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg></button>
      <div class="gallery-lightbox-footer"><p data-gallery-caption></p><span data-gallery-counter></span></div>
      <p class="gallery-lightbox-hint">Стрелки ← → · свайп · клавиша Esc</p>
    </div>
  </div>

  <section class="electro-process section section-muted">
    <div class="container electro-two-column electro-process-layout">
      <div class="electro-process-copy">
        <span class="eyebrow">ПОРЯДОК РАБОТЫ</span>
        <h2>Как проходит выкуп холодильного оборудования <?= h($locationPhrase) ?></h2>
        <p><?= h($citySeo['local_paragraph']) ?></p>
        <a class="button button-primary" href="#city-valuation-form">Направить оборудование на оценку</a>
      </div>
      <div class="electro-process-steps">
        <article class="electro-process-step"><span>01</span><div><h3>Отправьте фотографии</h3><p>Общий вид установки, заводская табличка, компрессорная часть и сохранившиеся узлы.</p></div></article>
        <article class="electro-process-step"><span>02</span><div><h3>Уточним параметры</h3><p>Производитель, модель, назначение, состояние, количество и комплектность оборудования.</p></div></article>
        <article class="electro-process-step"><span>03</span><div><h3>Обсудим оценку и осмотр</h3><p>При необходимости уточним технические детали и согласуем возможность осмотра на объекте.</p></div></article>
        <article class="electro-process-step"><span>04</span><div><h3>Согласуем логистику</h3><p>Отдельно определим условия сделки, демонтажа, погрузки и вывоза с территории объекта.</p></div></article>
      </div>
    </div>
  </section>

  <section class="electro-photo-guide section">
    <div class="container">
      <div class="section-heading electro-section-heading">
        <span class="eyebrow">ПОДГОТОВКА К ОЦЕНКЕ</span>
        <h2>Какие сведения ускорят рассмотрение предложения</h2>
        <p>Чем конкретнее исходные данные, тем проще определить, какие дополнительные вопросы нужно задать по оборудованию.</p>
      </div>
      <div class="electro-guide-grid">
        <div class="electro-guide-item"><span>А</span><strong>Общий вид</strong><p>Покажите машину целиком и её расположение в помещении или на площадке.</p></div>
        <div class="electro-guide-item"><span>Б</span><strong>Заводская табличка</strong><p>Отдельно сфотографируйте производителя, модель и доступные технические обозначения.</p></div>
        <div class="electro-guide-item"><span>В</span><strong>Состояние и комплект</strong><p>Укажите, работает ли агрегат, когда его остановили и какие части сохранились.</p></div>
        <div class="electro-guide-item"><span>Г</span><strong>Доступ на объект</strong><p>Сообщите примерные габариты, этаж, проходы и возможные ограничения для погрузки.</p></div>
      </div>
    </div>
  </section>

  <section class="electro-local section section-muted">
    <div class="container electro-local-inner">
      <div>
        <span class="eyebrow">ГЕОГРАФИЯ РАБОТЫ</span>
        <h2>Рассматриваем оборудование <?= h($locationPhrase) ?> и в других городах</h2>
        <p><?= h($citySeo['evaluation_note']) ?> Помимо этого направления, можно отправить предложение по объекту в другом городе из списка обслуживания.</p>
      </div>
      <nav class="electro-nearby-links" aria-label="Другие города обслуживания">
        <?php foreach ($relatedCities as $relatedCity): ?>
          <a href="<?= h(preview_url($relatedCity['slug'] . '/')) ?>"><?= h($relatedCity['name']) ?><span aria-hidden="true">↗</span></a>
        <?php endforeach; ?>
      </nav>
    </div>
  </section>

  <section class="electro-faq section">
    <div class="container electro-two-column">
      <div class="electro-faq-intro">
        <span class="eyebrow">ВОПРОСЫ ПО ВЫКУПУ</span>
        <h2>Ответы об оценке холодильного оборудования <?= h($locationPhrase) ?></h2>
        <p>Если конкретной модели нет в списке или ситуация отличается от стандартной, опишите её в заявке — уточним детали индивидуально.</p>
        <a href="<?= h(preview_url('services/')) ?>">Услуги по работе с оборудованием <span aria-hidden="true">→</span></a>
      </div>
      <div class="electro-faq-list">
        <?php foreach ($faqItems as $index => $item): ?>
          <details class="electro-faq-item" <?= $index === 0 ? 'open' : '' ?>>
            <summary><?= h($item['question']) ?><span aria-hidden="true"></span></summary>
            <p><?= h($item['answer']) ?></p>
          </details>
        <?php endforeach; ?>
      </div>
    </div>
  </section>

  <section class="electro-form-section section" id="city-valuation-form">
    <div class="container electro-form-layout">
      <div class="electro-form-copy">
        <span class="eyebrow">ЗАЯВКА · <?= h($cityName) ?></span>
        <h2>Предложите холодильное оборудование к выкупу</h2>
        <p>Опишите, что находится на объекте, и приложите фотографии. Город уже указан в заявке; останется оставить контакт и основные сведения об оборудовании.</p>
        <div class="electro-form-promise"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg><span>Заявка относится к объекту: <?= h($cityName) ?></span></div>
        <div class="electro-form-promise"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg><span>Можно приложить до 5 фотографий или документов</span></div>
        <div class="electro-form-phone"><small>Можно связаться напрямую</small><a href="tel:<?= h($siteConfig['phone_link']) ?>"><?= h($siteConfig['phone_display']) ?></a></div>
      </div>
      <div class="electro-form-card">
        <div class="electro-form-card-heading"><span class="electro-form-mark">PS</span><span><strong>Форма оценки оборудования</strong><small>Обязательные поля отмечены *</small></span></div>
        <?php if (!empty($_GET['form_error'])): ?>
          <p class="site-form-error" role="alert">Не удалось отправить заявку. Проверьте имя, телефон и согласие на обработку данных, затем попробуйте ещё раз.</p>
        <?php endif; ?>
        <form class="site-contact-form electro-city-form" action="<?= h(preview_url('send-mail.php')) ?>" method="post" enctype="multipart/form-data">
          <input type="hidden" name="form_type" value="equipment_quote">
          <input type="hidden" name="source_page" value="<?= h('/' . $activeCity['slug'] . '/') ?>">
          <input type="hidden" name="city" value="<?= h($cityName) ?>">
          <div class="site-honeypot" aria-hidden="true"><label>Не заполняйте это поле<input type="text" name="company_website" value="" tabindex="-1" autocomplete="off"></label></div>
          <div class="site-quote-grid">
            <label class="site-quote-field">Ваше имя *
              <input type="text" name="name" autocomplete="name" minlength="2" maxlength="80" placeholder="Как к вам обращаться" required>
            </label>
            <label class="site-quote-field">Телефон *
              <input type="tel" name="phone" autocomplete="tel" inputmode="tel" minlength="7" maxlength="24" placeholder="+7 (___) ___-__-__" required>
            </label>
            <label class="site-quote-field">Тип и модель оборудования
              <input type="text" name="model" maxlength="180" placeholder="Например, чиллер или компрессор">
            </label>
            <label class="site-quote-field">Состояние
              <select name="condition">
                <option value="">Укажите состояние</option>
                <option value="Рабочее">Рабочее</option>
                <option value="Бывшее в эксплуатации">Бывшее в эксплуатации</option>
                <option value="Неисправное">Неисправное</option>
                <option value="Остановлено / не подключено">Остановлено / не подключено</option>
                <option value="На запчасти">На запчасти</option>
                <option value="Неизвестно">Неизвестно</option>
              </select>
            </label>
          </div>
          <label class="site-quote-field">Количество и описание
            <textarea name="message" rows="4" maxlength="5000" placeholder="Производитель, количество, комплектность, габариты, известные неисправности и условия доступа"></textarea>
          </label>
          <label class="site-quote-field electro-file-field">Фотографии и документы
            <input type="file" name="attachments[]" accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf" multiple>
            <small>До 5 файлов JPG, PNG, WEBP или PDF. Общий размер — до 8 МБ.</small>
          </label>
          <label class="site-quote-consent">
            <input type="checkbox" name="consent" value="yes" required>
            <span>Соглашаюсь на обработку персональных данных в соответствии с <a href="<?= h(preview_url('privacy-policy/')) ?>" target="_blank" rel="noopener noreferrer">политикой обработки персональных данных</a>.</span>
          </label>
          <button class="site-quote-submit" type="submit"><span>Отправить заявку на оценку</span><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12h15m-6-6 6 6-6 6"/></svg></button>
          <p class="site-quote-note">Отправка формы не обязывает к продаже. Условия обсуждаются после ознакомления с оборудованием.</p>
        </form>
      </div>
    </div>
  </section>
</div>

<div id="legacy-home-content">
  <?php require APP_ROOT . '/views/partials/service-area.php'; ?>
</div>
<script src="<?= h(preview_url('assets/js/gallery-lightbox.js')) ?>" defer></script>
<?php require APP_ROOT . '/views/footer.php'; ?>
