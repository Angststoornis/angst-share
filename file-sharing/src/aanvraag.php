<?php
// Verzoeken van bezoekers: verwijderlink, doorsturen, bestand tonen en de ShareX-API
defined('ANGSTDROP') or exit;

// ---------- Verwijderlink van ShareX: eerst bevestigen, dan verwijderen ----------
if (isset($_GET['wis'], $_GET['sleutel']) && is_string($_GET['wis']) && is_string($_GET['sleutel'])) {
    $item = gegevens()['links'][$_GET['wis']] ?? null;
    if (!$item || !hash_equals($item['verwijdercode'] ?? bin2hex(random_bytes(8)), $_GET['sleutel'])) stop(404, 'Niet gevonden.');
    if ($_SERVER['REQUEST_METHOD'] === 'POST') {
        verwijderItem($_GET['wis']);
        stop(200, 'Bestand verwijderd.');
    }
    // De sleutel zit in dit adres: niet doorgeven aan andere sites, niet bewaren, niet indexeren
    header('Referrer-Policy: no-referrer');
    header('Cache-Control: no-store');
    header('X-Robots-Tag: noindex, nofollow');
    stuurCsp();
    header('Content-Type: text/html; charset=utf-8');
    exit('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' . cspStijl() . stijl() . '</style>'
        . homeKnop() . '<main class="login"><h1>Verwijderen?</h1><p>' . veilig($item['naam']) . '</p><form method="post"><button class="hoofd breed">Verwijderen</button></form></main>');
}

// ---------- Doorsturen of bestand tonen: /?code ----------
if (preg_match('/^_app\.(manifest|192|512)$/', $_SERVER['QUERY_STRING'] ?? '', $deel)) app($deel[1]);
if (($_SERVER['QUERY_STRING'] ?? '') === '_live') liveAntwoord();
if (array_key_first($_GET) === '_api') botApi();
ruimOp();
// Schone links: /naam is hetzelfde als /?naam (Apache stuurt onbekende paden naar dit bestand)
if (schoneLinks() && ($_SERVER['QUERY_STRING'] ?? '') === '') {
    $pad = rawurldecode((string) parse_url((string) ($_SERVER['REQUEST_URI'] ?? ''), PHP_URL_PATH));
    $submap = rtrim(str_replace('\\', '/', dirname((string) ($_SERVER['SCRIPT_NAME'] ?? '/'))), '/');
    if ($submap !== '' && str_starts_with($pad, $submap . '/')) $pad = substr($pad, strlen($submap));
    if (preg_match('#^/([A-Za-z0-9_-]{1,40})/?$#', $pad, $deel) && !file_exists(APPMAP . '/' . $deel[1])) $_GET = [$deel[1] => ''];
    elseif (!in_array($pad, ['', '/', '/index.php'], true)) stop(404, 'Niet gevonden.');
}
$code = oplossen((string) array_key_first($_GET));
if ($code !== '') homeKnop();
if ($code !== '' && ($_SERVER['REQUEST_METHOD'] !== 'POST' || isset($_POST['linkww']) || isset($_FILES['inzending']))) {
    // Rem op het raden van links: te vaak mis, dan tijdelijk niets meer
    $beheerder = homeKnop() !== '';
    if (!$beheerder && teller('onbekend') >= ONBEKEND_MAX) stop(429, 'Te veel onbekende links. Probeer het later opnieuw.');
    $link = gegevens()['links'][$code] ?? null;
    if (!$link) {
        if (!$beheerder) {
            limiet('onbekend', ONBEKEND_MAX, 600);
            if (teller('onbekend') === ONBEKEND_MAX) logboek('te veel onbekende links, geblokkeerd');
        }
        stop(404, 'Deze link bestaat niet.');
    }
    // Wie een beperkte map net opende, mag die nog gebruiken
    if (isVerlopen($link) && !(isset($link['inbox']) && ($link['verloopt'] === '' || $link['verloopt'] >= date('Y-m-d')) && heeftGezien($code))) stop(410, 'Deze link is verlopen.');
    if (!$beheerder && mapDicht($code, gegevens()['links'])) stop(410, 'Deze link is verlopen.');
    $houders = beveiligdeHouders($code, gegevens()['links']);
    if (isPreviewBot() && $_SERVER['REQUEST_METHOD'] !== 'POST') {
        $dicht = $houders || isset($link['prive']);
        $beveiligd = $dicht || !empty($link['wachtwoord']) || !empty($link['max']);
        $isBestand = isset($link['bestand']) && !isset($link['taal']);
        // Foto's en video's krijgt Discord direct; die toont hij zelf het mooist
        $media = $isBestand && (isAfbeelding($link['mime']) || in_array($link['mime'], ['video/mp4', 'video/webm'], true));
        $direct = $media && (isset($_GET['voorbeeld']) || str_starts_with($link['mime'], 'video/') || preg_match('/Discordbot|Slack-ImgProxy|TelegramBot/i', $_SERVER['HTTP_USER_AGENT']));
        if (!$beveiligd && $direct) verstuurBestand($link);
        // Gewone korte links sturen door, zodat de embed van de doelsite verschijnt
        if ($beveiligd || isset($link['bestand']) || isset($link['album']) || isset($link['inbox']) || isset($link['muziek'])) toonEmbed($dicht ? $link + ['wachtwoord' => 'x'] : $link, $code);
        header('Location: ' . $link['doel'], true, 302);
        exit;
    }
    vraagWachtwoord($link, $code);
    if (!$beheerder) {
        // Eerst de beveiliging van het album of de map waar dit in zit
        foreach ($houders as $houderCode => $houder) {
            if (!empty($houder['wachtwoord'])) vraagWachtwoord($houder, (string) $houderCode, $code);
            if (!empty($houder['max']) && !heeftGezien((string) $houderCode)) stop(403, 'Open deze link eerst via het album of de map.');
        }
        if (isset($link['prive']) && !heeftGezien($link['prive'])) stop(404, 'Deze link bestaat niet meer.');
    }
    if (isset($link['inbox'])) {
        // Een maximum telt één keer per bezoeker
        if (!empty($link['max']) && !heeftGezien($code)) {
            if ($_SERVER['REQUEST_METHOD'] === 'HEAD') exit;
            $toegestaan = false;
            gegevens(function (array &$data) use ($code, &$toegestaan) {
                if (!isset($data['links'][$code]) || isVerlopen($data['links'][$code])) return;
                $data['links'][$code]['kliks']++;
                $data['links'][$code]['laatst'] = date('d-m-Y H:i');
                $data['links'][$code]['gebruikt'] = time();
                $toegestaan = true;
            });
            if (!$toegestaan) stop(410, 'Deze link is verlopen.');
            markeerGezien($code);
        }
        if (isset($_GET['live']) && !empty($link['gedeeld'])) json(200, ['r' => md5(implode(',', array_keys(mapItems($code))))]);
        if (session_status() === PHP_SESSION_ACTIVE) session_write_close();
        if (isset($_FILES['inzending'])) ontvang($link, $code);
        if (isset($_GET['zip']) && !empty($link['gedeeld']) && empty($link['max'])) albumZip(['naam' => $link['naam'], 'album' => array_keys(mapItems($code))]);
        toonInbox($link, $code);
    }
    $beperkt = !empty($link['max']);
    // Bij een maximum telt elk verzoek, dus ook geen voorbeeld of deelverzoek
    if ($beperkt) unset($_SERVER['HTTP_RANGE']);
    if ($_SERVER['REQUEST_METHOD'] !== 'HEAD' && ($beperkt || (!isset($_GET['voorbeeld']) && !isset($_SERVER['HTTP_RANGE'])))) {
        $toegestaan = true;
        $opgebruikt = false;
        gegevens(function (array &$data) use ($code, &$toegestaan, &$opgebruikt) {
            // Controleren en tellen in één stap, zodat het maximum niet te omzeilen is
            if (!isset($data['links'][$code]) || isVerlopen($data['links'][$code])) { $toegestaan = false; return; }
            $data['links'][$code]['kliks']++;
            $data['links'][$code]['laatst'] = date('d-m-Y H:i');
            $data['links'][$code]['gebruikt'] = time();
            // Kliks per dag voor de grafiek, maximaal 30 dagen
            $vandaag = date('Y-m-d');
            $data['dagen'][$vandaag] = ($data['dagen'][$vandaag] ?? 0) + 1;
            $data['dagen'] = array_slice($data['dagen'], -30, null, true);
            $opgebruikt = !empty($data['links'][$code]['max']) && isVerlopen($data['links'][$code]);
        });
        if (!$toegestaan) stop(410, 'Deze link is verlopen.');
        if ($opgebruikt) meld('👀 Een beperkte link is opgebruikt: ' . korteUrl($code));
        if ($beperkt && isset($link['album'])) markeerGezien($code);
    }
    if (session_status() === PHP_SESSION_ACTIVE) session_write_close();
    if (isMuziekalbum($link)) toonMuziek($link, array_filter(albumItems($link), fn($n) => isset($n['muziek'])));
    if (isset($link['album'])) {
        if (isset($_GET['zip']) && empty($link['max'])) albumZip($link);
        toonAlbum($link, $code);
    }
    if (isset($link['taal']) && !isset($_GET['raw'])) toonCode($link, $code);
    if (isset($link['bestand'])) verstuurBestand($link);
    if ($beperkt && $_SERVER['REQUEST_METHOD'] === 'HEAD') exit;
    if (isset($link['muziek'])) toonMuziek($link);
    header('Cache-Control: no-store');
    header('Location: ' . $link['doel'], true, 302);
    exit;
}

// ---------- API voor ShareX ----------
if (isset($_SERVER['HTTP_X_API_KEY'])) {
    $wacht = limiet('api', API_PER_MINUUT, 60);
    if ($wacht) { header("Retry-After: $wacht"); json(429, ['error' => "Te veel verzoeken, wacht $wacht seconden"]); }
    $sleutel = geheimLezen((string) gegevens()['sleutel']);
    if ($sleutel === '' || !hash_equals($sleutel, $_SERVER['HTTP_X_API_KEY'])) {
        logboek('verkeerde API-sleutel');
        json(401, ['error' => 'Ongeldige API-sleutel']);
    }
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') json(405, ['error' => 'Gebruik POST']);
    if (isset($_FILES['file'])) {
        [$nieuw, $verwijdercode, $fout] = bewaarBestand($_FILES['file'], '');
        if (!$fout) meld('📤 Nieuwe upload via ShareX: ' . korteUrl($nieuw));
        $fout ? json(400, ['error' => $fout]) : json(200, [
            'url' => korteUrl($nieuw),
            'delete' => basisUrl() . '/index.php?wis=' . $nieuw . '&sleutel=' . $verwijdercode,
        ]);
    }
    if (veld('url') === '') json(400, ['error' => 'Niets ontvangen. Is het bestand te groot?']);
    [$nieuw, $fout] = voegToe(veld('url'), '', '');
    $fout ? json(400, ['error' => $fout]) : json(200, ['short' => korteUrl($nieuw)]);
}
