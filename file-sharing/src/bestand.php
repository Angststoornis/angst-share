<?php
// Een bestand naar de bezoeker sturen (ook in delen)
defined('ANGSTDROP') or exit;

function isAfbeelding(string $mime): bool {
    return in_array($mime, ['image/png', 'image/jpeg', 'image/gif', 'image/webp', 'image/avif'], true);
}

// Stuur een bestand naar de bezoeker, ook in delen (nodig om in video's te spoelen)
function verstuurBestand(array $item): never {
    $pad = UPLOADMAP . '/' . basename($item['bestand']);
    if (!is_file($pad)) stop(404, 'Bestand niet gevonden.');
    controleerSleutel($item);
    $mime = $item['mime'];
    $tonen = isAfbeelding($mime) || in_array($mime, ['video/mp4', 'video/webm', 'audio/mpeg', 'audio/ogg', 'application/pdf'], true);
    // Tekst altijd als platte tekst; HTML en SVG worden gedownload en niet uitgevoerd
    if (str_starts_with($mime, 'text/') && $mime !== 'text/html') { $mime = 'text/plain; charset=utf-8'; $tonen = true; }

    // PDF's die anderen hebben ingestuurd worden voor bezoekers gedownload in plaats van getoond
    if ($mime === 'application/pdf' && !empty($item['map']) && homeKnop() === '') $tonen = false;
    header('Content-Type: ' . ($tonen ? $mime : 'application/octet-stream'));
    header('Content-Disposition: ' . ($tonen ? 'inline' : 'attachment') . "; filename*=UTF-8''" . rawurlencode($item['naam']));
    header('X-Content-Type-Options: nosniff');
    if (!$tonen || $mime !== 'application/pdf') header("Content-Security-Policy: default-src 'none'; img-src 'self'; media-src 'self'; style-src 'unsafe-inline'; sandbox");
    header('Accept-Ranges: bytes');
    header('Cache-Control: private, no-cache');

    $totaal = inhoudLengte($item);
    $begin = 0;
    $eind = $totaal - 1;
    if (preg_match('/^bytes=(\d*)-(\d*)$/', $_SERVER['HTTP_RANGE'] ?? '', $deel) && ($deel[1] !== '' || $deel[2] !== '')) {
        if ($deel[1] === '') {
            $begin = max(0, $totaal - (int) $deel[2]);
        } else {
            $begin = (int) $deel[1];
            if ($deel[2] !== '') $eind = min($eind, (int) $deel[2]);
        }
        if ($begin > $eind) { header("Content-Range: bytes */$totaal"); stop(416, 'Ongeldig bereik.'); }
        http_response_code(206);
        header("Content-Range: bytes $begin-$eind/$totaal");
    }
    $resterend = $eind - $begin + 1;
    // Eerst het eerste stuk controleren, zodat een aangepast bestand een foutmelding geeft en geen half bestand
    $stroom = leesBlokken($item, $begin, $resterend);
    try { $stroom->current(); } catch (IntegriteitsFout) {
        foreach (['Content-Length', 'Content-Range', 'Content-Disposition'] as $kop) header_remove($kop);
        logboek('bestand aangepast of beschadigd');
        stop(500, 'Dit bestand is beschadigd of aangepast en wordt niet getoond.');
    }
    header('Content-Length: ' . $resterend);
    if ($_SERVER['REQUEST_METHOD'] === 'HEAD') exit;
    while (ob_get_level()) ob_end_clean();
    foreach ($stroom as $blok) {
        if (connection_aborted()) break;
        echo $blok;
        flush();
    }
    exit;
}
