<?php
// Muziekpagina voor Spotify
defined('ANGSTDROP') or exit;

// ---------- Muziekpagina voor Spotify ----------
const SPOTIFY = '#^https://open\.spotify\.com/(?:intl-[a-z-]+/)?(track|album|playlist|artist|episode|show)/([A-Za-z0-9]{22})(?:[/?\#]|$)#i';

// Haal titel en hoes op bij Spotify; geeft [] terug als het geen Spotify-link is
function spotifyInfo(string $doel): array {
    if (!preg_match(SPOTIFY, $doel, $m)) return [];
    $soort = strtolower($m[1]);
    $context = stream_context_create(['http' => ['timeout' => 4, 'header' => 'User-Agent: AngstDrop']]);
    $antwoord = @file_get_contents('https://open.spotify.com/oembed?url=' . rawurlencode("https://open.spotify.com/$soort/{$m[2]}"), false, $context);
    $info = json_decode((string) $antwoord, true);
    $hoes = (string) ($info['thumbnail_url'] ?? '');
    // Alleen afbeeldingen van Spotify zelf toelaten
    if (!preg_match('#^https://[a-z0-9.-]+\.(scdn\.co|spotifycdn\.com)/[A-Za-z0-9/_.-]+$#i', $hoes)) $hoes = '';
    return ['muziek' => [$soort, $m[2]], 'naam' => inkorten((string) ($info['title'] ?? 'Spotify'), 200), 'hoes' => $hoes];
}

function toonMuziek(array $item, ?array $nummers = null): never {
    $isAlbum = $nummers !== null;
    $nummers ??= [$item];
    // Beveiligde nummers worden niet ingeladen, die krijgen alleen een link
    $hoes = '';
    foreach ($nummers as $n) if (!empty($n['hoes']) && (!$isAlbum || (empty($n['wachtwoord']) && empty($n['max'])))) { $hoes = veilig($n['hoes']); break; }
    $namen = ['track' => 'Nummer', 'album' => 'Album', 'playlist' => 'Afspeellijst', 'artist' => 'Artiest', 'episode' => 'Aflevering', 'show' => 'Podcast'];
    header('Content-Type: text/html; charset=utf-8');
    header('Cache-Control: no-store');
    header("Content-Security-Policy: default-src 'none'; img-src https://*.scdn.co https://*.spotifycdn.com; frame-src https://open.spotify.com; style-src 'unsafe-inline'; font-src https://cdn.jsdelivr.net");
    echo '<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' . veilig($item['naam']) . '</title><style>' . stijl();
    echo <<<'CSS'
:root{color-scheme:dark;--bg:#07070b;--tekst:#f4f2ee;--grijs:#b9b6c4}
body{overflow-x:hidden}
.waas{position:fixed;inset:-80px;width:calc(100% + 160px);height:calc(100% + 160px);object-fit:cover;filter:blur(60px) saturate(1.4) brightness(.38);z-index:-1}
.muziek{max-width:460px;margin:auto;padding:36px 20px;text-align:center}
.plaat{position:relative;width:min(78vw,320px);aspect-ratio:1;margin:8px auto 30px;border-radius:50%;background:repeating-radial-gradient(circle,#0c0c0e 0 2px,#1b1b1f 3px,#0c0c0e 4px);box-shadow:0 30px 80px #000c;animation:draai 8s linear infinite}
.plaat::before{content:"";position:absolute;inset:0;border-radius:50%;background:conic-gradient(transparent 0 12%,#ffffff1c 18%,transparent 26% 62%,#ffffff12 68%,transparent 76%)}
.plaat img,.plaat .label{position:absolute;inset:20%;width:60%;height:60%;border-radius:50%;object-fit:cover;background:#6675ff}
.plaat::after{content:"";position:absolute;inset:48%;border-radius:50%;background:#07070b;box-shadow:0 0 0 2px #ffffff55}
@keyframes draai{to{transform:rotate(1turn)}}
@media (prefers-reduced-motion:reduce){.plaat{animation:none}}
.muziek h1{font-size:clamp(1.8rem,8vw,2.6rem)}
.bericht{font:italic 1.15rem/1.5 Georgia,serif;color:var(--grijs);margin:0 0 22px;overflow-wrap:anywhere}
iframe{display:block;width:100%;border:0;border-radius:12px;margin:12px 0}
CSS;
    echo '</style>';
    if ($hoes !== '') echo '<img class="waas" src="' . $hoes . '" alt="">';
    echo homeKnop() . '<main class="muziek"><div class="plaat">' . ($hoes !== '' ? '<img src="' . $hoes . '" alt="Hoes">' : '<span class="label"></span>') . '</div>';
    echo '<p class="boventitel">' . ($isAlbum ? 'Muziekalbum · ' . count($nummers) . ' nummers' : $namen[$item['muziek'][0]]) . '</p><h1>' . veilig($item['naam']) . '</h1>';
    if (!empty($item['bericht'])) echo '<p class="bericht">“' . veilig($item['bericht']) . '”</p>';
    foreach ($nummers as $code => $n) {
        if ($isAlbum && (!empty($n['wachtwoord']) || !empty($n['max']))) {
            echo '<p><a href="' . veilig(korteUrl((string) $code)) . '">🔒 Beveiligd nummer</a></p>';
            continue;
        }
        [$soort, $id] = $n['muziek'];
        $hoogte = in_array($soort, ['track', 'episode'], true) ? ($isAlbum ? 80 : 152) : 352;
        echo "<iframe src=\"https://open.spotify.com/embed/$soort/$id\" height=\"$hoogte\" loading=\"lazy\" title=\"Spotify-speler\" allow=\"autoplay; clipboard-write; encrypted-media; fullscreen; picture-in-picture\"></iframe>";
    }
    if (!$nummers) echo '<p class="bericht">Hier staat nog niets in.</p>';
    exit(($isAlbum ? '' : '<a href="' . veilig($item['doel']) . '" rel="noopener noreferrer">Open in Spotify ↗</a>') . '</main></html>');
}
