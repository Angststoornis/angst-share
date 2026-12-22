<?php
// Limieten en pogingen per adres
defined('ANGSTDROP') or exit;

function leesLimieten(): array {
    $inhoud = is_file(LIMIETBESTAND) ? (string) file_get_contents(LIMIETBESTAND) : '';
    return json_decode(substr($inhoud, strlen(BEVEILIGING)), true) ?: [];
}

// Tel een poging; geeft 0 terug als het mag, anders het aantal seconden wachten
// Met $iedereen telt de limiet voor alle bezoekers samen
function limietSleutel(string $soort, bool $iedereen = false): string {
    // IPv6 telt per /64, anders is de limiet met een ander adres uit hetzelfde netwerk te omzeilen
    return $soort . ':' . ($iedereen ? '*' : (bin2hex(netwerk(bezoekerIp())) ?: bezoekerIp()));
}

// Hoe vaak er al geteld is, zonder iets bij te tellen
function teller(string $soort, bool $iedereen = false): int {
    $regel = leesLimieten()[limietSleutel($soort, $iedereen)] ?? null;
    return $regel && $regel['tot'] > time() ? $regel['aantal'] : 0;
}

// Poging op een wachtwoord. Bij veel fouten van iedereen samen krijgt elk adres nog maar
// één poging, zodat jij niet buitengesloten wordt. Pas bij het plafond stopt het helemaal.
function poging(string $soort, int $perAdres, int $drempel): int {
    $samen = isVertrouwd() ? 0 : teller($soort . '-fout', true);
    $wacht = limiet($soort, $samen >= $drempel ? 1 : $perAdres, 900);
    if (!$wacht && $samen >= LOGIN_PLAFOND) $wacht = 900;
    return $wacht;
}

function telFout(string $soort, int $drempel): void {
    limiet($soort . '-fout', PHP_INT_MAX, 900, true);
    if (teller($soort . '-fout', true) === $drempel) meld("⚠️ Veel foute wachtwoorden ($soort). Kijk in het beveiligingslogboek.");
}

function limiet(string $soort, int $maximum, int $venster, bool $iedereen = false): int {
    $slot = slot(LIMIETBESTAND, LOCK_EX);
    $nu = time();
    $data = array_filter(leesLimieten(), fn($regel) => $regel['tot'] > $nu);
    $sleutel = limietSleutel($soort, $iedereen);
    $regel = $data[$sleutel] ?? ['aantal' => 0, 'tot' => $nu + $venster];
    $wacht = $regel['aantal'] >= $maximum ? $regel['tot'] - $nu : 0;
    if (!$wacht) $regel['aantal']++;
    $data[$sleutel] = $regel;
    schrijf(LIMIETBESTAND, BEVEILIGING . json_encode($data));
    fclose($slot);
    return $wacht;
}

function wisLimiet(string $soort): void {
    $slot = slot(LIMIETBESTAND, LOCK_EX);
    $data = leesLimieten();
    unset($data[limietSleutel($soort)]);
    schrijf(LIMIETBESTAND, BEVEILIGING . json_encode($data));
    fclose($slot);
}
