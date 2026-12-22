<?php
// Kleine hulpfuncties: foutpagina, JSON, adressen, groottes
defined('ANGSTDROP') or exit;

// Home-knop, alleen voor jezelf als je bent ingelogd; bezoekers zien niets
function homeKnop(): string {
    static $knop = null;
    if ($knop !== null) return $knop;
    $knop = '';
    if (isset($_COOKIE['linkverkorter'])) {
        startSessie();
        if (isIngelogd()) {
            $knop = '<p style="margin:0;padding:12px 16px 0;text-align:left"><a href="' . veilig($_SERVER['SCRIPT_NAME']) . '" style="display:inline-block;padding:7px 14px;border-radius:99px;background:#6675ff;color:#fff;font:600 14px system-ui,sans-serif;text-decoration:none">⌂ Home</a></p>';
        }
    }
    return $knop;
}

function stop(int $status, string $tekst): never {
    http_response_code($status);
    $knop = homeKnop();
    if ($knop === '') {
        header('Content-Type: text/plain; charset=utf-8');
        exit($tekst);
    }
    header('Content-Type: text/html; charset=utf-8');
    stuurCsp();
    exit('<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AngstDrop</title>' . cspStijl() . stijl() . '</style>'
        . $knop . '<main class="login"><p>' . veilig($tekst) . '</p></main></html>');
}

function json(int $status, array $inhoud): never {
    http_response_code($status);
    header('Content-Type: application/json');
    exit(json_encode($inhoud, JSON_UNESCAPED_SLASHES));
}

function veilig(string $tekst): string { return htmlspecialchars($tekst, ENT_QUOTES, 'UTF-8'); }

function veld(string $naam): string {
    $waarde = $_POST[$naam] ?? '';
    return is_string($waarde) ? trim($waarde) : '';
}

function isHttps(): bool {
    return (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off')
        || ($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https';
}

// Het adres waarop dit programma nu geopend is
function huidigAdres(): string {
    $map = rtrim(str_replace('\\', '/', dirname($_SERVER['SCRIPT_NAME'])), '/');
    return (isHttps() ? 'https' : 'http') . '://' . $_SERVER['HTTP_HOST'] . $map;
}

// Maak van invoer zoals "jouwsite.nl" een volledig adres; null als het ongeldig is
function netAdres(string $invoer): ?string {
    if (!preg_match('#^https?://#i', $invoer)) $invoer = 'https://' . $invoer;
    $invoer = rtrim(preg_replace('#/index\.php$#i', '', rtrim($invoer, '/')), '/');
    return preg_match('#^https?://[A-Za-z0-9.-]+(:\d{1,5})?(/[A-Za-z0-9._~-]+)*$#i', $invoer) ? $invoer : null;
}

// Volgorde: instelling op de pagina, dan BASIS_URL, anders het huidige domein
function basisUrl(): string {
    $domein = gegevens()['domein'] ?? '';
    if ($domein !== '') return $domein;
    return BASIS_URL !== '' ? rtrim(BASIS_URL, '/') : huidigAdres();
}

// Kleinste van onze eigen limiet en die van PHP, in bytes
function maxUpload(): int {
    $naarBytes = function (string $waarde): int {
        $getal = (int) $waarde;
        $macht = ['K' => 1, 'M' => 2, 'G' => 3][strtoupper(substr(trim($waarde), -1))] ?? 0;
        return $getal > 0 ? $getal * 1024 ** $macht : PHP_INT_MAX;
    };
    return min(MAX_MB * 1024 * 1024, $naarBytes(ini_get('upload_max_filesize')), $naarBytes(ini_get('post_max_size')));
}

function grootte(int $bytes): string {
    return $bytes >= 1048576 ? round($bytes / 1048576, 1) . ' MB' : max(1, round($bytes / 1024)) . ' KB';
}
