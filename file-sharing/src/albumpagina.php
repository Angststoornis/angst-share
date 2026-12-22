<?php
// Openbare albumpagina
defined('ANGSTDROP') or exit;

// ---------- Openbare albumpagina ----------
function toonAlbum(array $album, string $code): never {
    $items = albumItems($album);
    header('Content-Type: text/html; charset=utf-8');
    header('Cache-Control: no-store');
    stuurCsp();
    echo '<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">';
    echo '<title>' . veilig($album['naam']) . '</title>' . cspStijl() . stijl() . '</style>' . homeKnop() . '<main class="breedte">';
    echo '<div class="albumkop"><div><p class="boventitel">Album</p><h1>' . veilig($album['naam']) . '</h1>';
    echo '<p class="grijs">' . count($items) . ' bestanden · ' . grootte((int) array_sum(array_column($items, 'grootte'))) . '</p></div><div class="knoppen">';
    // Bij een maximum aantal keer openen zou de zip niet meer werken
    if ($items && empty($album['max'])) echo '<a class="knop hoofd" href="?' . veilig($code) . '&amp;zip">Download alles</a>';
    echo '<button type="button" id="kopieer">Kopieer link</button></div></div>';
    if (!$items) echo '<p class="leeg">Dit album is nog leeg.</p>';
    echo '<div class="galerij">';
    foreach ($items as $sleutel => $item) {
        $adres = veilig(korteUrl((string) $sleutel));
        $naam = veilig($item['naam']);
        $beveiligd = !empty($item['wachtwoord']) || !empty($item['max']);
        if (!$beveiligd && isAfbeelding($item['mime'])) {
            echo "<a class=\"tegel\" href=\"$adres\" data-foto=\"$adres&amp;voorbeeld\" data-naam=\"$naam\"><img src=\"$adres&amp;voorbeeld\" alt=\"$naam\" loading=\"lazy\"><span>$naam</span></a>";
        } elseif (!$beveiligd && str_starts_with($item['mime'], 'video/')) {
            echo "<div class=\"tegel\"><video src=\"$adres\" controls preload=\"metadata\"></video></div>";
        } else {
            $soort = veilig(strtoupper(substr(pathinfo($item['naam'], PATHINFO_EXTENSION), 0, 5)) ?: 'FILE');
            echo "<a class=\"tegel bestand\" href=\"$adres\"><b>" . ($beveiligd ? '🔒' : $soort) . "</b><span>$naam · " . grootte($item['grootte']) . '</span></a>';
        }
    }
    echo '</div></main><dialog id="kijker"><img id="groot" alt=""><p id="onderschrift"></p><div class="knoppen">';
    echo '<button type="button" id="vorige" aria-label="Vorige">‹</button><a class="knop hoofd" id="download" download>Download</a><button type="button" id="volgende" aria-label="Volgende">›</button><button type="button" id="sluit">Sluiten</button></div></dialog>';
    echo str_replace('<script>', cspScript(), <<<'HTML'
<script>
const fotos = [...document.querySelectorAll("[data-foto]")];
const kijker = document.getElementById("kijker");
let nu = 0;
function toon(nummer) {
  nu = (nummer + fotos.length) % fotos.length;
  const foto = fotos[nu];
  document.getElementById("groot").src = foto.dataset.foto;
  document.getElementById("groot").alt = foto.dataset.naam;
  document.getElementById("onderschrift").textContent = `${foto.dataset.naam} · ${nu + 1} van ${fotos.length}`;
  const download = document.getElementById("download");
  download.href = foto.dataset.foto;
  download.download = foto.dataset.naam;
}
fotos.forEach((foto, i) => foto.addEventListener("click", (e) => { e.preventDefault(); toon(i); kijker.showModal(); }));
document.getElementById("vorige").onclick = () => toon(nu - 1);
document.getElementById("volgende").onclick = () => toon(nu + 1);
document.getElementById("sluit").onclick = () => kijker.close();
kijker.addEventListener("keydown", (e) => {
  if (e.key === "ArrowLeft") toon(nu - 1);
  if (e.key === "ArrowRight") toon(nu + 1);
});
// Vegen op een telefoon
let start = null;
kijker.addEventListener("touchstart", (e) => { start = e.touches[0].clientX; });
kijker.addEventListener("touchend", (e) => {
  const verschil = e.changedTouches[0].clientX - start;
  if (Math.abs(verschil) > 60) toon(nu + (verschil < 0 ? 1 : -1));
});
document.getElementById("kopieer").onclick = async (e) => {
  try { await navigator.clipboard.writeText(location.href); e.target.textContent = "Gekopieerd"; }
  catch { prompt("Kopieer de link:", location.href); }
};
</script></html>
HTML);
    exit;
}
