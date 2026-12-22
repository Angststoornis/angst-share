<?php
// Weekcijfers voor de bot ("wrapped"): wat er in de laatste dagen is geüpload en geopend
defined('ANGSTDROP') or exit;

const WRAPPED_SOORTEN = ['afbeelding', 'video', 'audio', 'bestand', 'code', 'link', 'album', 'muziek', 'map'];

// De soort voor de cijfers: bestanden worden gesplitst op type
function wrappedSoort(string $code, array $item): string {
    $soort = apiItem($code, $item)['soort'];
    if ($soort !== 'bestand') return $soort;
    $hoofd = explode('/', (string) ($item['mime'] ?? ''))[0];
    return match ($hoofd) { 'image' => 'afbeelding', 'video' => 'video', 'audio' => 'audio', default => 'bestand' };
}

function wrappedLeeg(): array { return ['totaal' => 0, 'per_soort' => array_fill_keys(WRAPPED_SOORTEN, 0), 'grootte' => 0, 'via_bot' => 0]; }

// Cijfers over de laatste $dagen dagen en de periode daarvoor. Items zonder bekende aanmaaktijd (gemaakt = 0 of ontbreekt) tellen niet mee.
function wrappedGegevens(int $dagen): array {
    $data = gegevens();
    $nu = time();
    $van = $nu - $dagen * 86400;
    $vorigVan = $van - $dagen * 86400;
    $tel = ['periode' => wrappedLeeg(), 'vorige' => wrappedLeeg()];
    $perDag = [];
    $top = null;
    $alle = $data['links'];
    foreach ($data['prullenbak'] ?? [] as $c => $inhoud) if (is_array($inhoud['item'] ?? null)) $alle[$c] = $inhoud['item'];
    foreach ($alle as $c => $item) {
        $t = (int) ($item['gemaakt'] ?? 0);
        if ($t < $vorigVan || $t >= $nu + 60) continue;
        $nuPeriode = $t >= $van;
        $groep = $nuPeriode ? 'periode' : 'vorige';
        $soort = wrappedSoort((string) $c, $item);
        $tel[$groep]['totaal']++;
        $tel[$groep]['per_soort'][$soort]++;
        $tel[$groep]['grootte'] += (int) ($item['grootte'] ?? 0);
        if (!empty($item['api'])) $tel[$groep]['via_bot']++;
        if ($nuPeriode) {
            $dag = date('Y-m-d', $t);
            $perDag[$dag] = ($perDag[$dag] ?? 0) + 1;
            $kliks = (int) ($item['kliks'] ?? 0);
            if ($kliks > 0 && ($top === null || $kliks > $top['kliks'])) {
                $top = ['code' => (string) $c, 'naam' => itemNaam($item), 'soort' => $soort, 'kliks' => $kliks, 'url' => korteUrl((string) $c)];
            }
        }
    }
    ksort($perDag);
    $drukste = null;
    foreach ($perDag as $dag => $aantal) if ($drukste === null || $aantal > $drukste['uploads']) $drukste = ['datum' => $dag, 'uploads' => $aantal];

    // Kliks per dag worden 30 dagen bewaard; de periode daarvoor is dus alleen bekend bij hooguit 15 dagen
    $som = function (int $vanDag, int $totDag) use ($data, $nu) {
        $totaal = 0;
        for ($i = $vanDag; $i <= $totDag; $i++) $totaal += (int) ($data['dagen'][date('Y-m-d', $nu - $i * 86400)] ?? 0);
        return $totaal;
    };
    $sinds = (int) ($data['statistieken_sinds'] ?? 0);
    return [
        'dagen' => $dagen, 'van' => date('c', $van), 'tot' => date('c', $nu),
        'sinds' => $sinds > 0 ? date('c', $sinds) : null,
        // Volledig: alle items in deze periode zijn met een aanmaaktijd vastgelegd
        'volledig' => $sinds > 0 && $sinds <= $van,
        'uploads' => $tel['periode'], 'vorige' => $tel['vorige'] + ['volledig' => $sinds > 0 && $sinds <= $vorigVan],
        'kliks' => ['periode' => $som(0, $dagen - 1), 'vorige' => $dagen <= 15 ? $som($dagen, 2 * $dagen - 1) : null],
        'drukste_dag' => $drukste, 'populairste' => $top,
        'opslag' => ['gebruikt' => gebruikteOpslag()],
    ];
}
