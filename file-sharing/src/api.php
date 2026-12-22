<?php
// API voor bots (eigen sleutels met eigen rechten)
defined('ANGSTDROP') or exit;

// ---------- API voor bots (bijvoorbeeld Discord): eigen sleutels met eigen rechten ----------
const API_RECHTEN = ['uploaden' => 'Uploaden en links maken', 'lezen' => 'Lijst en info lezen', 'verwijderen' => 'Eigen uploads verwijderen'];

function apiHash(string $sleutel): string { return hash('sha256', $sleutel); }

// Geeft de sleutel één keer terug; opgeslagen wordt alleen een hash
function nieuweApiSleutel(string $naam, array $rechten): string {
    $sleutel = 'adk_' . bin2hex(random_bytes(24));
    $id = bin2hex(random_bytes(4));
    gegevens(function (array &$data) use ($id, $naam, $rechten, $sleutel) {
        $data['api'][$id] = ['naam' => $naam, 'hash' => apiHash($sleutel), 'rechten' => $rechten, 'gemaakt' => date('Y-m-d H:i'), 'laatst' => '', 'tijd' => 0];
    });
    return $sleutel;
}

function apiKop(string $naam): string {
    $alle = function_exists('getallheaders') ? getallheaders() : [];
    foreach ($alle as $k => $v) if (strcasecmp((string) $k, $naam) === 0) return (string) $v;
    return (string) ($_SERVER['HTTP_' . strtoupper(str_replace('-', '_', $naam))] ?? '');
}

function apiItem(string $code, array $item): array {
    $soort = isset($item['inbox']) ? 'map' : (isset($item['album']) ? 'album' : (isset($item['muziek']) ? 'muziek' : (isset($item['taal']) ? 'code' : (isset($item['bestand']) ? 'bestand' : 'link'))));
    $uit = ['code' => $code, 'soort' => $soort, 'naam' => itemNaam($item), 'url' => korteUrl($code), 'kliks' => (int) ($item['kliks'] ?? 0),
        'gemaakt' => !empty($item['gemaakt']) ? date('Y-m-d H:i', (int) $item['gemaakt']) : '', 'laatst_geopend' => $item['laatst'] ?? '', 'verloopt' => $item['verloopt'] ?? '', 'beveiligd' => !empty($item['wachtwoord']) || !empty($item['max'])];
    if (isset($item['bestand'])) $uit += ['mime' => $item['mime'] ?? '', 'grootte' => (int) ($item['grootte'] ?? 0)];
    if (isset($item['doel']) && $item['doel'] !== '') $uit['doel'] = $item['doel'];
    if (isset($item['album'])) $uit['aantal'] = count($item['album']);
    if (isset($item['album']) && isMuziekalbum($item)) $uit['muziekalbum'] = true;
    return $uit;
}

function apiVerloopt(): string {
    $dagen = (int) veld('verloopt_dagen');
    return $dagen > 0 ? date('Y-m-d', strtotime('+' . min($dagen, 3650) . ' days')) : '';
}

function botApi(): never {
    header('Cache-Control: no-store');
    $fout = fn(int $status, string $tekst) => json($status, ['ok' => false, 'fout' => $tekst]);
    if (teller('botfout') >= 20) { header('Retry-After: 900'); $fout(429, 'Te veel foute sleutels. Probeer het later opnieuw.'); }
    $kop = apiKop('Authorization');
    $sleutel = preg_match('/^Bearer\s+(\S+)$/i', $kop, $d) ? $d[1] : trim(apiKop('X-Bot-Key'));
    $id = '';
    $rechten = [];
    if (preg_match('/^adk_[0-9a-f]{48}$/', $sleutel)) {
        $hash = apiHash($sleutel);
        foreach (gegevens()['api'] as $i => $k) {
            if (hash_equals((string) $k['hash'], $hash)) { $id = (string) $i; $rechten = (array) $k['rechten']; }
        }
    }
    if ($id === '') {
        limiet('botfout', PHP_INT_MAX, 900);
        logboek('onbekende bot-sleutel');
        $fout(401, 'Ongeldige of ingetrokken sleutel. Gebruik de header Authorization: Bearer <sleutel>.');
    }
    $wacht = limiet('bot-' . $id, API_BOT_PER_MINUUT, 60, true);
    if ($wacht) { header("Retry-After: $wacht"); $fout(429, "Te veel verzoeken, wacht $wacht seconden."); }
    // Laatst gebruikt bijhouden, hooguit eens per minuut
    if (time() - (int) (gegevens()['api'][$id]['tijd'] ?? 0) > 60) {
        gegevens(function (array &$data) use ($id) {
            if (isset($data['api'][$id])) { $data['api'][$id]['tijd'] = time(); $data['api'][$id]['laatst'] = date('Y-m-d H:i'); }
        });
    }
    // JSON-body werkt net als een formulier
    if (str_contains(strtolower(apiKop('Content-Type')), 'application/json')) {
        $body = json_decode((string) file_get_contents('php://input'), true);
        foreach (is_array($body) ? $body : [] as $naam => $waarde) {
            if (is_scalar($waarde)) $_POST[(string) $naam] = (string) $waarde;
        }
    }
    $mag = fn(string $recht) => in_array($recht, $rechten, true);
    $nodig = function (string $recht) use ($mag, $fout) { if (!$mag($recht)) $fout(403, "Deze sleutel mist het recht '$recht'."); };
    $post = function () use ($fout) { if ($_SERVER['REQUEST_METHOD'] !== 'POST') $fout(405, 'Gebruik POST.'); };
    $naam = gegevens()['api'][$id]['naam'];
    $tag = function (string $code) use ($id) {
        gegevens(function (array &$data) use ($code, $id) { if (isset($data['links'][$code])) $data['links'][$code]['api'] = $id; });
    };
    $actie = (string) $_GET['_api'];
    if ($actie === 'ik') {
        json(200, ['ok' => true, 'naam' => $naam, 'rechten' => array_values($rechten), 'gemaakt' => gegevens()['api'][$id]['gemaakt'] ?? '', 'basis' => basisUrl()]);
    }
    if ($actie === 'upload') {
        $post(); $nodig('uploaden');
        $bestand = $_FILES['file'] ?? $_FILES['bestand'] ?? null;
        if (!$bestand || is_array($bestand['name'] ?? null)) $fout(400, 'Stuur één bestand mee in het veld "file" (multipart/form-data). Is het te groot?');
        $album = veld('album');
        if (linkwwTeKort(veld('wachtwoord'))) $fout(400, LINKWW_TEKST);
        if ($album !== '' && !isset(gegevens()['links'][$album]['album'])) $fout(404, 'Dat album bestaat niet.');
        [$nieuw, $verwijdercode, $melding] = bewaarBestand($bestand, apiVerloopt());
        if ($melding !== '') $fout(400, $melding);
        $_POST['linkwachtwoord'] = veld('wachtwoord');
        $_POST['max'] = veld('max_opens');
        pasOpties($nieuw);
        $tag($nieuw);
        if ($album !== '') inAlbum($album, $nieuw);
        meld('🤖 Upload via bot ' . $naam . ': ' . korteUrl($nieuw));
        json(200, ['ok' => true] + apiItem($nieuw, gegevens()['links'][$nieuw]) + ['verwijder_url' => basisUrl() . '/index.php?wis=' . $nieuw . '&sleutel=' . $verwijdercode]);
    }
    if ($actie === 'verkort') {
        $post(); $nodig('uploaden');
        $album = veld('album');
        if (linkwwTeKort(veld('wachtwoord'))) $fout(400, LINKWW_TEKST);
        if ($album !== '' && !isset(gegevens()['links'][$album]['album'])) $fout(404, 'Dat album bestaat niet.');
        if ($album !== '' && !isMuziekalbum(gegevens()['links'][$album])) $fout(400, 'Dat is geen muziekalbum. Link-items kunnen alleen in een muziekalbum.');
        if ($album !== '' && !preg_match(SPOTIFY, veld('url'))) $fout(400, 'Alleen Spotify-links kunnen in een muziekalbum.');
        [$nieuw, $melding] = voegToe(veld('url'), strtolower(veld('naam')) === '' ? '' : veld('naam'), apiVerloopt());
        if ($melding !== '') $fout(400, $melding);
        $_POST['linkwachtwoord'] = veld('wachtwoord');
        $_POST['max'] = veld('max_opens');
        pasOpties($nieuw);
        $tag($nieuw);
        if ($album !== '') inAlbum($album, $nieuw);
        json(200, ['ok' => true] + apiItem($nieuw, gegevens()['links'][$nieuw]));
    }
    if ($actie === 'album') {
        $post(); $nodig('uploaden');
        $nieuw = maakAlbum(substr(veld('naam'), 0, 80), veld('muziek') === '1');
        $tag($nieuw);
        json(200, ['ok' => true] + apiItem($nieuw, gegevens()['links'][$nieuw]));
    }
    if ($actie === 'info') {
        $nodig('lezen');
        $code = oplossen((string) ($_GET['code'] ?? ''));
        $item = gegevens()['links'][$code] ?? null;
        if (!$item) $fout(404, 'Niet gevonden.');
        json(200, ['ok' => true] + apiItem($code, $item));
    }
    if ($actie === 'lijst') {
        $nodig('lezen');
        $max = max(1, min(100, (int) ($_GET['limiet'] ?? 25)));
        $soort = (string) ($_GET['soort'] ?? '');
        $uit = [];
        foreach (array_reverse(gegevens()['links'], true) as $c => $item) {
            $rij = apiItem((string) $c, $item);
            if ($soort !== '' && $rij['soort'] !== $soort) continue;
            $uit[] = $rij;
            if (count($uit) >= $max) break;
        }
        json(200, ['ok' => true, 'aantal' => count($uit), 'items' => $uit]);
    }
    if ($actie === 'wrapped') {
        $nodig('lezen');
        json(200, ['ok' => true] + wrappedGegevens(max(1, min(30, (int) ($_GET['dagen'] ?? 7)))));
    }
    if ($actie === 'verwijder') {
        $post(); $nodig('verwijderen');
        $code = oplossen(veld('code'));
        $item = gegevens()['links'][$code] ?? null;
        if (!$item) $fout(404, 'Niet gevonden.');
        // Een bot ruimt alleen op wat hij zelf heeft gemaakt
        if (($item['api'] ?? '') !== $id) $fout(403, 'Deze sleutel mag alleen eigen uploads verwijderen.');
        verwijderItem($code);
        logboek("bot $naam verwijderde $code");
        json(200, ['ok' => true, 'verwijderd' => $code, 'prullenbak_dagen' => prullenbakDagen(gegevens())]);
    }
    $fout(404, 'Onbekende actie. Kies uit: ik, upload, verkort, album, info, lijst, wrapped, verwijder.');
}
