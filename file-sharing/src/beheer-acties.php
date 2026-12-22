<?php
// Beheerpagina: verwerken van formulieren en acties
defined('ANGSTDROP') or exit;

// ---------- Beheerpagina ----------
startSessie();
$_SESSION['token'] ??= bin2hex(random_bytes(16));
$ingelogd = isIngelogd();
$melding = $_SESSION['melding'] ?? '';
unset($_SESSION['melding']);

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    if (!$_POST && (int) ($_SERVER['CONTENT_LENGTH'] ?? 0) > 0) stop(413, 'Te veel of te grote bestanden in één keer.');
    if (!hash_equals($_SESSION['token'], veld('token'))) stop(403, 'Sessie verlopen, laad de pagina opnieuw.');
    $actie = veld('actie');
    $tekst = '';
    if ($actie === 'login') {
        // Eerst tellen, daarna pas controleren, zodat gelijktijdige pogingen ook meetellen
        $wacht = poging('login', LOGIN_POGINGEN, 50);
        if ($wacht) {
            logboek('inloggen geblokkeerd');
            $tekst = 'Te veel pogingen. Probeer het over ' . ceil($wacht / 60) . ' minuten opnieuw.';
        } elseif (wachtwoordKlopt(veld('wachtwoord')) && (!totpAan() || gebruikTotp(veld('totp')))) {
            wisLimiet('login');
            session_regenerate_id(true);
            $_SESSION['ingelogd'] = hash('sha256', hashConfig(veld('wachtwoord')));
            $_SESSION['sinds'] = $_SESSION['actief'] = time();
            // Maak bij de eerste keer inloggen een API-sleutel
            gegevens(function (array &$data) {
                // Een sleutel die niet te lezen is (andere ANGSTDROP_SLEUTEL) wordt vervangen; leesbare geheimen worden nu versleuteld
                if (geheimLezen((string) $data['sleutel']) === '') $data['sleutel'] = bin2hex(random_bytes(24));
                foreach (['sleutel', 'webhook'] as $veldnaam) $data[$veldnaam] = geheimBewaren((string) $data[$veldnaam]);
                if (is_file(APPMAP . '/2fa-uit')) $data['totp'] = [];
            });
            logboek('ingelogd');
        } else {
            telFout('login', 50);
            logboek('mislukte login');
            sleep(1);
            $tekst = totpAan() ? 'Verkeerd wachtwoord of verkeerde code.' : 'Verkeerd wachtwoord.';
        }
    } elseif (!$ingelogd) {
        stop(403, 'Niet ingelogd.');
    } elseif (linkwwTeKort(is_string($_POST['linkwachtwoord'] ?? null) ? $_POST['linkwachtwoord'] : '')) {
        $tekst = LINKWW_TEKST . ' Er is niets opgeslagen.';
    } elseif ($actie === 'maak') {
        $datum = preg_match('/^\d{4}-\d{2}-\d{2}$/', veld('verloopt')) ? veld('verloopt') : '';
        [$nieuw, $fout] = voegToe(veld('doel'), veld('code'), $datum);
        if (!$fout) pasOpties($nieuw);
        $tekst = $fout ?: 'Gemaakt: ' . korteUrl($nieuw);
    } elseif ($actie === 'upload') {
        $datum = preg_match('/^\d{4}-\d{2}-\d{2}$/', veld('verloopt')) ? veld('verloopt') : '';
        $album = veld('album');
        // Bij een nieuw album gelden de opties voor het album, anders per bestand
        $nieuwAlbum = $album === 'nieuw';
        if ($nieuwAlbum) { $album = maakAlbum(veld('albumnaam')); pasOpties($album); }
        $gelukt = 0;
        $fouten = [];
        $bestanden = $_FILES['bestanden'] ?? null;
        foreach ((array) ($bestanden['name'] ?? []) as $i => $naam) {
            $los = array_map(fn($waarde) => $waarde[$i], $bestanden);
            [$nieuw, , $fout] = bewaarBestand($los, $datum);
            if ($fout) { $fouten[] = $naam . ': ' . $fout; continue; }
            $gelukt++;
            if (!$nieuwAlbum && veld('albumgemaakt') === '') pasOpties($nieuw);
            if ($album !== '') inAlbum($album, $nieuw);
        }
        $tekst = trim($gelukt . ' bestand(en) geüpload. ' . implode(' ', $fouten));
        if ($album !== '' && isset(gegevens()['links'][$album]['album'])) $tekst .= ' Album: ' . korteUrl($album);
        if ($gelukt) meld("📤 $gelukt nieuwe upload(s)" . ($album !== '' ? ' in album ' . korteUrl($album) : ''));
        // Antwoord voor slepen en plakken
        if (isset($_SERVER['HTTP_X_AJAX'])) json(200, ['tekst' => $tekst, 'album' => $album, 'fout' => implode(' ', $fouten)]);
    } elseif ($actie === 'code') {
        $datum = preg_match('/^\d{4}-\d{2}-\d{2}$/', veld('verloopt')) ? veld('verloopt') : '';
        // Niet trimmen: inspringing aan het begin moet blijven staan
        $inhoud = is_string($_POST['inhoud'] ?? null) ? $_POST['inhoud'] : '';
        [$nieuw, $fout] = bewaarCode($inhoud, veld('titel'), veld('taal'), $datum);
        if (!$fout) pasOpties($nieuw);
        $tekst = $fout ?: 'Code gedeeld: ' . korteUrl($nieuw);
    } elseif ($actie === 'hernoem') {
        $naam = veld('naam');
        if ($naam !== '' && strlen($naam) <= 200 && preg_match('//u', $naam)) {
            gegevens(function (array &$data) use ($naam) {
                if (!isset($data['links'][veld('code')]['naam'])) return;
                $data['links'][veld('code')]['naam'] = $naam;
                unset($data['links'][veld('code')]['autonaam']);
            });
            $tekst = 'Naam aangepast.';
        } else {
            $tekst = 'Ongeldige naam.';
        }
    } elseif ($actie === 'uitalbum') {
        gegevens(function (array &$data) {
            $code = veld('code');
            if (!isset($data['links'][$code]['album'])) return;
            if (in_array(veld('item'), $data['links'][$code]['album'], false)) geefDoor($data, veld('item'), $data['links'][$code], $code);
            $data['links'][$code]['album'] = array_values(array_filter($data['links'][$code]['album'], fn($c) => (string) $c !== veld('item')));
        });
        $tekst = 'Uit het album gehaald. Had het album een wachtwoord of maximum, dan blijft het bestand beschermd.';
    } elseif ($actie === 'bulkverwijder' || $actie === 'bulkalbum') {
        $codes = array_filter((array) ($_POST['codes'] ?? []), 'is_string');
        if ($actie === 'bulkverwijder') {
            foreach ($codes as $c) verwijderItem($c);
            $tekst = count($codes) . ' item(s) verwijderd.';
        } else {
            $album = veld('album') === 'nieuw' ? maakAlbum(veld('albumnaam')) : veld('album');
            foreach (array_reverse($codes) as $c) inAlbum($album, $c);
            $tekst = 'Bestanden aan het album toegevoegd.';
        }
    } elseif ($actie === 'haalcode') {
        $item = gegevens()['links'][veld('code')] ?? null;
        if (!isset($item['taal'])) json(404, ['fout' => 'Niet gevonden']);
        json(200, ['inhoud' => leesAlles($item)]);
    } elseif ($actie === 'wijzigcode') {
        $item = gegevens()['links'][veld('code')] ?? null;
        $inhoud = str_replace("\r\n", "\n", is_string($_POST['inhoud'] ?? null) ? $_POST['inhoud'] : '');
        if (!isset($item['taal']) || trim($inhoud) === '' || strlen($inhoud) > MAX_CODE || !preg_match('//u', $inhoud)) {
            $tekst = 'Code niet opgeslagen: leeg, te groot of niet gevonden.';
        } elseif (!heeftRuimte(max(0, strlen($inhoud) - $item['grootte']))) {
            $tekst = 'De opslag is vol.';
        } else {
            $naam = bin2hex(random_bytes(16)) . '.bin';
            $velden = schrijfBestand(str_split($inhoud, 65536), UPLOADMAP . '/' . $naam, geheim() !== null);
            if ($velden === null) stop(507, 'Opslaan mislukt. De oude code is niet gewijzigd.');
            gegevens(function (array &$data) use ($inhoud, $naam, $velden) {
                $code = veld('code');
                if (!isset($data['links'][$code])) return;
                wisVersleuteling($data['links'][$code]);
                $data['links'][$code] = $velden + $data['links'][$code];
                $data['links'][$code]['bestand'] = $naam;
                $data['links'][$code]['grootte'] = strlen($inhoud);
            });
            @unlink(UPLOADMAP . '/' . basename($item['bestand']));
            $tekst = 'Code opgeslagen.';
        }
    } elseif ($actie === 'inbox') {
        $datum = preg_match('/^\d{4}-\d{2}-\d{2}$/', veld('verloopt')) ? veld('verloopt') : date('Y-m-d', strtotime('+7 days'));
        $naam = veld('naam') !== '' && preg_match('//u', veld('naam')) ? veld('naam') : 'Stuur me iets';
        $aantal = min(500, max(1, (int) veld('aantal')));
        $nieuw = '';
        gegevens(function (array &$data) use (&$nieuw, $naam, $datum, $aantal) {
            do { $nieuw = bin2hex(random_bytes(8)); } while (isset($data['links'][$nieuw]));
            $data['links'][$nieuw] = ['doel' => '', 'inbox' => true, 'naam' => $naam, 'resterend' => $aantal, 'kliks' => 0, 'laatst' => '', 'verloopt' => $datum]
                + (veld('ruimte') !== '' ? ['ruimte' => max(1, (int) veld('ruimte'))] : [])
                + (veld('gedeeld') !== '' ? ['gedeeld' => true] : [])
                + (veld('wisbestanden') !== '' ? ['wisbestanden' => true] : []);
        });
        pasOpties($nieuw);
        $tekst = 'Uploadpagina gemaakt: ' . korteUrl($nieuw);
    } elseif ($actie === 'opslag') {
        $gb = max(0, (float) str_replace(',', '.', veld('opslaglimiet')));
        gegevens(function (array &$data) use ($gb) { $data['opslaglimiet'] = $gb; });
        $tekst = 'Opslaglimiet opgeslagen.';
    } elseif ($actie === 'apinieuw') {
        $rechten = array_values(array_intersect(array_keys(API_RECHTEN), is_array($_POST['rechten'] ?? null) ? $_POST['rechten'] : []));
        $botnaam = substr(preg_replace('/[^\p{L}\p{N} ._-]/u', '', veld('botnaam')), 0, 40);
        if ($botnaam === '' || !$rechten) {
            $tekst = 'Geef de bot een naam en kies minstens één recht.';
        } else {
            $sleutel = nieuweApiSleutel($botnaam, $rechten);
            logboek("botsleutel gemaakt voor $botnaam");
            $tekst = "Sleutel voor $botnaam: $sleutel. Kopieer hem nu, je ziet hem maar één keer.";
        }
    } elseif ($actie === 'apiintrek') {
        $weg = veld('id');
        gegevens(function (array &$data) use ($weg) { unset($data['api'][$weg]); });
        logboek("botsleutel $weg ingetrokken");
        $tekst = 'Sleutel ingetrokken.';
    } elseif ($actie === 'exifmodus') {
        $modus = veld('exif') === 'uit' ? 'uit' : 'altijd';
        gegevens(function (array &$data) use ($modus) { $data['exif'] = $modus; });
        $tekst = $modus === 'uit' ? 'Foto\'s worden niet meer opgeschoond.' : 'Nieuwe foto\'s worden opgeschoond.';
    } elseif ($actie === 'exifschoon') {
        session_write_close();
        [$gelukt, $mislukt] = schoonBestaand();
        startSessie();
        $tekst = "$gelukt foto('s) opgeschoond." . ($mislukt ? " $mislukt mislukt, die zijn niet gewijzigd." : '');
    } elseif ($actie === 'alias') {
        $alias = strtolower(trim(veld('alias')));
        $houder = veld('code');
        $gereserveerd = ['index', 'config', 'bestanden', 'gegevens', 'veiligheidslog', 'admin', 'login', 'api', 'robots', 'favicon', basename(UPLOADMAP)];
        if ($alias !== '' && !preg_match('/^[a-z0-9][a-z0-9-]{2,39}$/', $alias)) {
            $tekst = 'Gebruik 3 tot 40 tekens: kleine letters, cijfers en -.';
        } elseif ($alias !== '' && (in_array($alias, $gereserveerd, true) || file_exists(APPMAP . '/' . $alias))) {
            $tekst = 'Die naam is gereserveerd. Kies een andere.';
        } else {
            $fout = '';
            gegevens(function (array &$data) use ($alias, $houder, &$fout) {
                if (!isset($data['links'][$houder]['album']) && !isset($data['links'][$houder]['inbox'])) { $fout = 'Alleen albums en gedeelde mappen krijgen een korte naam.'; return; }
                foreach ($data['links'] as $c => $l) {
                    if ((string) $c !== $houder && $alias !== '' && (strtolower((string) $c) === $alias || ($l['alias'] ?? '') === $alias)) { $fout = 'Die naam is al in gebruik.'; return; }
                }
                if ($alias === '') unset($data['links'][$houder]['alias']);
                else $data['links'][$houder]['alias'] = $alias;
            });
            $tekst = $fout ?: ($alias === '' ? 'Korte naam verwijderd.' : 'Korte naam opgeslagen: ' . korteUrl($houder));
        }
    } elseif ($actie === 'versleutel' || $actie === 'ontsleutel') {
        if (geheim() === null) {
            $tekst = 'Er is geen sleutel ingesteld.';
        } else {
            session_write_close();
            [$gelukt, $mislukt] = zetOm($actie === 'versleutel');
            startSessie();
            $tekst = "$gelukt bestand(en) omgezet." . ($mislukt ? " $mislukt mislukt, die zijn niet gewijzigd." : '');
        }
    } elseif ($actie === 'vertrouwd' || $actie === 'vertrouwhuidig') {
        $invoer = preg_split('/[\s,;]+/', veld('adressen'), -1, PREG_SPLIT_NO_EMPTY);
        if ($actie === 'vertrouwhuidig') $invoer[] = bezoekerIp();
        $geldig = array_values(array_unique(array_filter($invoer, fn($ip) => filter_var($ip, FILTER_VALIDATE_IP) !== false)));
        $fout = count(array_unique($invoer)) - count($geldig);
        gegevens(function (array &$data) use ($geldig) { $data['vertrouwd'] = array_slice($geldig, 0, 20); });
        $tekst = 'Vertrouwde adressen opgeslagen.' . ($fout ? " $fout ongeldige regel(s) overgeslagen." : '');
    } elseif ($actie === 'webhook') {
        $url = veld('webhook');
        if ($url !== '' && !preg_match('#^https://(discord|discordapp)\.com/api/webhooks/\d+/[A-Za-z0-9_-]+$#', $url)) {
            $tekst = 'Dat is geen Discord-webhook.';
        } else {
            gegevens(function (array &$data) use ($url) { $data['webhook'] = geheimBewaren($url); });
            $tekst = $url === '' ? 'Meldingen uitgezet.' : (meld('✅ AngstDrop is gekoppeld.') ? 'Testmelding verstuurd.' : 'Opgeslagen, maar de testmelding mislukte.');
        }
    } elseif ($actie === 'backup') {
        session_write_close();
        // Een vaste momentopname van de gegevens, zodat de zip en de controlelijst bij elkaar passen
        $slotLezen = slot(DATABESTAND, LOCK_SH);
        $momentopname = is_file(DATABESTAND) ? (string) file_get_contents(DATABESTAND) : '';
        fclose($slotLezen);
        $nu = (json_decode(substr($momentopname, strlen(BEVEILIGING)), true) ?: []) + standaardGegevens();
        // Geheimen van deze installatie (ShareX-sleutel, webhook, 2FA) horen niet in een back-up
        if ($momentopname !== '') {
            $schoon = json_decode(substr($momentopname, strlen(BEVEILIGING)), true);
            if (!is_array($schoon)) stop(500, 'gegevens.php is beschadigd; er is geen back-up gemaakt.');
            foreach (INSTALLATIEGEHEIMEN as $veldnaam) unset($schoon[$veldnaam]);
            $momentopname = BEVEILIGING . json_encode($schoon, JSON_INVALID_UTF8_SUBSTITUTE);
        }
        $tijdelijk = tempnam(sys_get_temp_dir(), 'adk');
        file_put_contents($tijdelijk, $momentopname);
        register_shutdown_function(fn() => @unlink($tijdelijk));
        $bestanden = $momentopname !== '' ? ['gegevens.php' => $tijdelijk] : [];
        foreach (array_merge($nu['links'], array_column($nu['prullenbak'], 'item')) as $item) {
            if (!empty($item['bestand'])) $bestanden['bestanden/' . basename($item['bestand'])] = UPLOADMAP . '/' . basename($item['bestand']);
        }
        foreach (['.htaccess', 'index.html'] as $extra) $bestanden['bestanden/' . $extra] = UPLOADMAP . '/' . $extra;
        // Achteraan komt de controlelijst waaraan een herstel herkent dat dit echt een AngstDrop-back-up is
        stuurZip('angstdrop-backup-' . date('Y-m-d'), $bestanden, fn(array $hashes) => [BACKUP_LIJST, json_encode([
            'formaat' => BACKUP_FORMAAT, 'versie' => 1, 'gemaakt' => date('Y-m-d H:i:s'),
            'items' => count($nu['links']), 'prullenbak' => count($nu['prullenbak']), 'bestanden' => $hashes,
        ])]);
    } elseif ($actie === 'albummaken') {
        $album = maakAlbum(trim(veld('albumnaam')));
        pasOpties($album);
        $tekst = 'Album gemaakt: ' . korteUrl($album);
        if (isset($_SERVER['HTTP_X_AJAX'])) json(200, ['album' => $album, 'fout' => '']);
    } elseif ($actie === 'muziek') {
        $adressen = spotifyLinks(veld('links'));
        $naam = trim(veld('naam'));
        $extra = array_filter(['bericht' => inkorten(veld('bericht'), 200)]);
        if (!$adressen) {
            $tekst = 'Geen Spotify-link gevonden. Gebruik een open.spotify.com-link.';
        } else {
            if (count($adressen) === 1) {
                [$nieuw, $fout] = voegToe($adressen[0], '', '');
                if ($naam !== '') $extra['naam'] = inkorten($naam, 80);
            } else {
                $nieuw = maakAlbum($naam, true);
                nummersInAlbum($nieuw, $adressen);
                $fout = '';
            }
            if (!$fout) {
                pasOpties($nieuw);
                gegevens(function (array &$data) use ($nieuw, $extra) {
                    if (isset($data['links'][$nieuw])) $data['links'][$nieuw] = $extra + $data['links'][$nieuw];
                });
            }
            $tekst = $fout ?: 'Gemaakt: ' . korteUrl($nieuw);
        }
    } elseif ($actie === 'albumlinks') {
        $adressen = spotifyLinks(veld('links'));
        nummersInAlbum(veld('code'), $adressen);
        $tekst = $adressen ? 'Toegevoegd.' : 'Geen Spotify-link gevonden.';
    } elseif ($actie === 'inalbum') {
        inAlbum(veld('album'), veld('code'));
        $tekst = 'Toegevoegd aan album.';
    } elseif ($actie === 'beveilig') {
        pasOpties(veld('code'));
        $tekst = 'Beveiliging opgeslagen.';
    } elseif ($actie === 'ontgrendel') {
        gegevens(function (array &$data) { unset($data['links'][veld('code')]['wachtwoord'], $data['links'][veld('code')]['max'], $data['links'][veld('code')]['prive']); });
        $tekst = 'Beveiliging verwijderd.';
    } elseif ($actie === 'wijzig') {
        $doel = veld('doel');
        if (geldigDoel($doel)) {
            $extra = spotifyInfo($doel);
            gegevens(function (array &$data) use ($doel, $extra) {
                $code = veld('code');
                if (!isset($data['links'][$code])) return;
                if ($data['links'][$code]['doel'] === $doel && isset($data['links'][$code]['muziek'])) return;
                unset($data['links'][$code]['muziek'], $data['links'][$code]['hoes'], $data['links'][$code]['naam']);
                $data['links'][$code] = ['doel' => $doel] + $extra + $data['links'][$code];
                $data['links'][$code]['doel'] = $doel;
            });
            $tekst = 'Opgeslagen.';
        } else {
            $tekst = 'Ongeldige link.';
        }
    } elseif ($actie === 'verwijder') {
        verwijderItem(veld('code'));
        $dagen = prullenbakDagen(gegevens());
        $tekst = $dagen > 0 ? "Verwijderd. Je kunt het $dagen dagen terugzetten via Instellingen > Prullenbak." : 'Verwijderd.';
    } elseif ($actie === 'voorbeeld') {
        $houder = veld('code');
        $beschrijving = inkorten(veld('bericht'), 200);
        $omslag = veld('omslag');
        $fout = '';
        gegevens(function (array &$data) use ($houder, $beschrijving, $omslag, &$fout) {
            $item = $data['links'][$houder] ?? null;
            if (!$item || (!isset($item['album']) && !isset($item['inbox']) && !isset($item['bestand']) && !isset($item['muziek']))) { $fout = 'Dit item heeft geen voorbeeld om aan te passen.'; return; }
            if ($beschrijving === '') unset($data['links'][$houder]['bericht']); else $data['links'][$houder]['bericht'] = $beschrijving;
            $keuze = $data['links'][$omslag] ?? null;
            $geldig = $omslag !== '' && isset($item['album']) && in_array($omslag, array_map('strval', $item['album']), true) && $keuze && (!empty($keuze['hoes']) || isAfbeelding($keuze['mime'] ?? ''));
            if ($geldig) $data['links'][$houder]['omslag'] = $omslag; else unset($data['links'][$houder]['omslag']);
        });
        $tekst = $fout ?: 'Voorbeeld opgeslagen.';
    } elseif ($actie === 'herstel') {
        $tekst = herstelUitPrullenbak(veld('code'));
    } elseif ($actie === 'wisdef') {
        gegevens(function (array &$data) { wisUitPrullenbak($data, veld('code')); });
        $tekst = 'Definitief verwijderd.';
    } elseif ($actie === 'legenprullenbak') {
        $aantal = 0;
        gegevens(function (array &$data) use (&$aantal) {
            foreach (array_keys($data['prullenbak']) as $c) { wisUitPrullenbak($data, (string) $c); $aantal++; }
        });
        logboek("prullenbak geleegd ($aantal items)");
        $tekst = "Prullenbak geleegd ($aantal items definitief verwijderd).";
    } elseif ($actie === 'prullenbakdagen') {
        $dagen = max(0, min(90, (int) veld('dagen')));
        gegevens(function (array &$data) use ($dagen) {
            $data['prullenbakdagen'] = $dagen;
            foreach (prullenbakVerlopen($data) as $oud) wisUitPrullenbak($data, $oud);
        });
        $tekst = $dagen > 0 ? "Verwijderde items blijven $dagen dagen in de prullenbak." : 'Prullenbak uitgezet. Verwijderen is nu meteen definitief.';
    } elseif ($actie === 'herstelupload' || $actie === 'herstelkies' || $actie === 'herstelkopie') {
        if (veld('bevestig') !== 'ja') {
            $tekst = 'Vink eerst aan dat je begrijpt dat dit de huidige gegevens vervangt.';
        } elseif ($actie === 'herstelkopie') {
            [, $tekst] = herstelUitKopie(veld('kopie'));
        } elseif ($actie === 'herstelkies') {
            $naam = veld('zip');
            if (!preg_match('/^[A-Za-z0-9][A-Za-z0-9._ -]{0,100}\.zip$/', $naam) || !is_file(HERSTELMAP . '/' . $naam)) $tekst = 'Zip niet gevonden in de map herstel.';
            else [, $tekst] = herstelUitZip(HERSTELMAP . '/' . $naam);
        } else {
            $up = $_FILES['zip'] ?? null;
            if (!$up || !is_string($up['tmp_name'] ?? null) || ($up['error'] ?? 1) !== UPLOAD_ERR_OK || !is_uploaded_file($up['tmp_name'])) {
                $tekst = 'Upload mislukt. Is het bestand te groot? Zet grote back-ups zelf in de map herstel en kies ze daar.';
            } else {
                [, $tekst] = herstelUitZip($up['tmp_name']);
            }
        }
    } elseif ($actie === 'domein' || $actie === 'domeinhuidig') {
        $adres = $actie === 'domeinhuidig' ? huidigAdres() : (veld('domein') === '' ? '' : netAdres(veld('domein')));
        if ($adres === null) {
            $tekst = 'Ongeldig domein. Gebruik bijv. jouwsite.nl of https://jouwsite.nl/map';
        } else {
            gegevens(function (array &$data) use ($adres) { $data['domein'] = $adres; });
            $tekst = 'Links gebruiken nu ' . basisUrl() . '. Download de ShareX-bestanden opnieuw.';
        }
    } elseif ($actie === 'nieuwesleutel') {
        gegevens(function (array &$data) { $data['sleutel'] = geheimBewaren(bin2hex(random_bytes(24))); });
        $tekst = 'Nieuwe sleutel gemaakt. Download de ShareX-bestanden opnieuw.';
    } elseif ($actie === 'sharex' || $actie === 'sharexupload') {
        $upload = $actie === 'sharexupload';
        $config = [
            'Version' => '14.1.0',
            'Name' => $upload ? 'Uploader' : 'AngstDrop',
            'DestinationType' => $upload ? 'ImageUploader, TextUploader, FileUploader' : 'URLShortener',
            'RequestMethod' => 'POST',
            'RequestURL' => basisUrl() . '/index.php',
            'Headers' => ['X-Api-Key' => geheimLezen((string) gegevens()['sleutel'])],
            'Body' => 'MultipartFormData',
        ];
        $config += $upload
            ? ['FileFormName' => 'file', 'URL' => '{json:url}', 'DeletionURL' => '{json:delete}']
            : ['Arguments' => ['url' => '{input}'], 'URL' => '{json:short}'];
        $config['ErrorMessage'] = '{json:error}';
        header('Content-Type: application/octet-stream');
        header('Content-Disposition: attachment; filename="' . ($upload ? 'uploader' : 'angstdrop-links') . '.sxcu"');
        exit(json_encode($config, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES));
    } elseif ($actie === 'openbaar') {
        gegevens(function (array &$data) { if (isset($data['links'][veld('code')]['map'])) $data['links'][veld('code')]['vrij'] = true; });
        $tekst = 'Het bestand is weer openbaar via zijn link.';
    } elseif (in_array($actie, ['2fastart', '2faaan', '2fauit'], true)) {
        if (poging('tweestaps', 10, 50)) {
            $tekst = 'Te veel pogingen. Probeer het later opnieuw.';
        } elseif ($actie === '2fastart') {
            if (wachtwoordKlopt(veld('wachtwoord'))) {
                $_SESSION['totp_nieuw'] = nieuwTotpGeheim();
                $tekst = 'Scan de code bij Instellingen en vul daarna de 6 cijfers in.';
            } else {
                $tekst = 'Verkeerd wachtwoord.';
            }
        } elseif ($actie === '2faaan') {
            $nieuwGeheim = $_SESSION['totp_nieuw'] ?? '';
            $stap = $nieuwGeheim === '' ? null : totpStap($nieuwGeheim, veld('totp'));
            if ($stap === null) {
                $tekst = 'Die code klopt niet. Controleer de tijd op je telefoon en probeer opnieuw.';
            } else {
                gegevens(function (array &$data) use ($nieuwGeheim, $stap) { $data['totp'] = ['geheim' => $nieuwGeheim, 'laatst' => $stap]; });
                unset($_SESSION['totp_nieuw']);
                wisLimiet('tweestaps');
                logboek('tweestapsverificatie aangezet');
                $tekst = 'Tweestapsverificatie staat aan.';
            }
        } elseif (wachtwoordKlopt(veld('wachtwoord')) && gebruikTotp(veld('totp'))) {
            gegevens(function (array &$data) { $data['totp'] = []; });
            wisLimiet('tweestaps');
            logboek('tweestapsverificatie uitgezet');
            $tekst = 'Tweestapsverificatie staat uit.';
        } else {
            $tekst = 'Wachtwoord of code klopt niet.';
        }
    } elseif ($actie === 'uitloggen') {
        session_destroy();
    }
    $_SESSION['melding'] = $tekst;
    header('Location: ' . $_SERVER['SCRIPT_NAME'], true, 303);
    exit;
}

$token = '<input type="hidden" name="token" value="' . $_SESSION['token'] . '">';
$links = $ingelogd ? array_reverse(gegevens()['links'], true) : [];
$totaal = array_sum(array_column($links, 'kliks'));
$albums = array_filter($links, fn($link) => isset($link['album']) && !isMuziekalbum($link));
$muziekalbums = array_filter($links, fn($link) => isMuziekalbum($link));
// Nummers in een muziekalbum staan niet nog eens los in de lijst
$inMuziekalbum = array_flip(array_merge([], ...array_values(array_column($muziekalbums, 'album'))));
header('Cache-Control: no-store');
