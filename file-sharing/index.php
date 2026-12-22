<?php
// AngstDrop: link verkorten, bestanden en foto's delen, albums, muziekpagina's, ShareX en een bot-API. Vereist PHP 8.1 of hoger.
// Dit bestand is de ingang. De rest van het programma staat in de map src/ (die moet naast dit bestand staan).

// Zet je wachtwoord in config.php, dan blijft het staan bij updates: <?php return 'jouwwachtwoord';
const WACHTWOORD_HIER = 'verander-mij';   // Of pas het hier aan (minimaal 8 tekens)
const BASIS_URL  = ''; // Leeg = het domein waarop je de app opent. Bijvoorbeeld 'https://deel.example.com'; een domein bij Instellingen gaat voor

// ---------- Vanaf hier hoef je niets aan te passen ----------
const APPMAP = __DIR__;
const ANGSTDROP = true;   // De bestanden in src/ doen niets als ze los worden opgevraagd
define('WACHTWOORD', is_file(APPMAP . '/config.php') ? (string) require APPMAP . '/config.php' : WACHTWOORD_HIER);

// Eerst alles wat iets definieert (in deze volgorde), daarna de basisinstellingen en de afhandeling van het verzoek
$definities = ['instellingen', 'icoon', 'basis', 'stijl', 'hulp', 'versleuteling', 'foto', 'opslag', 'herstel', 'bestand', 'limieten',
               'albums', 'code', 'bezoeker', 'zip', 'albumpagina', 'inzendpagina', 'app', 'muziek', 'embed', 'sessie', 'logboek',
               'inloggen', 'opruimen', 'api', 'statistieken', 'beveiligde-links'];
$afhandeling = ['start', 'aanvraag', 'beheer-acties', 'beheer-pagina'];
foreach (array_merge($definities, $afhandeling) as $onderdeel) {
    if (!is_file(APPMAP . '/src/' . $onderdeel . '.php')) {
        http_response_code(500);
        header('Content-Type: text/plain; charset=utf-8');
        exit("AngstDrop: src/$onderdeel.php ontbreekt. Zet de hele map src/ uit het pakket naast index.php.\n");
    }
}
foreach ($definities as $onderdeel) require APPMAP . '/src/' . $onderdeel . '.php';
foreach ($afhandeling as $onderdeel) require APPMAP . '/src/' . $onderdeel . '.php';
