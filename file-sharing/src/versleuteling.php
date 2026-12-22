<?php
// Versleutelen van opgeslagen bestanden (AES-256, met controle per blok)
defined('ANGSTDROP') or exit;

// ---------- Versleuteling van opgeslagen bestanden (AES-256) ----------
// De sleutel komt uit de omgeving van de container en staat dus niet bij de bestanden of in de back-up
function geheim(): ?string {
    $hex = trim((string) getenv('ANGSTDROP_SLEUTEL'));
    if ($hex === '') return null;
    // Een verkeerd ingevulde sleutel mag nooit ongemerkt tot onversleutelde uploads leiden
    if (!preg_match('/^[0-9a-f]{64}$/i', $hex)) stop(500, 'ANGSTDROP_SLEUTEL moet uit 64 tekens 0-9 en a-f bestaan.');
    return hex2bin($hex);
}

// Geheimen in gegevens.php (ShareX-sleutel, Discord-webhook): met ANGSTDROP_SLEUTEL staan ze versleuteld
// opgeslagen (AES-256-GCM, een eigen afgeleide sleutel). Zonder die sleutel blijven ze leesbaar, zoals voorheen.
const OPSLAG_VOORVOEGSEL = 'enc1:';
function opslagSleutel(): ?string { $g = geheim(); return $g === null ? null : hash('sha256', 'opslag' . $g, true); }
function geheimBewaren(string $waarde): string {
    $sleutel = opslagSleutel();
    if ($sleutel === null || $waarde === '' || str_starts_with($waarde, OPSLAG_VOORVOEGSEL)) return $waarde;
    $iv = random_bytes(12);
    $tekst = openssl_encrypt($waarde, 'aes-256-gcm', $sleutel, OPENSSL_RAW_DATA, $iv, $tag);
    return $tekst === false ? $waarde : OPSLAG_VOORVOEGSEL . base64_encode($iv . $tag . $tekst);
}
// Leeg als het niet te ontsleutelen is (sleutel weg, verkeerd of aangepast): dan werkt het geheim niet, nooit onveilig
function geheimLezen(string $waarde): string {
    if (!str_starts_with($waarde, OPSLAG_VOORVOEGSEL)) return $waarde;
    $sleutel = opslagSleutel();
    $bytes = base64_decode(substr($waarde, strlen(OPSLAG_VOORVOEGSEL)), true);
    if ($sleutel === null || $bytes === false || strlen($bytes) < 29) return '';
    $klaar = openssl_decrypt(substr($bytes, 28), 'aes-256-gcm', $sleutel, OPENSSL_RAW_DATA, substr($bytes, 0, 12), substr($bytes, 12, 16));
    return $klaar === false ? '' : $klaar;
}

// Bestanden met integriteitscontrole ('mac'): de inhoud staat in blokken van MAC_BLOK bytes, elk gevolgd door een
// tag van 16 bytes (HMAC-SHA256 over iv, blokvolgnummer, "laatste blok" en de versleutelde inhoud). Een aangepast,
// verwisseld, ingekort of verplaatst blok wordt zo herkend. De lengte ('plen') zit vast aan 'controle'.
// Oudere versleutelde bestanden (alleen 'iv') worden nog gelezen, maar hebben die controle niet; 'Versleutel
// bestaande bestanden' zet ze om.
const MAC_BLOK = 65536;
const VERSLEUTELVELDEN = ['iv', 'controle', 'mac', 'plen'];

class IntegriteitsFout extends RuntimeException {}
// Een bestand dat niet klopt (ergens onderweg aangepast of beschadigd) wordt nooit doorgegeven
set_exception_handler(function (Throwable $fout) {
    if (!($fout instanceof IntegriteitsFout)) { restore_exception_handler(); throw $fout; }
    logboek('bestand aangepast of beschadigd');
    if (headers_sent()) exit;
    stop(500, 'Dit bestand is beschadigd of aangepast en wordt niet getoond.');
});

function controleGetal(string $iv, ?int $plen = null): string {
    return substr(hash_hmac('sha256', 'controle' . $iv . ($plen === null ? '' : '|' . $plen), (string) geheim()), 0, 16);
}
function controleItem(array $item): string { return controleGetal($item['iv'], !empty($item['mac']) ? (int) ($item['plen'] ?? 0) : null); }
function sleutelKlopt(array $item): bool {
    return !empty($item['iv']) && geheim() !== null && hash_equals((string) ($item['controle'] ?? ''), controleItem($item));
}
function wisVersleuteling(array &$item): void { foreach (VERSLEUTELVELDEN as $veldnaam) unset($item[$veldnaam]); }
function blokTag(string $iv, int $nummer, bool $laatste, string $versleuteld): string {
    $sleutel = hash_hmac('sha256', 'blokken', (string) geheim(), true);
    return substr(hash_hmac('sha256', hex2bin($iv) . pack('J', $nummer) . ($laatste ? "\1" : "\0") . $versleuteld, $sleutel, true), 0, 16);
}
// Hoe lang de leesbare inhoud is (bij integriteitscontrole is het bestand op schijf groter)
function inhoudLengte(array $item): int {
    return !empty($item['mac']) ? (int) ($item['plen'] ?? 0) : (int) filesize(UPLOADMAP . '/' . basename($item['bestand']));
}

// Controleer vóór het versturen of we dit bestand kunnen lezen
function controleerSleutel(array $item): void {
    if (empty($item['iv'])) return;
    if (!sleutelKlopt($item)) stop(500, 'De sleutel voor dit bestand ontbreekt of klopt niet.');
}

// Versleutelen en ontsleutelen is bij CTR dezelfde bewerking; $positie is een veelvoud van 16
function ctr(string $blok, string $iv, int $positie): string {
    $teller = hex2bin($iv);
    for ($i = 15, $erbij = intdiv($positie, 16); $i >= 0 && $erbij > 0; $i--) {
        $som = ord($teller[$i]) + ($erbij & 255);
        $teller[$i] = chr($som & 255);
        $erbij = ($erbij >> 8) + ($som >> 8);
    }
    return openssl_encrypt($blok, 'aes-256-ctr', geheim(), OPENSSL_RAW_DATA, $teller);
}

// Geeft de leesbare inhoud in blokken, ook vanaf halverwege
function leesBlokken(array $item, int $begin = 0, ?int $lengte = null): Generator {
    $pad = UPLOADMAP . '/' . basename($item['bestand']);
    if (!empty($item['mac'])) { yield from leesBlokkenMac($item, $begin, $lengte); return; }
    $lengte ??= filesize($pad) - $begin;
    $versleuteld = !empty($item['iv']);
    $positie = $versleuteld ? $begin - $begin % 16 : $begin;
    $overslaan = $begin - $positie;
    $stroom = fopen($pad, 'rb');
    fseek($stroom, $positie);
    while ($lengte > 0 && !feof($stroom)) {
        $blok = (string) fread($stroom, 65536);
        if ($blok === '') break;
        $leesbaar = $versleuteld ? ctr($blok, $item['iv'], $positie) : $blok;
        $positie += strlen($blok);
        $deel = substr($leesbaar, $overslaan, $lengte);
        $overslaan = 0;
        $lengte -= strlen($deel);
        yield $deel;
    }
    fclose($stroom);
}

// Zoals leesBlokken, maar elk blok wordt eerst gecontroleerd; bij een afwijking volgt een IntegriteitsFout
function leesBlokkenMac(array $item, int $begin, ?int $lengte): Generator {
    $pad = UPLOADMAP . '/' . basename($item['bestand']);
    $totaal = (int) ($item['plen'] ?? 0);
    if (!sleutelKlopt($item)) throw new IntegriteitsFout('sleutel');
    $lengte = min($lengte ?? $totaal, $totaal - $begin);
    $verwacht = $totaal + (int) ceil($totaal / MAC_BLOK) * 16;
    clearstatcache(true, $pad);
    if (@filesize($pad) !== $verwacht) throw new IntegriteitsFout('lengte');
    if ($lengte <= 0) return;
    $stroom = @fopen($pad, 'rb');
    if (!$stroom) throw new IntegriteitsFout('openen');
    try {
        $laatsteNummer = intdiv($totaal - 1, MAC_BLOK);
        for ($nummer = intdiv($begin, MAC_BLOK), $tot = intdiv($begin + $lengte - 1, MAC_BLOK); $nummer <= $tot; $nummer++) {
            $start = $nummer * MAC_BLOK;
            $lang = min(MAC_BLOK, $totaal - $start);
            fseek($stroom, $nummer * (MAC_BLOK + 16));
            $rij = (string) fread($stroom, $lang + 16);
            if (strlen($rij) !== $lang + 16) throw new IntegriteitsFout('blok ' . $nummer);
            $versleuteld = substr($rij, 0, $lang);
            if (!hash_equals(blokTag($item['iv'], $nummer, $nummer === $laatsteNummer, $versleuteld), substr($rij, $lang))) throw new IntegriteitsFout('blok ' . $nummer);
            $leesbaar = ctr($versleuteld, $item['iv'], $start);
            $van = max($begin, $start) - $start;
            yield substr($leesbaar, $van, min($begin + $lengte, $start + $lang) - $start - $van);
        }
    } finally {
        fclose($stroom);
    }
}

function leesAlles(array $item, ?int $maximum = null): string {
    if (!is_file(UPLOADMAP . '/' . basename($item['bestand']))) return '';
    controleerSleutel($item);
    $inhoud = '';
    foreach (leesBlokken($item, 0, $maximum) as $blok) $inhoud .= $blok;
    return $inhoud;
}

// Schrijf blokken weg; geeft de extra velden voor het item terug, of null als het mislukt
// Versleuteld: blokken van MAC_BLOK bytes met elk een tag (zie boven); het laatste blok wordt als laatste gemarkeerd
function schrijfBestand(iterable $blokken, string $doel, bool $versleutel): ?array {
    $iv = $versleutel ? bin2hex(random_bytes(16)) : '';
    $stroom = @fopen($doel, 'wb');
    if (!$stroom) return null;
    $nummer = 0;
    $totaal = 0;
    $wacht = '';
    $schrijf = function (string $blok, bool $laatste) use ($stroom, $iv, &$nummer): bool {
        $versleuteld = ctr($blok, $iv, $nummer * MAC_BLOK);
        $rij = $versleuteld . blokTag($iv, $nummer, $laatste, $versleuteld);
        $nummer++;
        return @fwrite($stroom, $rij) === strlen($rij);
    };
    try {
        foreach ($blokken as $blok) {
            if (!$versleutel) {
                if (@fwrite($stroom, $blok) !== strlen($blok)) { fclose($stroom); @unlink($doel); return null; }
                continue;
            }
            $wacht .= $blok;
            $totaal += strlen($blok);
            while (strlen($wacht) > MAC_BLOK) {
                if (!$schrijf(substr($wacht, 0, MAC_BLOK), false)) { fclose($stroom); @unlink($doel); return null; }
                $wacht = substr($wacht, MAC_BLOK);
            }
        }
        if ($versleutel && $wacht !== '' && !$schrijf($wacht, true)) { fclose($stroom); @unlink($doel); return null; }
    } catch (Throwable) {
        fclose($stroom);
        @unlink($doel);
        return null;
    }
    if (!fclose($stroom)) { @unlink($doel); return null; }
    return $versleutel ? ['iv' => $iv, 'controle' => controleGetal($iv, $totaal), 'mac' => 1, 'plen' => $totaal] : [];
}

function bestandsBlokken(string $pad): Generator {
    $stroom = fopen($pad, 'rb');
    while (!feof($stroom)) {
        $blok = (string) fread($stroom, 65536);
        if ($blok !== '') yield $blok;
    }
    fclose($stroom);
}

// Zet bestaande bestanden om. Het oude bestand verdwijnt pas als de kopie klopt.
function zetOm(bool $versleutel): array {
    set_time_limit(0);
    $gelukt = 0;
    $mislukt = 0;
    foreach (gegevens()['links'] as $code => $item) {
        // Klaar als het al zo staat; versleuteld betekent hier: mét integriteitscontrole (oudere bestanden worden dus bijgewerkt)
        if (empty($item['bestand']) || ($versleutel ? (!empty($item['iv']) && !empty($item['mac'])) : empty($item['iv']))) continue;
        $oud = UPLOADMAP . '/' . basename($item['bestand']);
        if (!is_file($oud) || (!empty($item['iv']) && !sleutelKlopt($item))) { $mislukt++; continue; }
        $naam = bin2hex(random_bytes(16)) . '.bin';
        $velden = schrijfBestand(leesBlokken($item), UPLOADMAP . '/' . $naam, $versleutel);
        if ($velden === null) { $mislukt++; continue; }
        $voor = hash_init('sha256');
        $na = hash_init('sha256');
        try {
            foreach (leesBlokken($item) as $blok) hash_update($voor, $blok);
            foreach (leesBlokken(['bestand' => $naam] + $velden) as $blok) hash_update($na, $blok);
        } catch (IntegriteitsFout) {
            @unlink(UPLOADMAP . '/' . $naam); $mislukt++; continue;
        }
        if (hash_final($voor) !== hash_final($na)) { @unlink(UPLOADMAP . '/' . $naam); $mislukt++; continue; }
        $gewisseld = false;
        gegevens(function (array &$data) use ($code, $item, $naam, $velden, &$gewisseld) {
            if (($data['links'][$code]['bestand'] ?? '') !== $item['bestand']) return;
            wisVersleuteling($data['links'][$code]);
            $data['links'][$code] = ['bestand' => $naam] + $velden + $data['links'][$code];
            $data['links'][$code]['bestand'] = $naam;
            $gewisseld = true;
        });
        @unlink($gewisseld ? $oud : UPLOADMAP . '/' . $naam);
        $gewisseld ? $gelukt++ : $mislukt++;
    }
    return [$gelukt, $mislukt];
}
