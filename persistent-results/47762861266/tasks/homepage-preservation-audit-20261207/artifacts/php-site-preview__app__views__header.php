<?php
if (!defined('PROM_PREVIEW_BOOTSTRAPPED')) {
    http_response_code(404);
    exit;
}
global $siteConfig;
$pageTitle = isset($pageTitle) ? (string) $pageTitle : $siteConfig['site_name'];
$pageDescription = isset($pageDescription) ? (string) $pageDescription : $siteConfig['tagline'];
$activePage = isset($activePage) ? (string) $activePage : '';
?>
<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex,nofollow">
  <meta name="description" content="<?= h($pageDescription) ?>">
  <title><?= h($pageTitle) ?> — <?= h($siteConfig['site_name']) ?></title>
  <link rel="stylesheet" href="<?= h(preview_url('assets/css/site.css')) ?>">
  <link rel="stylesheet" href="<?= h(preview_url('assets/css/components.css')) ?>">
  <link rel="stylesheet" href="<?= h(preview_url('assets/css/responsive.css')) ?>">
</head>
<body>
<a class="skip-link" href="#main">Перейти к содержимому</a>
<header class="site-header">
  <div class="container header-row">
    <a class="brand" href="<?= h(preview_url()) ?>" aria-label="PROM-SKUPKA — главная">
      <?php if (!empty($siteConfig['logo_url'])): ?>
        <img src="<?= h($siteConfig['logo_url']) ?>" alt="" width="44" height="44">
      <?php else: ?>
        <span class="brand-monogram" aria-hidden="true">PS</span>
      <?php endif; ?>
      <span class="brand-copy"><strong>PROM-SKUPKA</strong><small>ПРОМЫШЛЕННЫЙ ХОЛОД</small></span>
    </a>
    <nav class="desktop-nav" aria-label="Основная навигация">
      <?php foreach (preview_navigation() as $item): ?>
        <a class="<?= $activePage === $item['key'] ? 'is-active' : '' ?>" href="<?= h(preview_url($item['path'])) ?>"><?= h($item['label']) ?></a>
      <?php endforeach; ?>
    </nav>
    <div class="header-actions">
      <a class="header-phone" href="tel:<?= h($siteConfig['phone_link']) ?>"><?= h($siteConfig['phone_display']) ?></a>
      <button class="button button-primary header-contact" type="button" data-open-contact>Связаться</button>
      <button class="menu-toggle" type="button" aria-expanded="false" aria-controls="mobile-nav" data-menu-toggle>
        <span class="sr-only">Открыть меню</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg>
      </button>
    </div>
  </div>
  <nav class="mobile-nav container" id="mobile-nav" aria-label="Мобильная навигация" hidden>
    <?php foreach (preview_navigation() as $item): ?>
      <a class="<?= $activePage === $item['key'] ? 'is-active' : '' ?>" href="<?= h(preview_url($item['path'])) ?>"><?= h($item['label']) ?></a>
    <?php endforeach; ?>
    <button class="button button-primary" type="button" data-open-contact>Связаться с нами</button>
  </nav>
</header>
<main id="main">
