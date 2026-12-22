<?php
// Beveiliging van albums en mappen en nieuwe links maken
defined('ANGSTDROP') or exit;

// ---------- Beveiliging van albums en mappen geldt ook voor wat erin zit ----------
// Albums en gedeelde mappen met een wachtwoord of maximum waar dit item in zit
function beveiligdeHouders(string $code, array $links): array {
    $map = $links[$code]['map'] ?? '';
    return array_filter($links, fn($houder, $c) => (!empty($houder['wachtwoord']) || !empty($houder['max']))
        && ((isset($houder['album']) && in_array($code, $houder['album'], true)) || (isset($houder['inbox']) && (string) $c === $map)), ARRAY_FILTER_USE_BOTH);
}

// Onthoud een uur lang dat deze bezoeker een beperkte link heeft geopend
function markeerGezien(string $code): void {
    startSessie();
    $_SESSION['gezien'][$code] = time();
}

function heeftGezien(string $code): bool {
    if (!isset($_COOKIE['linkverkorter'])) return false;
    startSessie();
    return time() - ($_SESSION['gezien'][$code] ?? 0) < 3600;
}

// Verdwijnt een beveiligd album, dan blijven de bestanden erin beschermd
function erfBeveiliging(array &$data, string $code): void {
    $houder = $data['links'][$code] ?? [];
    if (empty($houder['wachtwoord']) && empty($houder['max'])) return;
    if (isset($houder['album'])) $inhoud = $houder['album'];
    elseif (isset($houder['inbox'])) $inhoud = array_keys(array_filter($data['links'], fn($i) => ($i['map'] ?? '') === $code));
    else return;
    foreach ($inhoud as $c) geefDoor($data, (string) $c, $houder, $code);
}

// Zet de beveiliging van een album of map op het item zelf
function geefDoor(array &$data, string $c, array $houder, string $houderCode): void {
    if (!isset($data['links'][$c])) return;
    if (!empty($houder['wachtwoord'])) $data['links'][$c]['wachtwoord'] ??= $houder['wachtwoord'];
    if (!empty($houder['max'])) $data['links'][$c]['prive'] = $houderCode;
}

// Een bestand uit een gedeelde map die verlopen of verwijderd is, is niet meer openbaar.
// Tenzij je het zelf weer openbaar maakt of in een eigen album zet.
function mapDicht(string $code, array $links): bool {
    $item = $links[$code] ?? [];
    if (empty($item['map']) || !empty($item['vrij'])) return false;
    $map = $links[$item['map']] ?? null;
    if ($map && ($map['verloopt'] === '' || $map['verloopt'] >= date('Y-m-d'))) return false;
    foreach ($links as $houder) {
        if (isset($houder['album']) && in_array($code, $houder['album'], true)) return false;
    }
    return true;
}

// Vraag om het wachtwoord van een beveiligde link
function vraagWachtwoord(array $item, string $code, string $naar = ''): void {
    if (empty($item['wachtwoord'])) return;
    startSessie();
    $bewijs = hash('sha256', $item['wachtwoord']);
    if (($_SESSION['open'][$code] ?? '') === $bewijs) return;
    $fout = '';
    if ($_SERVER['REQUEST_METHOD'] === 'POST') {
        $soort = 'slot-' . $code;
        $wacht = poging($soort, 10, 100);
        $invoer = is_string($_POST['linkww'] ?? null) ? $_POST['linkww'] : '';
        if ($wacht) {
            logboek("linkwachtwoord geblokkeerd ($code)");
            $fout = 'Te veel pogingen. Probeer het later opnieuw.';
        } elseif (password_verify($invoer, $item['wachtwoord'])) {
            wisLimiet($soort);
            session_regenerate_id(true);
            $_SESSION['open'][$code] = $bewijs;
            header('Location: ' . $_SERVER['SCRIPT_NAME'] . '?' . ($naar ?: $code) . (isset($_GET['raw']) ? '&raw' : ''), true, 303);
            exit;
        } else {
            telFout($soort, 100);
            logboek("verkeerd linkwachtwoord ($code)");
            $fout = 'Verkeerd wachtwoord.';
        }
    }
    http_response_code(401);
    header('Content-Type: text/html; charset=utf-8');
    header('Cache-Control: no-store');
    stuurCsp();
    exit('<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Beveiligd</title>' . cspStijl() . stijl() . '</style>'
        . homeKnop() . '<main class="login"><h1>Beveiligd.</h1><p class="grijs">Voer het wachtwoord in om verder te gaan.</p><p class="melding">' . $fout . '</p>'
        . '<form method="post" class="paneel"><label>Wachtwoord<input type="password" name="linkww" required autofocus></label><button class="hoofd breed">Openen</button></form></main></html>');
}

// Met een extra deel (bijvoorbeeld 'voorbeeld') altijd de gewone vorm: /?code&voorbeeld
function korteUrl(string $code, string $extra = ''): string {
    if ($extra !== '') return basisUrl() . '/?' . $code . '&' . $extra;
    $alias = (string) (gegevens()['links'][$code]['alias'] ?? '');
    $naam = $alias !== '' ? $alias : $code;
    return basisUrl() . (schoneLinks() && !file_exists(APPMAP . '/' . $naam) ? '/' : '/?') . $naam;
}

function geldigDoel(string $doel): bool { return (bool) preg_match('#^https?://[!-~\x80-\xff]+$#i', $doel); }

// Voeg een link toe; geeft [code, foutmelding] terug
function voegToe(string $doel, string $code, string $verloopt): array {
    if (!geldigDoel($doel) || strlen($doel) > 4000) return ['', 'Gebruik een geldige http(s)-link zonder spaties.'];
    if ($code !== '' && !preg_match('/^[A-Za-z0-9_-]{1,40}$/', $code)) return ['', 'Alleen letters, cijfers, - en _ in de naam.'];
    $fout = '';
    // Ophalen vóór het slot, zodat een trage Spotify niemand laat wachten
    $extra = spotifyInfo($doel);
    gegevens(function (array &$data) use ($doel, &$code, $verloopt, &$fout, $extra) {
        if ($code === '') {
            do { $code = bin2hex(random_bytes(5)); } while (isset($data['links'][$code]));
        }
        if (isset($data['links'][$code])) { $fout = 'Die naam bestaat al.'; return; }
        $data['links'][$code] = ['doel' => $doel, 'kliks' => 0, 'laatst' => '', 'verloopt' => $verloopt] + $extra;
    });
    return [$code, $fout];
}

if (strlen(WACHTWOORD) < 8 || WACHTWOORD === 'verander-mij') stop(500, 'Stel eerst een eigen wachtwoord in config.php in (minimaal 8 tekens).');
