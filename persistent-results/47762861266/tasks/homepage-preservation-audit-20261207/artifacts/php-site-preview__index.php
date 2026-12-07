<?php
require_once __DIR__ . '/app/bootstrap.php';
$pageTitle = 'Главная';
$pageDescription = 'Выкуп промышленного холодильного оборудования, оценка, демонтаж и вывоз по всей России.';
$activePage = 'home';
require APP_ROOT . '/views/header.php';
?>
<section class="hero">
  <div class="container hero-grid">
    <div class="hero-copy">
      <span class="eyebrow">PROM-SKUPKA · ВЫКУП ОБОРУДОВАНИЯ</span>
      <h1>Выкупаем промышленное холодильное оборудование</h1>
      <p class="hero-lead">Оценка, демонтаж, погрузка и вывоз оборудования. Работаем по всей России.</p>
      <div class="hero-actions">
        <a class="button button-primary" href="<?= h(preview_url('contacts/')) ?>">Оценить оборудование</a>
        <button class="button button-secondary" type="button" data-open-contact>Связаться с нами</button>
      </div>
      <ul class="hero-points">
        <li>Рассматриваем оборудование разных типов и состояний</li>
        <li>Обсуждаем условия до начала работ</li>
        <li>Организуем выезд по согласованию</li>
      </ul>
    </div>
    <div class="hero-panel" aria-label="Информация о направлениях выкупа">
      <span class="panel-kicker">ОСНОВНЫЕ НАПРАВЛЕНИЯ</span>
      <div class="panel-stat"><strong>01</strong><span>Компрессорные агрегаты</span></div>
      <div class="panel-stat"><strong>02</strong><span>Испарители и конденсаторы</span></div>
      <div class="panel-stat"><strong>03</strong><span>Промышленные холодильные системы</span></div>
      <div class="panel-note">Расскажите, какое оборудование хотите продать, — обсудим оценку и дальнейшие действия.</div>
    </div>
  </div>
</section>

<section class="section">
  <div class="container">
    <div class="section-heading">
      <span class="eyebrow">ЧТО ВЫКУПАЕМ</span>
      <h2>Основные категории оборудования</h2>
      <p>Для каждого направления предусмотрена отдельная страница с подробной информацией.</p>
    </div>
    <div class="card-grid">
      <a class="info-card" href="<?= h(preview_url('equipment/compressors/')) ?>"><span class="card-number">01</span><h3>Компрессоры и агрегаты</h3><p>Промышленные компрессоры, компрессорные станции и агрегаты.</p><span class="card-link">Подробнее →</span></a>
      <a class="info-card" href="<?= h(preview_url('equipment/evaporators/')) ?>"><span class="card-number">02</span><h3>Испарители</h3><p>Испарительное оборудование для холодильных систем.</p><span class="card-link">Подробнее →</span></a>
      <a class="info-card" href="<?= h(preview_url('equipment/condensers/')) ?>"><span class="card-number">03</span><h3>Конденсаторы</h3><p>Воздушные и водяные конденсаторы различных типов.</p><span class="card-link">Подробнее →</span></a>
      <a class="info-card" href="<?= h(preview_url('equipment/refrigeration/')) ?>"><span class="card-number">04</span><h3>Холодильное оборудование</h3><p>Промышленные холодильные установки и комплектующие.</p><span class="card-link">Подробнее →</span></a>
    </div>
  </div>
</section>

<section class="section section-muted">
  <div class="container split-section">
    <div>
      <span class="eyebrow">КАК МЫ РАБОТАЕМ</span>
      <h2>Понятный порядок работы</h2>
      <p>Сначала знакомимся с оборудованием и исходными данными, затем согласовываем оценку и возможные работы.</p>
    </div>
    <div class="steps">
      <div class="step"><b>01</b><div><h3>Заявка и информация</h3><p>Вы отправляете фотографии, описание, модель и город.</p></div></div>
      <div class="step"><b>02</b><div><h3>Обсуждение и оценка</h3><p>Уточняем состояние и согласовываем дальнейшие условия.</p></div></div>
      <div class="step"><b>03</b><div><h3>Организация работ</h3><p>При согласовании организуем демонтаж, погрузку и вывоз.</p></div></div>
    </div>
  </div>
</section>

<section class="section">
  <div class="container cta-panel">
    <div><span class="eyebrow">ЕСТЬ ОБОРУДОВАНИЕ НА ПРОДАЖУ?</span><h2>Отправьте информацию для оценки</h2><p>Укажите тип оборудования, состояние и местонахождение. Мы свяжемся с вами для уточнения деталей.</p></div>
    <a class="button button-primary" href="<?= h(preview_url('contacts/')) ?>">Оставить заявку</a>
  </div>
</section>
<?php require APP_ROOT . '/views/footer.php'; ?>
