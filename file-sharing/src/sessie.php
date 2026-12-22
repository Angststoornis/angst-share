<?php
// Sessies, inloggen en live bijwerken
defined('ANGSTDROP') or exit;

function startSessie(): void {
    if (session_status() === PHP_SESSION_ACTIVE) return;
    // Lax: na het openen vanuit een andere app blijft een ontgrendelde link werken
    session_set_cookie_params(['httponly' => true, 'samesite' => 'Lax', 'secure' => isHttps()]);
    ini_set('session.gc_maxlifetime', '86400');
    ini_set('session.use_strict_mode', '1');
    session_name('linkverkorter');
    session_start();
}

function isIngelogd(bool $aanraken = true): bool {
    if (($_SESSION['ingelogd'] ?? '') !== hash('sha256', WACHTWOORD)) return false;
    $nu = time();
    if ($nu - ($_SESSION['actief'] ?? 0) > SESSIE_STIL || $nu - ($_SESSION['sinds'] ?? 0) > SESSIE_MAX) {
        unset($_SESSION['ingelogd']);
        return false;
    }
    if ($aanraken) $_SESSION['actief'] = $nu;
    return true;
}

// Verandert zodra er iets in de gegevens wijzigt: een upload, een klik, een verwijdering
function dataStand(): string {
    clearstatcache(true, DATABESTAND);
    return substr(md5(@filemtime(DATABESTAND) . '-' . @filesize(DATABESTAND)), 0, 12);
}

// De open beheerpagina vraagt dit regelmatig. Het houdt je sessie niet wakker.
function liveAntwoord(): never {
    header('Cache-Control: no-store');
    if (!isset($_COOKIE['linkverkorter'])) json(403, ['fout' => 'Niet ingelogd']);
    startSessie();
    $goed = isIngelogd(false);
    session_write_close();
    $goed ? json(200, ['r' => dataStand()]) : json(403, ['fout' => 'Niet ingelogd']);
}
