<?php
// Gegevensbestand: vergrendelen, lezen en veilig wegschrijven
defined('ANGSTDROP') or exit;

// Slot via een apart bestand, zodat het databestand veilig vervangen kan worden
function slot(string $pad, int $soort) {
    $slot = @fopen($pad . '.lock', 'c');
    if (!$slot) stop(500, 'Kan niet schrijven. Controleer de schrijfrechten en de vrije schijfruimte.');
    flock($slot, $soort);
    return $slot;
}

// Eerst volledig naar een tijdelijk bestand, daarna pas vervangen
function schrijf(string $pad, string $inhoud): void {
    $tijdelijk = $pad . '.tmp.php';
    if (@file_put_contents($tijdelijk, $inhoud) !== strlen($inhoud) || !@rename($tijdelijk, $pad)) {
        @unlink($tijdelijk);
        stop(507, 'Opslaan mislukt, waarschijnlijk is de schijf vol. Bestaande gegevens zijn niet gewijzigd.');
    }
}

function standaardGegevens(): array {
    return ['links' => [], 'sleutel' => '', 'dagen' => [], 'opslaglimiet' => 5, 'webhook' => '', 'vertrouwd' => [], 'totp' => [], 'exif' => 'altijd', 'api' => [], 'prullenbak' => [], 'prullenbakdagen' => 7];
}

// Lees of wijzig de gegevens, met een slot tegen gelijktijdig schrijven
function gegevens(?callable $wijzig = null): array {
    // Lezen gebeurt één keer per verzoek; wijzigen leest altijd opnieuw onder het slot
    static $geheugen = null;
    if (!$wijzig && $geheugen !== null) return $geheugen;
    $slot = slot(DATABESTAND, $wijzig ? LOCK_EX : LOCK_SH);
    $inhoud = is_file(DATABESTAND) ? file_get_contents(DATABESTAND) : '';
    $data = $inhoud === '' ? [] : json_decode(substr((string) $inhoud, strlen(BEVEILIGING)), true);
    if ($inhoud === false || !is_array($data)) stop(500, 'gegevens.php is beschadigd.');
    $data += standaardGegevens();
    if ($wijzig) {
        $voor = array_flip(array_map('strval', array_keys($data['links'])));
        $prullenVoor = array_flip(array_map('strval', array_keys($data['prullenbak'])));
        $wijzig($data);
        // Nieuwe items krijgen hun aanmaaktijd mee (voor de weekcijfers); wat uit de prullenbak terugkomt of bij een herstel verschijnt, niet
        foreach ($data['links'] as $c => &$nieuwItem) {
            if (!isset($voor[(string) $c]) && !isset($nieuwItem['gemaakt']) && !isset($prullenVoor[(string) $c])) $nieuwItem['gemaakt'] = time();
        }
        unset($nieuwItem);
        // Vanaf wanneer aanmaaktijden worden bijgehouden; de weekcijfers weten daarmee of een periode volledig is
        if (!isset($data['statistieken_sinds'])) $data['statistieken_sinds'] = time();
        schrijf(DATABESTAND, BEVEILIGING . json_encode($data, JSON_INVALID_UTF8_SUBSTITUTE));
    }
    fclose($slot);
    return $geheugen = $data;
}

// Eén stijl voor alle pagina's, in de stijl van DropZone
