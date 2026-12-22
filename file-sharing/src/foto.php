<?php
// Foto's zonder locatie: EXIF, GPS, XMP en IPTC verwijderen
defined('ANGSTDROP') or exit;

// ---------- Foto's zonder locatie: EXIF, GPS, XMP en IPTC uit de foto halen ----------
// Alleen de metadata gaat eruit. De beeldgegevens blijven byte voor byte hetzelfde, dus er is geen kwaliteitsverlies.
function exifAan(): bool { return (gegevens()['exif'] ?? 'altijd') !== 'uit'; }

function fotoSoort(string $pad): string {
    $kop = (string) @file_get_contents($pad, false, null, 0, 12);
    if (str_starts_with($kop, "\xFF\xD8\xFF")) return 'jpeg';
    if (str_starts_with($kop, "\x89PNG\r\n\x1a\n")) return 'png';
    if (str_starts_with($kop, 'RIFF') && substr($kop, 8, 4) === 'WEBP') return 'webp';
    return '';
}

// Blokken van precies 64 KB: de versleuteling rekent met posities die een veelvoud van 16 zijn
function herblok(iterable $blokken, int $maat = 65536): Generator {
    $buffer = '';
    foreach ($blokken as $blok) {
        $buffer .= $blok;
        while (strlen($buffer) >= $maat) {
            yield substr($buffer, 0, $maat);
            $buffer = substr($buffer, $maat);
        }
    }
    if ($buffer !== '') yield $buffer;
}

function schoneBlokken(string $pad, string $soort): Generator {
    yield from herblok(match ($soort) {
        'jpeg' => jpegBlokken($pad),
        'png' => pngBlokken($pad),
        default => webpBlokken($pad),
    });
}

// Draaiing van de foto (1-8) uit een EXIF-blok; dat is geen locatie en moet blijven kloppen
function exifStand(string $data): int {
    $t = substr($data, 6);
    if (strlen($t) < 14) return 1;
    $vorm = substr($t, 0, 2) === 'II' ? ['v', 'V'] : (substr($t, 0, 2) === 'MM' ? ['n', 'N'] : null);
    if ($vorm === null) return 1;
    $begin = unpack($vorm[1], substr($t, 4, 4))[1];
    if ($begin + 2 > strlen($t)) return 1;
    $aantal = unpack($vorm[0], substr($t, $begin, 2))[1];
    for ($i = 0; $i < $aantal; $i++) {
        $plek = $begin + 2 + 12 * $i;
        if ($plek + 12 > strlen($t)) break;
        if (unpack($vorm[0], substr($t, $plek, 2))[1] === 0x0112) {
            $stand = unpack($vorm[0], substr($t, $plek + 8, 2))[1];
            return $stand >= 1 && $stand <= 8 ? $stand : 1;
        }
    }
    return 1;
}

function jpegStand(int $stand): string {
    return "\xFF\xE1" . pack('n', 34) . "Exif\0\0MM\0*" . pack('N', 8) . pack('n', 1) . pack('nnNnn', 0x0112, 3, 1, $stand, 0) . pack('N', 0);
}

function jpegBlokken(string $pad): Generator {
    $f = fopen($pad, 'rb');
    try {
        if (fread($f, 2) !== "\xFF\xD8") throw new RuntimeException('Geen JPEG.');
        $kop = [];
        $stand = 1;
        while (true) {
            $m = (string) fread($f, 2);
            if (strlen($m) < 2 || $m[0] !== "\xFF") throw new RuntimeException('JPEG is beschadigd.');
            $t = ord($m[1]);
            if ($t === 0xFF) { fseek($f, -1, SEEK_CUR); continue; }
            if ($t === 0x00 || $t === 0xD9) throw new RuntimeException('JPEG is beschadigd.');
            if ($t === 0x01 || ($t >= 0xD0 && $t <= 0xD8)) continue;
            $l = (string) fread($f, 2);
            if (strlen($l) < 2) throw new RuntimeException('JPEG is afgebroken.');
            $n = unpack('n', $l)[1] - 2;
            if ($n < 0) throw new RuntimeException('JPEG is beschadigd.');
            $data = $n > 0 ? (string) fread($f, $n) : '';
            if (strlen($data) !== $n) throw new RuntimeException('JPEG is afgebroken.');
            $deel = $m . $l . $data;
            if ($t === 0xE1 && str_starts_with($data, "Exif\0\0")) $stand = max($stand, exifStand($data));
            if ($t === 0xDA) {
                yield "\xFF\xD8";
                if (isset($kop[0]) && ord($kop[0][1]) === 0xE0) yield array_shift($kop);
                if ($stand > 1) yield jpegStand($stand);
                yield implode('', $kop);
                yield $deel;
                // De beeldgegevens gaan ongewijzigd mee tot het eerste einde-van-beeld; alles erna (ook ingesloten voorbeelden) vervalt
                $vorige = '';
                while (!feof($f)) {
                    $blok = (string) fread($f, 65536);
                    if ($blok === '') break;
                    $samen = $vorige . $blok;
                    $plek = strpos($samen, "\xFF\xD9");
                    if ($plek !== false) {
                        yield substr($samen, strlen($vorige), $plek + 2 - strlen($vorige));
                        return;
                    }
                    yield $blok;
                    $vorige = substr($blok, -1);
                }
                return;
            }
            // Alle toepassingsblokken en opmerkingen eruit, behalve kleurprofiel en de basisgegevens
            $metadata = ($t >= 0xE0 && $t <= 0xEF) || $t === 0xFE;
            $houd = !$metadata || $t === 0xEE
                || ($t === 0xE0 && !str_starts_with($data, 'JFXX'))
                || ($t === 0xE2 && str_starts_with($data, "ICC_PROFILE\0"));
            if ($houd) $kop[] = $deel;
        }
    } finally {
        fclose($f);
    }
}

function pngBlokken(string $pad): Generator {
    $f = fopen($pad, 'rb');
    try {
        $teken = "\x89PNG\r\n\x1a\n";
        if (fread($f, 8) !== $teken) throw new RuntimeException('Geen PNG.');
        yield $teken;
        while (true) {
            $kop = (string) fread($f, 8);
            if (strlen($kop) < 8) throw new RuntimeException('PNG is afgebroken.');
            $n = unpack('N', $kop)[1];
            $type = substr($kop, 4, 4);
            if (in_array($type, ['eXIf', 'tEXt', 'zTXt', 'iTXt', 'tIME'], true)) {
                fseek($f, $n + 4, SEEK_CUR);
                continue;
            }
            yield $kop;
            for ($rest = $n + 4; $rest > 0;) {
                $d = (string) fread($f, min(65536, $rest));
                if ($d === '') throw new RuntimeException('PNG is afgebroken.');
                yield $d;
                $rest -= strlen($d);
            }
            if ($type === 'IEND') return;
        }
    } finally {
        fclose($f);
    }
}

function webpBlokken(string $pad): Generator {
    $f = fopen($pad, 'rb');
    try {
        $kop = (string) fread($f, 12);
        if (strlen($kop) < 12 || !str_starts_with($kop, 'RIFF') || substr($kop, 8, 4) !== 'WEBP') throw new RuntimeException('Geen WebP.');
        $einde = min((int) filesize($pad), 8 + unpack('V', substr($kop, 4, 4))[1]);
        $delen = [];
        $totaal = 4;
        for ($plek = 12; $plek + 8 <= $einde;) {
            fseek($f, $plek);
            $c = (string) fread($f, 8);
            if (strlen($c) < 8) throw new RuntimeException('WebP is afgebroken.');
            $naam = substr($c, 0, 4);
            $n = unpack('V', substr($c, 4, 4))[1];
            if ($plek + 8 + $n > $einde) throw new RuntimeException('WebP is afgebroken.');
            if ($naam !== 'EXIF' && $naam !== 'XMP ') {
                $delen[] = [$plek, $naam, $n];
                $totaal += 8 + $n + ($n & 1);
            }
            $plek += 8 + $n + ($n & 1);
        }
        if (!$delen) throw new RuntimeException('WebP is leeg.');
        yield 'RIFF' . pack('V', $totaal) . 'WEBP';
        foreach ($delen as [$plek, $naam, $n]) {
            fseek($f, $plek + 8);
            yield $naam . pack('V', $n);
            for ($rest = $n, $eerste = true; $rest > 0; $eerste = false) {
                $d = (string) fread($f, min(65536, $rest));
                if ($d === '') throw new RuntimeException('WebP is afgebroken.');
                // Vlaggenbyte van VP8X: geen EXIF (bit 3) en geen XMP (bit 2) meer
                if ($eerste && $naam === 'VP8X') $d[0] = chr(ord($d[0]) & ~0x0C);
                yield $d;
                $rest -= strlen($d);
            }
            if ($n & 1) yield "\0";
        }
    } finally {
        fclose($f);
    }
}

// Bestaande foto's één keer opschonen. Het oude bestand verdwijnt pas als de nieuwe goed is weggeschreven.
function schoonBestaand(): array {
    set_time_limit(0);
    $gelukt = 0;
    $mislukt = 0;
    foreach (gegevens()['links'] as $code => $item) {
        if (empty($item['bestand']) || !empty($item['schoon']) || !in_array($item['mime'] ?? '', ['image/jpeg', 'image/png', 'image/webp'], true)) continue;
        $oud = UPLOADMAP . '/' . basename($item['bestand']);
        if (!is_file($oud) || (!empty($item['iv']) && !sleutelKlopt($item))) { $mislukt++; continue; }
        $tijdelijk = UPLOADMAP . '/' . bin2hex(random_bytes(8)) . '.tmp';
        $naam = bin2hex(random_bytes(16)) . '.bin';
        $velden = null;
        $grootte = 0;
        try {
            if (schrijfBestand(leesBlokken($item), $tijdelijk, false) !== null && ($soort = fotoSoort($tijdelijk)) !== '') {
                $velden = schrijfBestand(schoneBlokken($tijdelijk, $soort), UPLOADMAP . '/' . $naam, !empty($item['iv']));
                $grootte = $velden === null ? 0 : (int) ($velden['plen'] ?? filesize(UPLOADMAP . '/' . $naam));
            }
        } finally {
            @unlink($tijdelijk);
        }
        if ($velden === null || $grootte <= 0) { @unlink(UPLOADMAP . '/' . $naam); $mislukt++; continue; }
        $gewisseld = false;
        gegevens(function (array &$data) use ($code, $item, $naam, $velden, $grootte, &$gewisseld) {
            if (($data['links'][$code]['bestand'] ?? '') !== $item['bestand']) return;
            wisVersleuteling($data['links'][$code]);
            $data['links'][$code] = $velden + $data['links'][$code];
            $data['links'][$code]['bestand'] = $naam;
            $data['links'][$code]['grootte'] = $grootte;
            $data['links'][$code]['schoon'] = true;
            $gewisseld = true;
        });
        @unlink($gewisseld ? $oud : UPLOADMAP . '/' . $naam);
        $gewisseld ? $gelukt++ : $mislukt++;
    }
    return [$gelukt, $mislukt];
}
