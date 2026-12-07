<?php
declare(strict_types=1);

/*
 * PHP preview bootstrap.
 * Direct requests are blocked; pages include this file from within the preview.
 */
$requestedScript = $_SERVER['SCRIPT_FILENAME'] ?? '';
if ($requestedScript !== '' && realpath($requestedScript) === realpath(__FILE__)) {
    http_response_code(404);
    exit;
}

if (!defined('PROM_PREVIEW_BOOTSTRAPPED')) {
    define('PROM_PREVIEW_BOOTSTRAPPED', true);
}
if (!defined('APP_ROOT')) {
    define('APP_ROOT', __DIR__);
}
if (!defined('SITE_ROOT')) {
    define('SITE_ROOT', dirname(__DIR__));
}

$siteConfig = require APP_ROOT . '/config/site.php';
if (!defined('SITE_BASE_PATH')) {
    define('SITE_BASE_PATH', (string) $siteConfig['base_path']);
}

function h(?string $value): string
{
    return htmlspecialchars($value ?? '', ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

function preview_url(string $path = ''): string
{
    $path = ltrim($path, '/');
    return SITE_BASE_PATH . ($path === '' ? '/' : '/' . $path);
}

function preview_navigation(): array
{
    return [
        ['key' => 'home', 'label' => 'Главная', 'path' => ''],
        ['key' => 'equipment', 'label' => 'Оборудование', 'path' => 'equipment/'],
        ['key' => 'services', 'label' => 'Услуги', 'path' => 'services/'],
        ['key' => 'prices', 'label' => 'Оценка и цены', 'path' => 'prices/'],
        ['key' => 'gallery', 'label' => 'Галерея', 'path' => 'gallery/'],
        ['key' => 'geography', 'label' => 'География', 'path' => 'geography/'],
        ['key' => 'contacts', 'label' => 'Контакты', 'path' => 'contacts/'],
    ];
}
