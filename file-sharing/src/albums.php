<?php
// Albums: maken, vullen en muziekalbums
defined('ANGSTDROP') or exit;

function maakAlbum(string $naam, bool $muziek = false): string {
    $code = '';
    gegevens(function (array &$data) use (&$code, $naam, $muziek) {
        do { $code = 'a' . bin2hex(random_bytes(8)); } while (isset($data['links'][$code]));
        $data['links'][$code] = ['doel' => '', 'album' => [], 'naam' => $naam ?: 'Album', 'kliks' => 0, 'laatst' => '', 'verloopt' => '']
            + ($muziek ? ['soort' => 'muziek'] + ($naam === '' ? ['autonaam' => true] : []) : []);
    });
    return $code;
}

function inAlbum(string $album, string $item): void {
    gegevens(function (array &$data) use ($album, $item) {
        $iets = $data['links'][$item] ?? [];
        if (!isset($data['links'][$album]['album'])) return;
        if (!isset($iets[isMuziekalbum($data['links'][$album]) ? 'muziek' : 'bestand'])) return;
        if (!in_array($item, $data['links'][$album]['album'], true)) $data['links'][$album]['album'][] = $item;
        // Een naamloos album krijgt de naam van het eerste nummer
        if (!empty($data['links'][$album]['autonaam']) && isset($iets['muziek'])) {
            $data['links'][$album]['naam'] = $iets['naam'];
            unset($data['links'][$album]['autonaam']);
        }
    });
}

function itemNaam(array $item): string {
    return $item['naam'] ?? (preg_replace('#^https?://(www\.)?#i', '', rtrim($item['doel'], '/')) ?: $item['doel']);
}

function isMuziekalbum(array $item): bool { return ($item['soort'] ?? '') === 'muziek'; }

// Geplakte tekst naar Spotify-links, ook de spotify:track:... vorm
function spotifyLinks(string $tekst): array {
    $tekst = preg_replace('#spotify:(track|album|playlist|artist|episode|show):#', 'https://open.spotify.com/$1/', $tekst);
    return array_values(array_filter(preg_split('/\s+/', $tekst, -1, PREG_SPLIT_NO_EMPTY), fn($adres) => preg_match(SPOTIFY, $adres) === 1));
}

// Zet Spotify-links in een muziekalbum, maximaal 50 per keer
function nummersInAlbum(string $album, array $adressen): void {
    foreach (array_slice($adressen, 0, 50) as $adres) {
        [$nieuw, $fout] = voegToe($adres, '', '');
        if (!$fout) inAlbum($album, $nieuw);
    }
}
