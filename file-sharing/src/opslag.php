<?php
// Korte namen, uploads opslaan, code opslaan en de prullenbak
defined('ANGSTDROP') or exit;

// ---------- Korte namen per album: /zomer in plaats van /?a3f9... ----------
function schoneLinks(): bool { return getenv('ANGSTDROP_SCHONE_LINKS') === '1'; }

// Vertaalt een korte naam naar de echte code; onbekende namen blijven zoals ze zijn
function oplossen(string $naam): string {
    $links = gegevens()['links'];
    if ($naam === '' || isset($links[$naam])) return $naam;
    $klein = strtolower($naam);
    foreach ($links as $code => $link) {
        if (($link['alias'] ?? '') === $klein) return (string) $code;
    }
    return $naam;
}

// Sla een upload op; geeft [code, verwijdercode, foutmelding] terug
// Past dit nog, gerekend met de gegevens onder het slot?
function pastInOpslag(array $data, int $extra, string $map = ''): bool {
    $limiet = (float) $data['opslaglimiet'] * 1024 ** 3;
    if ($limiet > 0 && array_sum(array_column($data['links'], 'grootte')) + $extra > $limiet) return false;
    if ($map === '') return true;
    $ruimte = (int) ($data['links'][$map]['ruimte'] ?? 0) * 1024 * 1024;
    $inMap = array_filter($data['links'], fn($item) => ($item['map'] ?? '') === $map);
    return $ruimte === 0 || array_sum(array_column($inMap, 'grootte')) + $extra <= $ruimte;
}

function bewaarBestand(mixed $upload, string $verloopt, string $map = '', string $van = ''): array {
    if (!is_array($upload) || !is_int($upload['error'] ?? null)) return ['', '', 'Geen bestand ontvangen.'];
    if ($upload['error'] !== UPLOAD_ERR_OK || $upload['size'] > maxUpload()) {
        return ['', '', 'Upload mislukt. Maximaal ' . grootte(maxUpload()) . '.'];
    }
    if (!heeftRuimte((int) $upload['size'])) return ['', '', 'De opslag is vol.'];
    if (!is_dir(UPLOADMAP) && !@mkdir(UPLOADMAP, 0750)) return ['', '', 'Kan de map bestanden niet maken.'];
    // Lege index en .htaccess zodat de map niet rechtstreeks te bekijken is
    if (!is_file(UPLOADMAP . '/.htaccess')) file_put_contents(UPLOADMAP . '/.htaccess', "Require all denied\n");
    if (!is_file(UPLOADMAP . '/index.html')) file_put_contents(UPLOADMAP . '/index.html', '');

    $mime = class_exists('finfo') ? (new finfo(FILEINFO_MIME_TYPE))->file($upload['tmp_name']) : false;
    // Willekeurige naam met .bin: een upload kan zo nooit als script worden uitgevoerd
    $opslag = bin2hex(random_bytes(16)) . '.bin';
    // Eerst bekijken (zolang het nog leesbaar is), daarna pas opslaan
    $tijdelijk = $upload['tmp_name'];
    if (!is_uploaded_file($tijdelijk)) return ['', '', 'Opslaan mislukt.'];

    $naam = basename(str_replace('\\', '/', (string) $upload['name']));
    if (!preg_match('//u', $naam)) $naam = 'bestand';
    $verwijdercode = bin2hex(random_bytes(16));
    $taal = isCodeBestand($naam, $tijdelijk) ? taalVanNaam($naam) : '';
    // Foto's krijgen geen locatie of andere verborgen gegevens mee (instelbaar)
    $soort = exifAan() ? fotoSoort($tijdelijk) : '';
    if ($soort !== '') $velden = schrijfBestand(schoneBlokken($tijdelijk, $soort), UPLOADMAP . '/' . $opslag, geheim() !== null);
    else $velden = geheim() === null
        ? (move_uploaded_file($tijdelijk, UPLOADMAP . '/' . $opslag) ? [] : null)
        : schrijfBestand(bestandsBlokken($tijdelijk), UPLOADMAP . '/' . $opslag, true);
    if ($velden === null) return ['', '', $soort !== '' ? 'Deze foto kon niet worden opgeschoond en is niet opgeslagen.' : 'Opslaan mislukt.'];
    $echteGrootte = $soort !== '' ? (int) ($velden['plen'] ?? filesize(UPLOADMAP . '/' . $opslag)) : (int) $upload['size'];
    // Bij .txt kan het van alles zijn (ShareX tekst), dus laat de browser raden
    if ($taal === 'plaintext') $taal = 'auto';
    $code = '';
    gegevens(function (array &$data) use (&$code, $opslag, $naam, $mime, $upload, $verloopt, $verwijdercode, $taal, $velden, $map, $van, $echteGrootte, $soort) {
        if (!pastInOpslag($data, (int) $upload['size'], $map)) return;
        do { $code = bin2hex(random_bytes(8)); } while (isset($data['links'][$code]));
        $data['links'][$code] = [
            'doel' => '', 'bestand' => $opslag, 'naam' => $naam, 'mime' => $mime ?: 'application/octet-stream',
            'grootte' => $echteGrootte, 'verwijdercode' => $verwijdercode,
            'kliks' => 0, 'laatst' => '', 'verloopt' => $verloopt,
        ];
        if ($taal !== '') $data['links'][$code]['taal'] = $taal;
        if ($soort !== '') $data['links'][$code]['schoon'] = true;
        if ($map !== '') $data['links'][$code] += ['van' => $van, 'map' => $map];
        $data['links'][$code] += $velden;
    });
    if ($code === '') {
        @unlink(UPLOADMAP . '/' . $opslag);
        return ['', '', 'De opslag is vol.'];
    }
    return [$code, $verwijdercode, ''];
}

// Sla geplakte code op; geeft [code, foutmelding] terug
function bewaarCode(string $inhoud, string $titel, string $taal, string $verloopt): array {
    $inhoud = str_replace("\r\n", "\n", $inhoud);
    if (trim($inhoud) === '') return ['', 'Plak eerst wat code.'];
    if (strlen($inhoud) > MAX_CODE || !preg_match('//u', $inhoud)) return ['', 'Code is te groot of geen geldige tekst.'];
    if (!isset(TALEN[$taal])) $taal = taalVanNaam($titel) ?: 'auto';
    if (!preg_match('//u', $titel) || $titel === '') $titel = 'code.txt';
    if (!heeftRuimte(strlen($inhoud))) return ['', 'De opslag is vol.'];
    if (!is_dir(UPLOADMAP) && !@mkdir(UPLOADMAP, 0750)) return ['', 'Kan de map bestanden niet maken.'];
    if (!is_file(UPLOADMAP . '/.htaccess')) file_put_contents(UPLOADMAP . '/.htaccess', "Require all denied\n");
    if (!is_file(UPLOADMAP . '/index.html')) file_put_contents(UPLOADMAP . '/index.html', '');
    $opslag = bin2hex(random_bytes(16)) . '.bin';
    $velden = schrijfBestand(str_split($inhoud, 65536), UPLOADMAP . '/' . $opslag, geheim() !== null);
    if ($velden === null) return ['', 'Opslaan mislukt. Is de schijf vol?'];
    $code = '';
    gegevens(function (array &$data) use (&$code, $opslag, $titel, $taal, $inhoud, $verloopt, $velden) {
        if (!pastInOpslag($data, strlen($inhoud))) return;
        do { $code = bin2hex(random_bytes(8)); } while (isset($data['links'][$code]));
        $data['links'][$code] = [
            'doel' => '', 'bestand' => $opslag, 'naam' => $titel, 'mime' => 'text/plain', 'taal' => $taal,
            'grootte' => strlen($inhoud), 'verwijdercode' => bin2hex(random_bytes(16)),
            'kliks' => 0, 'laatst' => '', 'verloopt' => $verloopt,
        ] + $velden;
    });
    if ($code === '') {
        @unlink(UPLOADMAP . '/' . $opslag);
        return ['', 'De opslag is vol.'];
    }
    return [$code, ''];
}

// ---------- Prullenbak: verwijderde items blijven een tijd bewaard en zijn terug te zetten ----------
function prullenbakDagen(array $data): int { return max(0, min(90, (int) ($data['prullenbakdagen'] ?? 7))); }

// Haal één item definitief uit de prullenbak, met zijn bestand
function wisUitPrullenbak(array &$data, string $code): void {
    $bestand = $data['prullenbak'][$code]['item']['bestand'] ?? '';
    if ($bestand !== '') @unlink(UPLOADMAP . '/' . basename($bestand));
    unset($data['prullenbak'][$code]);
}

// Codes in de prullenbak die er langer zijn dan de ingestelde tijd
function prullenbakVerlopen(array $data): array {
    $grens = time() - prullenbakDagen($data) * 86400;
    return array_map('strval', array_keys(array_filter($data['prullenbak'] ?? [], fn($e) => (int) ($e['tijd'] ?? 0) <= $grens)));
}

// $definitief slaat de prullenbak over, bijvoorbeeld voor opgeruimde items
function verwijderItem(string $code, bool $definitief = false): void {
    gegevens(function (array &$data) use ($code, $definitief) {
        if (!isset($data['links'][$code])) return;
        erfBeveiliging($data, $code);
        $item = $data['links'][$code];
        unset($data['links'][$code]);
        if (!$definitief && prullenbakDagen($data) > 0) {
            // Staat er onder deze code al iets, dan gaat dat oudere item nu echt weg
            if (isset($data['prullenbak'][$code])) wisUitPrullenbak($data, $code);
            $data['prullenbak'][$code] = ['item' => $item, 'tijd' => time()];
            return;
        }
        if (($item['bestand'] ?? '') !== '') @unlink(UPLOADMAP . '/' . basename($item['bestand']));
    });
}

// Zet een item terug; geeft een melding terug
function herstelUitPrullenbak(string $code): string {
    $melding = '';
    gegevens(function (array &$data) use ($code, &$melding) {
        $inhoud = $data['prullenbak'][$code] ?? null;
        if (!$inhoud) { $melding = 'Niet gevonden in de prullenbak.'; return; }
        $item = $inhoud['item'];
        if (isset($data['links'][$code])) { $melding = 'Deze code is inmiddels in gebruik door een ander item. Verwijder of hernoem dat eerst.'; return; }
        if (!empty($item['bestand']) && !is_file(UPLOADMAP . '/' . basename($item['bestand']))) { $melding = 'Het bestand staat niet meer op de schijf.'; return; }
        if (!pastInOpslag($data, (int) ($item['grootte'] ?? 0))) { $melding = 'Dit past niet meer binnen je opslaglimiet.'; return; }
        $extra = '';
        // Een korte naam die ondertussen door iets anders wordt gebruikt, kan niet mee terug
        $alias = (string) ($item['alias'] ?? '');
        if ($alias !== '') {
            foreach ($data['links'] as $c => $l) {
                if (strtolower((string) $c) === $alias || ($l['alias'] ?? '') === $alias) { unset($item['alias']); $extra .= ' De korte naam was al in gebruik en is weggehaald.'; break; }
            }
        }
        // Wat al verlopen was, zou meteen weer worden opgeruimd
        if ($item['verloopt'] !== '' && $item['verloopt'] < date('Y-m-d')) { $item['verloopt'] = ''; $extra .= ' De verlopen einddatum is weggehaald.'; }
        if (!empty($item['max']) && $item['kliks'] >= $item['max']) { unset($item['max']); $extra .= ' Het opgebruikte maximum is weggehaald.'; }
        $data['links'][$code] = $item;
        unset($data['prullenbak'][$code]);
        $melding = 'Hersteld: ' . itemNaam($item) . '.' . $extra;
    });
    return $melding;
}
