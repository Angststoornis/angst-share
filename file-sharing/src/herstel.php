<?php
// Back-up herstellen uit de zip die AngstDrop zelf maakt
defined('ANGSTDROP') or exit;

// ---------- Herstellen uit een back-up (de zip die AngstDrop zelf maakt) ----------
function bereidHerstelmapVoor(): bool {
    if (!is_dir(HERSTELMAP) && !@mkdir(HERSTELMAP, 0750)) return false;
    if (!is_file(HERSTELMAP . '/.htaccess')) @file_put_contents(HERSTELMAP . '/.htaccess', "Require all denied\n");
    if (!is_file(HERSTELMAP . '/index.html')) @file_put_contents(HERSTELMAP . '/index.html', '');
    return true;
}

// Leest de inhoudsopgave van een zip, ook zip64; geeft een lijst of een foutmelding (tekst) terug
function leesZipIndex(string $pad): array|string {
    $f = @fopen($pad, 'rb');
    if (!$f) return 'Kan het zipbestand niet openen.';
    $totaal = (int) filesize($pad);
    $kapot = function (string $tekst) use ($f): string { fclose($f); return $tekst; };
    if ($totaal < 22) return $kapot('Dit is geen zipbestand.');
    $staart = min($totaal, 65535 + 22 + 20);
    fseek($f, $totaal - $staart);
    $blok = (string) fread($f, $staart);
    $p = strrpos($blok, "PK\x05\x06");
    if ($p === false || strlen($blok) - $p < 22) return $kapot('Dit is geen geldig zipbestand.');
    $e = unpack('vschijf/vcdschijf/vaantalhier/vaantal/Vcdgrootte/Vcdpos', substr($blok, $p + 4, 16));
    [$aantal, $cdgrootte, $cdpos] = [$e['aantal'], $e['cdgrootte'], $e['cdpos']];
    if ($aantal === 0xFFFF || $cdpos === 0xFFFFFFFF || $cdgrootte === 0xFFFFFFFF) {
        if ($p < 20 || substr($blok, $p - 20, 4) !== "PK\x06\x07") return $kapot('Beschadigd zipbestand (zip64).');
        $zoek = unpack('Vsig/Vschijf/Pverschuiving/Vtotaal', substr($blok, $p - 20, 20));
        fseek($f, $zoek['verschuiving']);
        $z = (string) fread($f, 56);
        if (strlen($z) < 56 || substr($z, 0, 4) !== "PK\x06\x06") return $kapot('Beschadigd zipbestand (zip64).');
        $w = unpack('Vsig/Pgrootte/vmaakt/vnodig/Vschijf/Vcdschijf/Paantalhier/Paantal/Pcdgrootte/Pcdpos', $z);
        [$aantal, $cdgrootte, $cdpos] = [$w['aantal'], $w['cdgrootte'], $w['cdpos']];
    }
    if ($aantal > 200000 || $cdgrootte > 64 * 1024 * 1024 || $cdpos + $cdgrootte > $totaal) return $kapot('Dit zipbestand is te groot of beschadigd.');
    fseek($f, $cdpos);
    $cd = (string) fread($f, $cdgrootte);
    if (strlen($cd) !== $cdgrootte) return $kapot('Beschadigd zipbestand.');
    $uit = [];
    $o = 0;
    for ($i = 0; $i < $aantal; $i++) {
        if (substr($cd, $o, 4) !== "PK\x01\x02" || strlen($cd) < $o + 46) return $kapot('Beschadigd zipbestand.');
        $h = unpack('vmaakt/vnodig/vvlag/vmethode/vtijd/vdatum/Vcrc/Vcgrootte/Vgrootte/vnaam/vextra/vopmerking/vschijf/vintern/Vextern/Vpos', substr($cd, $o + 4, 42));
        $naam = substr($cd, $o + 46, $h['naam']);
        $extra = substr($cd, $o + 46 + $h['naam'], $h['extra']);
        $o += 46 + $h['naam'] + $h['extra'] + $h['opmerking'];
        if ($h['grootte'] === 0xFFFFFFFF || $h['cgrootte'] === 0xFFFFFFFF || $h['pos'] === 0xFFFFFFFF) {
            for ($q = 0; $q + 4 <= strlen($extra);) {
                $kop = unpack('vid/vlengte', substr($extra, $q, 4));
                if ($kop['id'] === 1) {
                    $d = substr($extra, $q + 4, $kop['lengte']);
                    $r = 0;
                    foreach (['grootte', 'cgrootte', 'pos'] as $veld) {
                        if ($h[$veld] === 0xFFFFFFFF && strlen($d) >= $r + 8) { $h[$veld] = unpack('P', substr($d, $r, 8))[1]; $r += 8; }
                    }
                }
                $q += 4 + $kop['lengte'];
            }
        }
        $uit[$naam] = ['methode' => $h['methode'], 'vlag' => $h['vlag'], 'crc' => $h['crc'], 'grootte' => $h['grootte'], 'cgrootte' => $h['cgrootte'], 'pos' => $h['pos']];
    }
    fclose($f);
    return $uit;
}

// Kopieert een onderdeel van de zip naar een bestand (of naar het geheugen) en geeft [crc, bytes, inhoud, sha256] terug
function pakZipDeel($f, array $d, ?string $doel): array|false {
    fseek($f, $d['pos']);
    $kop = (string) fread($f, 30);
    if (strlen($kop) < 30 || substr($kop, 0, 4) !== "PK\x03\x04") return false;
    $l = unpack('vnaam/vextra', substr($kop, 26, 4));
    fseek($f, $d['pos'] + 30 + $l['naam'] + $l['extra']);
    $uit = $doel !== null ? @fopen($doel, 'wb') : null;
    if ($doel !== null && !$uit) return false;
    $som = hash_init('crc32b');
    $sha = hash_init('sha256');
    $over = $d['grootte'];
    $inhoud = '';
    while ($over > 0) {
        $blok = fread($f, min(1048576, $over));
        if ($blok === false || $blok === '') { if ($uit) fclose($uit); return false; }
        hash_update($som, $blok);
        hash_update($sha, $blok);
        if ($uit) { if (fwrite($uit, $blok) !== strlen($blok)) { fclose($uit); return false; } } else $inhoud .= $blok;
        $over -= strlen($blok);
    }
    if ($uit) fclose($uit);
    return [hexdec(hash_final($som)), $d['grootte'], $inhoud, hash_final($sha)];
}

function veiligeBestandsnaam(string $naam): bool {
    return (bool) preg_match('/^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/', $naam) && !preg_match('/\.(php\d?|phtml|phar|htaccess)$/i', $naam);
}

// Zet nieuwe gegevens neer en bewaar eerst een kopie van de huidige; $tijdelijk = [definitieve naam => tijdelijk pad]
function plaatsHerstel(array $nieuw, array $tijdelijk): void {
    gegevens(function (array &$data) use ($nieuw, $tijdelijk) {
        bereidHerstelmapVoor();
        @file_put_contents(HERSTELMAP . '/voor-herstel-' . date('Ymd-His') . '.php', BEVEILIGING . json_encode($data, JSON_INVALID_UTF8_SUBSTITUTE));
        foreach ($tijdelijk as $naam => $pad) {
            if (@rename($pad, UPLOADMAP . '/' . $naam)) continue;
            foreach ($tijdelijk as $rest) @unlink($rest);
            stop(507, 'Herstellen mislukt tijdens het plaatsen van de bestanden. De gegevens zijn niet gewijzigd.');
        }
        // De geheimen van deze installatie blijven staan; een herstel mag 2FA of sleutels nooit uitzetten of vervangen
        $huidig = $data;
        $data = $nieuw + standaardGegevens();
        foreach (INSTALLATIEGEHEIMEN as $veldnaam) $data[$veldnaam] = $huidig[$veldnaam] ?? standaardGegevens()[$veldnaam];
        if (isset($huidig['statistieken_sinds'])) $data['statistieken_sinds'] = $huidig['statistieken_sinds'];
        // Items zonder bekende aanmaaktijd (uit een oudere back-up) tellen niet als nieuw in de weekcijfers: 0 = onbekend
        foreach ($data['links'] as &$hersteld) if (!isset($hersteld['gemaakt'])) $hersteld['gemaakt'] = 0;
        unset($hersteld);
    });
}

// Controleert gegevens uit een back-up; geeft [gegevens, foutmelding] terug
function leesHerstelGegevens(string $inhoud): array {
    if (!str_starts_with($inhoud, BEVEILIGING)) return [[], 'Dit zijn geen AngstDrop-gegevens.'];
    $nieuw = json_decode(substr($inhoud, strlen(BEVEILIGING)), true);
    if (!is_array($nieuw) || !is_array($nieuw['links'] ?? null)) return [[], 'De gegevens in de back-up zijn onleesbaar.'];
    foreach (array_merge($nieuw['links'], array_column($nieuw['prullenbak'] ?? [], 'item')) as $item) {
        if (!is_array($item)) return [[], 'De gegevens in de back-up zijn onleesbaar.'];
        if (isset($item['bestand']) && !veiligeBestandsnaam((string) $item['bestand'])) return [[], 'De back-up verwijst naar een ongeldige bestandsnaam.'];
    }
    return [$nieuw, ''];
}

// Herstel alles uit een back-upzip; geeft [gelukt, melding] terug. Bij een fout is niets gewijzigd.
function herstelUitZip(string $zip): array {
    $index = leesZipIndex($zip);
    if (is_string($index)) return [false, $index];
    // Alleen een zip met de controlelijst die AngstDrop zelf achteraan zet, geldt als echte back-up
    if (!isset($index[BACKUP_LIJST])) return [false, 'Dit is geen AngstDrop-back-up: de controlelijst (' . BACKUP_LIJST . ') ontbreekt. Back-ups die met een oudere versie zijn gemaakt, kunnen hier niet worden hersteld; maak na de update een nieuwe.'];
    $bestanden = [];
    $inzip = [];
    foreach ($index as $naam => $d) {
        if (str_ends_with($naam, '/')) continue;
        if ($d['methode'] !== 0 || ($d['vlag'] & 1)) return [false, 'Alleen back-ups die AngstDrop zelf maakte kunnen worden hersteld.'];
        if ($naam === BACKUP_LIJST) continue;
        $inzip[$naam] = $d;
        if (in_array($naam, ['gegevens.php', 'bestanden/.htaccess', 'bestanden/index.html'], true)) continue;
        if (!preg_match('#^bestanden/([^/]+)$#', $naam, $m) || !veiligeBestandsnaam($m[1])) {
            return [false, 'Onverwacht bestand in de zip: ' . inkorten(preg_replace('/[^\x20-\x7e]/', '?', $naam), 60)];
        }
        $bestanden[$m[1]] = $d;
    }
    if ($index[BACKUP_LIJST]['grootte'] > 32 * 1024 * 1024) return [false, 'De controlelijst in de zip is onverwacht groot.'];
    if (!isset($index['gegevens.php'])) return [false, 'Er zit geen gegevens.php in deze zip. Is dit wel een AngstDrop-back-up?'];
    if ($index['gegevens.php']['grootte'] > 32 * 1024 * 1024) return [false, 'De gegevens in de zip zijn onverwacht groot.'];
    $f = @fopen($zip, 'rb');
    if (!$f) return [false, 'Kan het zipbestand niet openen.'];
    $lijstDeel = pakZipDeel($f, $index[BACKUP_LIJST], null);
    $lijst = $lijstDeel && $lijstDeel[0] === $index[BACKUP_LIJST]['crc'] ? json_decode($lijstDeel[2], true) : null;
    if (!is_array($lijst) || ($lijst['formaat'] ?? '') !== BACKUP_FORMAAT || ($lijst['versie'] ?? 0) !== 1 || !is_array($lijst['bestanden'] ?? null)) {
        fclose($f);
        return [false, 'Dit is geen AngstDrop-back-up: de controlelijst is onleesbaar of van een onbekend soort.'];
    }
    // Wat in de zip zit moet precies overeenkomen met wat de back-up zelf opgaf
    $klopt = count($lijst['bestanden']) === count($inzip) && !array_diff_key($lijst['bestanden'], $inzip) && !array_diff_key($inzip, $lijst['bestanden']);
    foreach ($inzip as $naam => $d) {
        if (!isset($lijst['bestanden'][$naam]['sha256']) || (int) ($lijst['bestanden'][$naam]['grootte'] ?? -1) !== $d['grootte']) $klopt = false;
    }
    if (!$klopt) { fclose($f); return [false, 'De inhoud van de zip komt niet overeen met de controlelijst van de back-up. Er is niets gewijzigd.']; }
    $deel = pakZipDeel($f, $index['gegevens.php'], null);
    if (!$deel || $deel[0] !== $index['gegevens.php']['crc'] || !hash_equals((string) $lijst['bestanden']['gegevens.php']['sha256'], $deel[3])) {
        fclose($f);
        return [false, 'De gegevens in de zip zijn beschadigd of aangepast. Er is niets gewijzigd.'];
    }
    [$nieuw, $fout] = leesHerstelGegevens($deel[2]);
    if ($fout !== '') { fclose($f); return [false, $fout]; }
    if ((int) ($lijst['items'] ?? -1) !== count($nieuw['links']) || (int) ($lijst['prullenbak'] ?? -1) !== count($nieuw['prullenbak'] ?? [])) {
        fclose($f);
        return [false, 'Het aantal items in de gegevens komt niet overeen met de controlelijst. Er is niets gewijzigd.'];
    }

    if (!is_dir(UPLOADMAP) && !@mkdir(UPLOADMAP, 0750)) { fclose($f); return [false, 'Kan de map bestanden niet maken.']; }
    if (!is_file(UPLOADMAP . '/.htaccess')) file_put_contents(UPLOADMAP . '/.htaccess', "Require all denied\n");
    if (!is_file(UPLOADMAP . '/index.html')) file_put_contents(UPLOADMAP . '/index.html', '');
    if (!bereidHerstelmapVoor()) { fclose($f); return [false, 'Kan de map herstel niet maken.']; }

    // Wat al even groot op de schijf staat, hoeft niet opnieuw
    $kopieer = array_filter($bestanden, fn($d, $naam) => !is_file(UPLOADMAP . '/' . $naam) || filesize(UPLOADMAP . '/' . $naam) !== $d['grootte'], ARRAY_FILTER_USE_BOTH);
    $nodig = array_sum(array_column($kopieer, 'grootte'));
    $vrij = @disk_free_space(APPMAP);
    if ($vrij !== false && $vrij - $nodig < 200 * 1024 * 1024) { fclose($f); return [false, 'Er is niet genoeg schijfruimte om deze back-up terug te zetten (' . grootte($nodig) . ' nodig).']; }

    set_time_limit(0);
    $tijdelijk = [];
    foreach ($kopieer as $naam => $d) {
        $pad = UPLOADMAP . '/.herstel-' . bin2hex(random_bytes(6));
        $gelukt = pakZipDeel($f, $d, $pad);
        $tijdelijk[$naam] = $pad;
        if (!$gelukt || $gelukt[0] !== $d['crc'] || !hash_equals((string) $lijst['bestanden']['bestanden/' . $naam]['sha256'], $gelukt[3])) {
            foreach ($tijdelijk as $weg) @unlink($weg);
            fclose($f);
            return [false, 'Het bestand ' . $naam . ' in de zip is beschadigd, aangepast of de schijf is vol. Er is niets gewijzigd.'];
        }
    }
    fclose($f);
    plaatsHerstel($nieuw, $tijdelijk);
    $verwacht = [];
    foreach (array_merge($nieuw['links'], array_column($nieuw['prullenbak'] ?? [], 'item')) as $item) if (!empty($item['bestand'])) $verwacht[basename($item['bestand'])] = true;
    $ontbreekt = count(array_filter(array_keys($verwacht), fn($n) => !is_file(UPLOADMAP . '/' . $n)));
    logboek('back-up hersteld (' . count($nieuw['links']) . ' items)');
    return [true, 'Hersteld: ' . count($nieuw['links']) . ' items, ' . count($kopieer) . ' bestand(en) teruggezet.'
        . ($ontbreekt ? " Let op: $ontbreekt bestand(en) ontbreken in de back-up en op de server." : '')
        . ' De vorige gegevens staan nog in de map herstel.'];
}

// Zet een bewaarde kopie van de gegevens terug (de kopie die voor een herstel is gemaakt)
function herstelUitKopie(string $naam): array {
    if (!preg_match('/^voor-herstel-\d{8}-\d{6}\.php$/', $naam) || !is_file(HERSTELMAP . '/' . $naam)) return [false, 'Kopie niet gevonden.'];
    [$nieuw, $fout] = leesHerstelGegevens((string) file_get_contents(HERSTELMAP . '/' . $naam));
    if ($fout !== '') return [false, $fout];
    plaatsHerstel($nieuw, []);
    logboek('gegevens teruggezet uit kopie');
    return [true, 'De gegevens zijn teruggezet. Bestanden die ondertussen zijn verwijderd, blijven weg.'];
}
