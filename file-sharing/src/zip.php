<?php
// Zip zonder extra PHP-extensie
defined('ANGSTDROP') or exit;

// ---------- Zip zonder extra PHP-extensie (zonder compressie) ----------
// $afsluiter krijgt [naam => [grootte, sha256]] van alles wat erin zit en geeft [bestandsnaam, inhoud] terug voor een laatste onderdeel
function stuurZip(string $zipNaam, array $bestanden, ?callable $afsluiter = null): never {
    // Een bron is een pad (blijft zoals het is) of een versleuteld item (wordt ontsleuteld)
    $pad = fn($bron) => is_array($bron) ? UPLOADMAP . '/' . basename($bron['bestand']) : $bron;
    $bestanden = array_filter($bestanden, fn($bron) => is_file($pad($bron)));
    foreach ($bestanden as $bron) if (is_array($bron)) controleerSleutel($bron);
    if (!$bestanden) stop(404, 'Geen bestanden om te downloaden.');
    // Alleen een enkel bestand van 4 GB of meer past niet; het totaal mag wel groter zijn (zip64)
    if (max(array_map(fn($bron) => is_array($bron) ? inhoudLengte($bron) : filesize($bron), $bestanden)) >= 0xFFFFFFFF) stop(413, 'Een bestand is te groot voor de zip.');
    set_time_limit(0);
    while (ob_get_level()) ob_end_clean();
    header('Content-Type: application/zip');
    header("Content-Disposition: attachment; filename*=UTF-8''" . rawurlencode($zipNaam . '.zip'));
    header('Cache-Control: no-store');
    $tijd = ((int) date('H') << 11) | ((int) date('i') << 5);
    $datum = (((int) date('Y') - 1980) << 9) | ((int) date('n') << 5) | (int) date('j');
    $index = '';
    $positie = 0;
    $hashes = [];
    // Schrijft één onderdeel: kop, inhoud en de regel voor de inhoudsopgave achteraan
    $schrijf = function (string $naam, int $grootte, int $crc, callable $blokken) use (&$index, &$positie, $tijd, $datum) {
        $kop = pack('VvvvvvVVVvv', 0x04034b50, 20, 0x0800, 0, $tijd, $datum, $crc, $grootte, $grootte, strlen($naam), 0) . $naam;
        echo $kop;
        foreach ($blokken() as $blok) { echo $blok; flush(); }
        // Begint een bestand voorbij 4 GB, dan staat de positie in een extra zip64-veld
        $ver = $positie >= 0xFFFFFFFF;
        $extra = $ver ? pack('vvP', 1, 8, $positie) : '';
        $versie = $ver ? 45 : 20;
        $index .= pack('VvvvvvvVVVvvvvvVV', 0x02014b50, $versie, $versie, 0x0800, 0, $tijd, $datum, $crc, $grootte, $grootte, strlen($naam), strlen($extra), 0, 0, 0, 0, $ver ? 0xFFFFFFFF : $positie) . $naam . $extra;
        $positie += strlen($kop) + $grootte;
    };
    foreach ($bestanden as $naam => $bron) {
        $naam = (string) $naam;
        $grootte = is_array($bron) ? inhoudLengte($bron) : filesize($bron);
        $blokken = fn() => is_array($bron) ? leesBlokken($bron) : bestandsBlokken($bron);
        $som = hash_init('crc32b');
        $sha = $afsluiter ? hash_init('sha256') : null;
        foreach ($blokken() as $blok) { hash_update($som, $blok); if ($sha) hash_update($sha, $blok); }
        $crc = hexdec(hash_final($som));
        if ($sha) $hashes[$naam] = ['grootte' => $grootte, 'sha256' => hash_final($sha)];
        $schrijf($naam, $grootte, $crc, $blokken);
    }
    $aantal = count($bestanden);
    if ($afsluiter) {
        [$laatsteNaam, $inhoud] = $afsluiter($hashes);
        $schrijf($laatsteNaam, strlen($inhoud), hexdec(hash('crc32b', $inhoud)), fn() => [$inhoud]);
        $aantal++;
    }
    echo $index;
    $lengte = strlen($index);
    if ($positie >= 0xFFFFFFFF || $aantal >= 0xFFFF) {
        // Zip64-afsluiting en de verwijzing daarnaartoe
        echo pack('VPvvVVPPPP', 0x06064b50, 44, 45, 45, 0, 0, $aantal, $aantal, $lengte, $positie);
        echo pack('VVPV', 0x07064b50, 0, $positie + $lengte, 1);
    }
    echo pack('VvvvvVVv', 0x06054b50, 0, 0, min($aantal, 0xFFFF), min($aantal, 0xFFFF), $lengte, min($positie, 0xFFFFFFFF), 0);
    exit;
}

// Bestanden uit een album die zonder eigen beveiliging gedeeld mogen worden
function albumItems(array $album): array {
    $alles = gegevens()['links'];
    $items = [];
    foreach ($album['album'] as $code) {
        $item = $alles[$code] ?? null;
        if ($item && !isVerlopen($item)) $items[(string) $code] = $item;
    }
    return $items;
}

function albumZip(array $album): never {
    $bestanden = [];
    foreach (albumItems($album) as $code => $item) {
        if (!empty($item['wachtwoord']) || !empty($item['max'])) continue;
        // Overslaan als het ook in een beveiligd album zit dat niet ontgrendeld is
        foreach (beveiligdeHouders((string) $code, gegevens()['links']) as $c => $houder) {
            if (!empty($houder['max']) || ($_SESSION['open'][$c] ?? '') !== hash('sha256', $houder['wachtwoord'])) continue 2;
        }
        $naam = str_replace(['/', '\\', "\0"], '_', $item['naam']);
        if ($naam === '' || $naam === '.' || $naam === '..') $naam = 'bestand';
        if (isset($bestanden[$naam])) $naam = $code . '-' . $naam;
        $bestanden[$naam] = empty($item['iv']) ? UPLOADMAP . '/' . basename($item['bestand']) : $item;
    }
    stuurZip($album['naam'], $bestanden);
}
