<?php
// Voorbeeldkaartjes in Discord, WhatsApp, Telegram, enz.
defined('ANGSTDROP') or exit;

// ---------- Embeds in Discord, WhatsApp, Telegram, enz. ----------
function isPreviewBot(): bool {
    return (bool) preg_match('/Discordbot|Twitterbot|facebookexternalhit|WhatsApp|Slackbot|Slack-ImgProxy|TelegramBot|LinkedInBot|SkypeUriPreview|redditbot|Mastodon|Embedly/i', $_SERVER['HTTP_USER_AGENT'] ?? '');
}

// Kort fragment zonder tekens halverwege af te breken
function inkorten(string $tekst, int $tekens): string {
    return preg_match('/^.{0,' . $tekens . '}/us', $tekst, $deel) ? $deel[0] . (strlen($deel[0]) < strlen($tekst) ? '…' : '') : '';
}

// Titel, tekst en beeld van het kaartje dat Discord, WhatsApp en andere apps bij een link tonen
// $licht slaat het lezen van code over, voor de voorbeeldkaart in het beheer
function embedGegevens(array $item, string $code, bool $licht = false): array {
    $titel = 'Beveiligde link';
    $tekst = 'Open de link om verder te gaan.';
    $beeld = basisUrl() . '/index.php?_app.512';
    $groot = false;
    // Van beveiligde of beperkte links verraden we niets
    if (empty($item['wachtwoord']) && empty($item['max'])) {
        $titel = $item['naam'] ?? 'AngstDrop';
        $eigen = trim((string) ($item['bericht'] ?? ''));
        $openbaar = fn(array $f) => empty($f['wachtwoord']) && empty($f['max']);
        if (isset($item['muziek'])) {
            $tekst = $eigen ?: 'Luister op Spotify';
            if ($item['hoes'] !== '') $beeld = $item['hoes'];
        } elseif (isset($item['album'])) {
            $inhoud = albumItems($item);
            $tekst = $eigen ?: (isMuziekalbum($item) ? 'Muziekalbum · ' . count($inhoud) . ' nummers' : 'Album · ' . count($inhoud) . ' bestanden');
            // Eerst de zelfgekozen omslag, anders de eerste foto of hoes
            $volgorde = isset($item['omslag'], $inhoud[(string) $item['omslag']]) ? [(string) $item['omslag'] => $inhoud[(string) $item['omslag']]] + $inhoud : $inhoud;
            foreach ($volgorde as $c => $f) {
                if (!empty($f['hoes']) && $openbaar($f)) { $beeld = $f['hoes']; $groot = true; break; }
                if (isAfbeelding($f['mime'] ?? '') && $openbaar($f)) { $beeld = korteUrl((string) $c, 'voorbeeld'); $groot = true; break; }
            }
        } elseif (isset($item['inbox'])) {
            $tekst = $eigen ?: (!empty($item['gedeeld']) ? 'Gedeelde map · bekijk en voeg bestanden toe.' : 'Stuur hier je bestanden in.');
        } elseif (isset($item['taal'])) {
            $tekst = $eigen ?: ($licht ? 'Code · de eerste regels staan in het voorbeeld' : inkorten(leesAlles($item, 2000), 300));
        } else {
            if (isAfbeelding($item['mime'])) { $beeld = korteUrl($code, 'voorbeeld'); $groot = true; }
            $tekst = $eigen ?: grootte($item['grootte']) . ' · Gedeeld via AngstDrop';
        }
    }
    return ['titel' => $titel, 'tekst' => $tekst, 'beeld' => $beeld, 'groot' => $groot];
}

// Kleine pagina met alleen de gegevens voor het voorbeeldkaartje
function toonEmbed(array $item, string $code): never {
    ['titel' => $titel, 'tekst' => $tekst, 'beeld' => $beeld, 'groot' => $groot] = embedGegevens($item, $code);
    header('Content-Type: text/html; charset=utf-8');
    header('Cache-Control: no-store');
    $meta = ['og:site_name' => 'AngstDrop', 'og:type' => 'website', 'og:url' => korteUrl($code), 'og:title' => $titel, 'og:description' => $tekst, 'og:image' => $beeld];
    echo '<!doctype html><html lang="nl"><meta charset="utf-8"><title>' . veilig($titel) . '</title>';
    foreach ($meta as $sleutel => $waarde) echo '<meta property="' . $sleutel . '" content="' . htmlspecialchars($waarde, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') . '">';
    echo '<meta name="twitter:card" content="' . ($groot ? 'summary_large_image' : 'summary') . '"><meta name="theme-color" content="#6675ff">';
    exit('</html>');
}
