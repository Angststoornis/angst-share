<?php
// Installeren op je telefoon (manifest en icoon)
defined('ANGSTDROP') or exit;

// ---------- Installeren op je telefoon ----------
function app(string $deel): never {
    header('Cache-Control: public, max-age=86400');
    if ($deel === 'manifest') {
        header('Content-Type: application/manifest+json');
        exit(json_encode([
            'name' => 'AngstDrop', 'short_name' => 'AngstDrop', 'start_url' => 'index.php', 'display' => 'standalone',
            'background_color' => '#0b0d1a', 'theme_color' => '#0b0d1a',
            'icons' => [
                ['src' => 'index.php?_app.192', 'sizes' => '192x192', 'type' => 'image/png'],
                ['src' => 'index.php?_app.512', 'sizes' => '512x512', 'type' => 'image/png'],
            ],
        ]));
    }
    header('Content-Type: image/png');
    exit(base64_decode($deel === '512' ? ICOON_512 : ICOON_192));
}
