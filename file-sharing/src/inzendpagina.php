<?php
// Uploadpagina voor anderen en gedeelde mappen
defined('ANGSTDROP') or exit;

// ---------- Uploadpagina voor anderen ----------
function ontvang(array $inbox, string $code): never {
    // Elk bestand is een eigen verzoek, dus ruim genoeg voor een hele map foto's
    if (limiet('inbox', 600, 600)) stop(429, 'Te veel uploads. Probeer het later opnieuw.');
    $upload = $_FILES['inzending'];
    $gelukt = 0;
    $mislukt = 0;
    foreach ((array) ($upload['name'] ?? []) as $i => $naam) {
        // Eerst een plek reserveren, zodat het maximum niet te omzeilen is
        $plek = false;
        gegevens(function (array &$data) use ($code, &$plek) {
            if (($data['links'][$code]['resterend'] ?? 0) > 0) { $data['links'][$code]['resterend']--; $plek = true; }
        });
        if (!$plek) { $mislukt++; continue; }
        [, , $fout] = bewaarBestand(array_map(fn($waarde) => is_array($waarde) ? $waarde[$i] : $waarde, $upload), '', $code, $inbox['naam']);
        if ($fout) gegevens(function (array &$data) use ($code) {
            if (isset($data['links'][$code])) $data['links'][$code]['resterend']++;
        });
        $fout ? $mislukt++ : $gelukt++;
    }
    if ($gelukt) meld("📥 $gelukt bestand(en) ontvangen via \"{$inbox['naam']}\"");
    if (isset($_SERVER['HTTP_X_AJAX'])) json(200, ['gelukt' => $gelukt, 'mislukt' => $mislukt]);
    header('Location: ' . $_SERVER['SCRIPT_NAME'] . "?$code&klaar=$gelukt&mislukt=$mislukt", true, 303);
    exit;
}

// Bestanden die via deze uploadpagina zijn binnengekomen, nieuwste eerst
function mapItems(string $code): array {
    return array_reverse(array_filter(gegevens()['links'], fn($item) => ($item['map'] ?? '') === $code && !isVerlopen($item)), true);
}

function toonInbox(array $inbox, string $code): never {
    header('Content-Type: text/html; charset=utf-8');
    header('Cache-Control: no-store');
    stuurCsp();
    $bericht = '';
    if (isset($_GET['klaar'])) {
        $bericht = (int) $_GET['klaar'] . ' bestand(en) ontvangen.';
        if (!empty($_GET['mislukt'])) $bericht .= ' ' . (int) $_GET['mislukt'] . ' mislukt (te groot of geen plek).';
    }
    echo '<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">';
    $gedeeld = !empty($inbox['gedeeld']);
    $items = $gedeeld ? mapItems($code) : [];
    echo '<title>' . veilig($inbox['naam']) . '</title>' . cspStijl() . stijl() . '</style>' . homeKnop() . '<main class="' . ($gedeeld ? 'breedte' : 'login') . '">';
    echo '<div class="' . ($gedeeld ? 'smal' : '') . '" style="text-align:center">';
    if ($gedeeld) echo '<p class="boventitel">Gedeelde map</p>';
    echo '<h1>' . veilig($inbox['naam']) . '</h1><p class="grijs">' . ($gedeeld ? 'Iedereen met deze link kan de bestanden zien en downloaden.' : 'Stuur hier je bestanden in.') . '</p><p class="melding">' . $bericht . '</p>';
    if ($inbox['resterend'] < 1) {
        echo '<p class="leeg">Er is geen plek meer.</p>';
    } else {
        echo '<form method="post" enctype="multipart/form-data" class="paneel" id="stuur" data-max="' . maxUpload() . '"><input type="file" name="inzending[]" multiple required aria-label="Bestanden">';
        echo '<p class="grijs">Nog ' . (int) $inbox['resterend'] . ' bestand(en), max. ' . grootte(maxUpload()) . ' per bestand.</p>';
        echo '<progress id="voortgang" max="1" value="0" hidden></progress><p class="grijs" id="stand" role="status"></p>';
        echo '<button class="hoofd breed">Versturen</button></form>';
        echo str_replace('<script>', cspScript(), <<<'HTML'
<script>
const formulier = document.getElementById("stuur");
formulier.addEventListener("submit", async (e) => {
  e.preventDefault();
  const bestanden = [...formulier.querySelector('[type="file"]').files];
  const knop = formulier.querySelector("button");
  const balk = document.getElementById("voortgang");
  const stand = document.getElementById("stand");
  knop.disabled = true;
  balk.hidden = false;
  let gelukt = 0;
  const fouten = [];
  for (const [nummer, bestand] of bestanden.entries()) {
    stand.textContent = `Versturen ${nummer + 1} van ${bestanden.length}: ${bestand.name}`;
    balk.value = nummer / bestanden.length;
    if (bestand.size > Number(formulier.dataset.max)) { fouten.push(`${bestand.name} (te groot)`); continue; }
    const gegevens = new FormData();
    gegevens.append("inzending[]", bestand);
    try {
      const antwoord = await fetch(location.href, { method: "POST", body: gegevens, headers: { "X-Ajax": "1" } });
      const uitslag = await antwoord.json();
      if (!uitslag.gelukt) throw new Error();
      gelukt++;
    } catch {
      fouten.push(bestand.name);
    }
  }
  const adres = new URL(location.href);
  adres.searchParams.delete("klaar");
  adres.searchParams.delete("mislukt");
  if (!fouten.length) {
    // Alles gelukt: pagina opnieuw laden met de melding bovenaan
    location.href = `${adres.pathname}?${[...adres.searchParams.keys()][0] || adres.pathname.split("/").pop()}&klaar=${gelukt}`;
    return;
  }
  balk.hidden = true;
  stand.textContent = `${gelukt} van ${bestanden.length} verstuurd. Niet gelukt: ${fouten.join(", ")}. Ververs de pagina om te zien wat erin staat.`;
  knop.disabled = false;
});
</script>
HTML);
    }
    echo '</div>';
    if ($gedeeld) {
        echo '<div class="albumkop"><h2>' . count($items) . ' bestanden</h2>';
        if ($items && empty($inbox['max'])) echo '<div class="knoppen"><a class="knop hoofd" href="?' . veilig($code) . '&amp;zip">Download alles</a></div>';
        echo '</div>';
        if (!$items) echo '<p class="leeg">Nog niets in deze map.</p>';
        echo '<div class="galerij">';
        foreach ($items as $sleutel => $item) {
            $adres = veilig(korteUrl((string) $sleutel));
            $naam = veilig($item['naam']);
            $beveiligd = !empty($item['wachtwoord']) || !empty($item['max']);
            if (!$beveiligd && isAfbeelding($item['mime'])) {
                echo "<a class=\"tegel\" href=\"$adres\"><img src=\"$adres&amp;voorbeeld\" alt=\"$naam\" loading=\"lazy\"><span>$naam</span></a>";
            } else {
                $soort = veilig(strtoupper(substr(pathinfo($item['naam'], PATHINFO_EXTENSION), 0, 5)) ?: 'FILE');
                echo "<a class=\"tegel bestand\" href=\"$adres\"><b>" . ($beveiligd ? '🔒' : $soort) . "</b><span>$naam · " . grootte($item['grootte']) . '</span></a>';
            }
        }
        echo '</div>';
    }
    if ($gedeeld) {
        $stand = md5(implode(',', array_keys($items)));
        echo str_replace('<script>', cspScript(), <<<HTML
<script>
// Nieuwe bestanden van anderen verschijnen vanzelf
(() => {
  let stand = "$stand";
  const sleutel = [...new URLSearchParams(location.search).keys()][0] || location.pathname.split("/").pop();
  setInterval(async () => {
    const formulier = document.getElementById("stuur");
    if (document.hidden || (formulier && (formulier.querySelector("button").disabled || formulier.querySelector('[type="file"]').files.length))) return;
    try {
      const antwoord = await (await fetch(location.pathname + "?" + sleutel + "&live", { cache: "no-store" })).json();
      if (antwoord.r && antwoord.r !== stand) location.href = location.pathname + "?" + sleutel;
    } catch {}
  }, 6000);
})();
</script>
HTML);
    }
    exit('</main></html>');
}
