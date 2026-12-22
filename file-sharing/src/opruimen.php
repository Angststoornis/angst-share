<?php
// Verlopen items opruimen en opties op links zetten
defined('ANGSTDROP') or exit;

function isVerlopen(array $item): bool {
    return ($item['verloopt'] !== '' && $item['verloopt'] < date('Y-m-d'))
        || (!empty($item['max']) && $item['kliks'] >= $item['max']);
}

// Verwijder verlopen en opgebruikte items, inclusief hun bestanden
function ruimOp(): void {
    $stempel = DATABESTAND . '.opgeruimd';
    if (is_file($stempel) && filemtime($stempel) > time() - 600) return;
    @touch($stempel);
    if (!array_filter(gegevens()['links'], 'isVerlopen') && !prullenbakVerlopen(gegevens())) return;
    gegevens(function (array &$data) {
        foreach (prullenbakVerlopen($data) as $oud) wisUitPrullenbak($data, $oud);
        foreach ($data['links'] as $code => $item) {
            if (!isVerlopen($item)) continue;
            // Opgebruikte albums en mappen blijven nog een uur, zodat de bezoeker kan downloaden
            if ((isset($item['album']) || isset($item['inbox'])) && !empty($item['max']) && time() - ($item['gebruikt'] ?? 0) < 3600) continue;
            erfBeveiliging($data, (string) $code);
            // Alleen als hier bij het maken van de map om is gevraagd, en alleen na de einddatum
            if (!empty($item['wisbestanden']) && $item['verloopt'] !== '' && $item['verloopt'] < date('Y-m-d')) {
                foreach ($data['links'] as $c => $los) {
                    if (($los['map'] ?? '') !== (string) $code) continue;
                    @unlink(UPLOADMAP . '/' . basename($los['bestand']));
                    unset($data['links'][$c]);
                }
            }
            if (!empty($item['bestand'])) @unlink(UPLOADMAP . '/' . basename($item['bestand']));
            unset($data['links'][$code]);
        }
    });
}

// Is het opgegeven linkwachtwoord te kort? Leeg mag (dan verandert er niets)
function linkwwTeKort(string $w): bool { return $w !== '' && mb_strlen($w) < LINKWW_MIN; }
const LINKWW_TEKST = 'Een linkwachtwoord heeft minimaal 8 tekens.';

// Zet wachtwoord en maximum op een item; lege waarden veranderen niets
function pasOpties(string $code): void {
    $wachtwoord = is_string($_POST['linkwachtwoord'] ?? null) ? $_POST['linkwachtwoord'] : '';
    $max = max(0, (int) veld('max'));
    if ($code === '' || ($wachtwoord === '' && $max === 0)) return;
    gegevens(function (array &$data) use ($code, $wachtwoord, $max) {
        if (!isset($data['links'][$code])) return;
        if ($wachtwoord !== '') $data['links'][$code]['wachtwoord'] = password_hash($wachtwoord, PASSWORD_DEFAULT);
        // Het maximum telt vanaf nu
        if ($max > 0) $data['links'][$code]['max'] = $data['links'][$code]['kliks'] + $max;
    });
}
