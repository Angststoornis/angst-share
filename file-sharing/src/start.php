<?php
// Basisinstellingen en beveiligingsheaders voor elk verzoek
defined('ANGSTDROP') or exit;

date_default_timezone_set('Europe/Amsterdam');
// Foutmeldingen gaan naar het logboek van de server, nooit naar de bezoeker
ini_set('display_errors', '0');
ini_set('log_errors', '1');
header_remove('X-Powered-By');
// Niet in een frame van een andere site, niet zelf het bestandstype raden
header('X-Frame-Options: SAMEORIGIN');
header('X-Content-Type-Options: nosniff');
header('Referrer-Policy: strict-origin-when-cross-origin');
// Alleen over HTTPS: de browser gebruikt dit adres daarna een halfjaar uitsluitend via HTTPS
if (isHttps()) header('Strict-Transport-Security: max-age=15552000');
