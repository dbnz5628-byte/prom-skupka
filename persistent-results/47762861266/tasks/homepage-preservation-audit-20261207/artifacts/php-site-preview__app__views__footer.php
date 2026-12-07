<?php
if (!defined('PROM_PREVIEW_BOOTSTRAPPED')) {
    http_response_code(404);
    exit;
}
global $siteConfig;
?>
</main>
<footer class="site-footer">
  <div class="container footer-grid">
    <div class="footer-brand-block">
      <a class="brand brand-footer" href="<?= h(preview_url()) ?>"><span class="brand-monogram" aria-hidden="true">PS</span><span class="brand-copy"><strong>PROM-SKUPKA</strong><small>ПРОМЫШЛЕННЫЙ ХОЛОД</small></span></a>
      <p>Выкуп промышленного холодильного оборудования, компрессорных агрегатов, испарителей и конденсаторов.</p>
      <span class="footer-region"><?= h($siteConfig['region']) ?></span>
    </div>
    <div>
      <h2 class="footer-heading">Навигация</h2>
      <nav class="footer-nav" aria-label="Навигация в подвале">
        <?php foreach (preview_navigation() as $item): ?>
          <a href="<?= h(preview_url($item['path'])) ?>"><?= h($item['label']) ?></a>
        <?php endforeach; ?>
      </nav>
    </div>
    <div>
      <h2 class="footer-heading">Контакты</h2>
      <div class="footer-contact-list">
        <a href="tel:<?= h($siteConfig['phone_link']) ?>"><?= h($siteConfig['phone_display']) ?></a>
        <a href="mailto:<?= h($siteConfig['email']) ?>"><?= h($siteConfig['email']) ?></a>
        <a href="<?= h($siteConfig['whatsapp_url']) ?>" target="_blank" rel="noopener noreferrer">WhatsApp</a>
        <a href="<?= h($siteConfig['max_url']) ?>" target="_blank" rel="noopener noreferrer">MAX</a>
      </div>
    </div>
    <div>
      <h2 class="footer-heading">Документы</h2>
      <nav class="footer-nav" aria-label="Юридическая информация">
        <a href="<?= h(preview_url('privacy-policy/')) ?>">Политика обработки персональных данных</a>
        <a href="<?= h(preview_url('personal-data-consent/')) ?>">Согласие на обработку персональных данных</a>
        <a href="<?= h(preview_url('site-owner-info/')) ?>">Сведения о владельце сайта</a>
      </nav>
    </div>
  </div>
  <div class="container footer-bottom"><span>© <?= date('Y') ?> PROM-SKUPKA</span><a href="#main">Наверх ↑</a></div>
</footer>

<div class="contact-overlay" data-contact-overlay hidden></div>
<aside class="contact-drawer" id="contact-drawer" aria-label="Контактная информация" aria-hidden="true" hidden>
  <div class="drawer-header"><div><span class="eyebrow">PROM-SKUPKA</span><h2>Свяжитесь с нами</h2></div><button class="drawer-close" type="button" aria-label="Закрыть" data-close-contact>×</button></div>
  <p>Расскажите, какое оборудование хотите продать, и укажите его местонахождение.</p>
  <a class="drawer-contact" href="tel:<?= h($siteConfig['phone_link']) ?>"><span>Телефон</span><strong><?= h($siteConfig['phone_display']) ?></strong></a>
  <a class="drawer-contact" href="mailto:<?= h($siteConfig['email']) ?>"><span>Электронная почта</span><strong><?= h($siteConfig['email']) ?></strong></a>
  <a class="button button-primary drawer-button" href="<?= h($siteConfig['whatsapp_url']) ?>" target="_blank" rel="noopener noreferrer">Написать в WhatsApp</a>
  <a class="button button-secondary drawer-button" href="<?= h($siteConfig['max_url']) ?>" target="_blank" rel="noopener noreferrer">Открыть MAX</a>
</aside>
<script src="<?= h(preview_url('assets/js/site.js')) ?>" defer></script>
</body>
</html>
