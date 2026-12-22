<?php
// Beveiligingslogboek
defined('ANGSTDROP') or exit;

// ---------- Beveiligingslogboek (zonder wachtwoorden, codes uit de app of sleutels) ----------
function logboek(string $wat): void {
    $regel = date('Y-m-d H:i:s') . "\t" . bezoekerIp() . "\t" . preg_replace('/[^\x20-\x7e]/', '?', $wat);
    error_log('AngstDrop beveiliging: ' . str_replace("\t", ' ', $regel));
    $slot = slot(VEILIGHEIDSLOG, LOCK_EX);
    if (!is_file(VEILIGHEIDSLOG)) @file_put_contents(VEILIGHEIDSLOG, BEVEILIGING);
    @file_put_contents(VEILIGHEIDSLOG, $regel . "\n", FILE_APPEND);
    clearstatcache(true, VEILIGHEIDSLOG);
    if (filesize(VEILIGHEIDSLOG) > 200 * 1024) {
        @file_put_contents(VEILIGHEIDSLOG, BEVEILIGING . implode("\n", logRegels(1000)) . "\n");
    }
    fclose($slot);
}

function logRegels(int $aantal): array {
    $inhoud = is_file(VEILIGHEIDSLOG) ? substr((string) file_get_contents(VEILIGHEIDSLOG), strlen(BEVEILIGING)) : '';
    return array_slice(array_values(array_filter(explode("\n", $inhoud))), -$aantal);
}
