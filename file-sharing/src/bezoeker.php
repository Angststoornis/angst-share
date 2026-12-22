<?php
// Bezoeker, opslagruimte en Discord-meldingen
defined('ANGSTDROP') or exit;

// ---------- Bezoeker, opslag en meldingen ----------
// Valt een adres in een bereik zoals 172.18.0.5 of 172.18.0.0/16?
function inBereik(string $ip, string $bereik): bool {
    [$net, $lengte] = explode('/', $bereik, 2) + [1 => null];
    $a = @inet_pton($ip);
    $b = @inet_pton($net);
    if ($a === false || $b === false || strlen($a) !== strlen($b)) return false;
    $bits = $lengte === null ? strlen($a) * 8 : max(0, min(strlen($a) * 8, (int) $lengte));
    $heel = intdiv($bits, 8);
    if (substr($a, 0, $heel) !== substr($b, 0, $heel)) return false;
    $rest = $bits % 8;
    return $rest === 0 || (ord($a[$heel]) >> (8 - $rest)) === (ord($b[$heel]) >> (8 - $rest));
}

// Achter een Cloudflare Tunnel staat het echte IP in een eigen header
function bezoekerIp(): string {
    $ip = $_SERVER['REMOTE_ADDR'] ?? '';
    $cf = $_SERVER['HTTP_CF_CONNECTING_IP'] ?? '';
    $intern = !filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE);
    // Met ANGSTDROP_PROXY geloven we de header alleen van precies die adressen
    $proxies = preg_split('/[\s,]+/', (string) getenv('ANGSTDROP_PROXY'), -1, PREG_SPLIT_NO_EMPTY);
    if ($proxies) $intern = (bool) array_filter($proxies, fn($bereik) => inBereik($ip, $bereik));
    return $intern && filter_var($cf, FILTER_VALIDATE_IP) ? $cf : $ip;
}

// Bij IPv6 wisselt het laatste deel vaak, daar telt alleen het netwerkdeel (/64)
function netwerk(string $ip): string {
    $bytes = @inet_pton($ip);
    if ($bytes === false) return '';
    return strlen($bytes) === 16 ? substr($bytes, 0, 8) : $bytes;
}

// Vertrouwde adressen slaan alleen de gezamenlijke limiet over. De limiet per adres blijft,
// want vanaf het eigen netwerk is een IP-adres na te maken.
function isVertrouwd(): bool {
    $eigen = netwerk(bezoekerIp());
    return $eigen !== '' && in_array($eigen, array_map('netwerk', gegevens()['vertrouwd']), true);
}

function gebruikteOpslag(): int { return array_sum(array_column(gegevens()['links'], 'grootte')); }

// Past er nog zoveel bij, binnen de limiet en op de schijf?
function heeftRuimte(int $extra): bool {
    $limiet = (float) gegevens()['opslaglimiet'] * 1024 ** 3;
    if ($limiet > 0 && gebruikteOpslag() + $extra > $limiet) return false;
    $vrij = @disk_free_space(APPMAP);
    // Houd altijd 200 MB vrij voor de server zelf
    return $vrij === false || $vrij - $extra > 200 * 1024 * 1024;
}

// Stuur een melding naar Discord, als er een webhook is ingesteld
function meld(string $tekst): bool {
    $webhook = geheimLezen((string) gegevens()['webhook']);
    if ($webhook === '') return false;
    $context = stream_context_create(['http' => [
        'method' => 'POST', 'header' => "Content-Type: application/json\r\n", 'timeout' => 3,
        'content' => json_encode(['content' => substr($tekst, 0, 1800), 'allowed_mentions' => ['parse' => []]], JSON_INVALID_UTF8_SUBSTITUTE),
    ]]);
    return @file_get_contents($webhook, false, $context) !== false;
}
