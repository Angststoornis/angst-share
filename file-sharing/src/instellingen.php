<?php
// Vaste instellingen en grenzen
defined('ANGSTDROP') or exit;

const DATABESTAND = APPMAP . '/gegevens.php';
const UPLOADMAP = APPMAP . '/bestanden';
const HERSTELMAP = APPMAP . '/herstel';
const BACKUP_LIJST = 'angstdrop-backup.json';
const INSTALLATIEGEHEIMEN = ['sleutel', 'webhook', 'totp'];   // Blijven bij een herstel zoals ze op deze installatie zijn
const BACKUP_FORMAAT = 'angstdrop-backup';
const LOGIN_PLAFOND = 300;        // Zoveel foute pogingen van iedereen samen: dan stopt het helemaal
const ONBEKEND_MAX = 60;          // Niet-bestaande links per adres per 10 minuten
const SESSIE_STIL = 86400;        // Uitgelogd na een dag niets doen
const SESSIE_MAX = 7 * 86400;     // En na een week altijd opnieuw inloggen
const VEILIGHEIDSLOG = APPMAP . '/veiligheidslog.php';
const MAX_MB = 100;               // Maximale grootte per upload
const LIMIETBESTAND = APPMAP . '/limieten.php';
const LINKWW_MIN = 8;             // Minimale lengte van een linkwachtwoord
const LOGIN_POGINGEN = 5;         // Foute pogingen per IP per 15 minuten
const API_BOT_PER_MINUUT = 60;   // Verzoeken per botsleutel per minuut
const API_PER_MINUUT = 60;        // Verzoeken via ShareX per IP per minuut
const MAX_CODE = 500 * 1024;      // Maximale grootte van gedeelde code
// Beschikbare talen: sleutel => [naam, bestandsextensies]
const TALEN = [
    'plaintext' => ['Platte tekst', ['txt', 'log']],
    'php' => ['PHP', ['php']],
    'javascript' => ['JavaScript', ['js', 'mjs', 'cjs', 'jsx']],
    'typescript' => ['TypeScript', ['ts', 'tsx']],
    'python' => ['Python', ['py']],
    'xml' => ['HTML / XML', ['html', 'htm', 'xml']],
    'css' => ['CSS', ['css']],
    'json' => ['JSON', ['json']],
    'yaml' => ['YAML', ['yml', 'yaml']],
    'bash' => ['Bash', ['sh', 'bash']],
    'powershell' => ['PowerShell', ['ps1', 'psm1']],
    'dockerfile' => ['Dockerfile', ['dockerfile']],
    'nginx' => ['Nginx', ['nginx', 'conf']],
    'ini' => ['INI / TOML', ['ini', 'toml', 'env']],
    'sql' => ['SQL', ['sql']],
    'java' => ['Java', ['java']],
    'c' => ['C', ['c', 'h']],
    'cpp' => ['C++', ['cpp', 'cc', 'hpp']],
    'csharp' => ['C#', ['cs']],
    'go' => ['Go', ['go']],
    'rust' => ['Rust', ['rs']],
    'lua' => ['Lua', ['lua', 'luau']],
    'ruby' => ['Ruby', ['rb']],
    'kotlin' => ['Kotlin', ['kt']],
    'swift' => ['Swift', ['swift']],
    'markdown' => ['Markdown', ['md']],
];
const BEVEILIGING = "<?php exit; ?>\n"; // Zorgt dat het databestand niet te lezen is via het web
