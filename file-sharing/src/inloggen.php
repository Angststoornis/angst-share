<?php
// Wachtwoord en tweestapsverificatie
defined('ANGSTDROP') or exit;

// ---------- Wachtwoord en tweestapsverificatie ----------
function wachtwoordKlopt(string $invoer): bool {
    return password_get_info(WACHTWOORD)['algo'] ? password_verify($invoer, WACHTWOORD) : hash_equals(WACHTWOORD, $invoer);
}

// Staat het wachtwoord nog leesbaar in config.php, dan vervangen we het door een hash.
// Lukt schrijven niet, dan blijft alles zoals het was. Geeft terug wat nu geldt.
function hashConfig(string $invoer): string {
    $pad = APPMAP . '/config.php';
    if (password_get_info(WACHTWOORD)['algo'] || !is_file($pad)) return WACHTWOORD;
    $hash = password_hash($invoer, defined('PASSWORD_ARGON2ID') ? PASSWORD_ARGON2ID : PASSWORD_DEFAULT);
    $inhoud = "<?php\n// Gehasht wachtwoord. Nieuw wachtwoord nodig? Zet het hier leesbaar neer, bij de volgende login wordt het weer gehasht.\nreturn " . var_export($hash, true) . ";\n";
    $tijdelijk = $pad . '.tmp.php';
    if (@file_put_contents($tijdelijk, $inhoud) !== strlen($inhoud) || !@rename($tijdelijk, $pad)) {
        @unlink($tijdelijk);
        return WACHTWOORD;
    }
    if (function_exists('opcache_invalidate')) opcache_invalidate($pad, true);
    return $hash;
}

const BASE32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';

function nieuwTotpGeheim(): string {
    $geheim = '';
    foreach (str_split(random_bytes(32)) as $byte) $geheim .= BASE32[ord($byte) & 31];
    return $geheim;
}

// Code zoals een authenticator-app die maakt (RFC 6238, 6 cijfers, 30 seconden)
function totpCode(string $geheim, int $stap): string {
    $bits = '';
    foreach (str_split($geheim) as $teken) $bits .= str_pad(decbin((int) strpos(BASE32, $teken)), 5, '0', STR_PAD_LEFT);
    $sleutel = '';
    foreach (str_split($bits, 8) as $byte) if (strlen($byte) === 8) $sleutel .= chr(bindec($byte));
    $hash = hash_hmac('sha1', pack('J', $stap), $sleutel, true);
    $begin = ord($hash[19]) & 15;
    $getal = unpack('N', substr($hash, $begin, 4))[1] & 0x7fffffff;
    return str_pad((string) ($getal % 1000000), 6, '0', STR_PAD_LEFT);
}

// Geeft de tijdstap terug waarbij de code past, of null
function totpStap(string $geheim, string $invoer): ?int {
    $invoer = preg_replace('/\s+/', '', $invoer);
    $nu = intdiv(time(), 30);
    foreach ([$nu - 1, $nu, $nu + 1] as $stap) if (hash_equals(totpCode($geheim, $stap), $invoer)) return $stap;
    return null;
}

// Een bestand "2fa-uit" in de map van de app zet de tweede stap uit (telefoon kwijt)
function totpAan(): bool { return !empty(gegevens()['totp']['geheim']) && !is_file(APPMAP . '/2fa-uit'); }

// Controleert en verbruikt de code, zodat dezelfde code niet twee keer werkt
function gebruikTotp(string $invoer): bool {
    $goed = false;
    gegevens(function (array &$data) use ($invoer, &$goed) {
        $stap = totpStap($data['totp']['geheim'] ?? '', $invoer);
        if ($stap === null || $stap <= ($data['totp']['laatst'] ?? 0)) return;
        $data['totp']['laatst'] = $stap;
        $goed = true;
    });
    return $goed;
}
