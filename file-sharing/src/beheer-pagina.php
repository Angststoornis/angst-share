<?php defined('ANGSTDROP') or exit; ?>
<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0b0d1a">
<script>try { document.documentElement.dataset.thema = localStorage.getItem("thema") || "donker"; } catch {}</script>
<title>AngstDrop</title>
<link rel="manifest" href="index.php?_app.manifest">
<link rel="apple-touch-icon" href="index.php?_app.192">
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 96 96'%3E%3Crect width='96' height='96' rx='24' fill='%236675ff'/%3E%3Cpath d='M48 17C48 17 63 34 63 45a15 15 0 0 1-30 0C33 34 48 17 48 17Z' fill='%23fff'/%3E%3Cpath d='M48 34v18M40.5 45.5 48 53l7.5-7.5' fill='none' stroke='%236675ff' stroke-width='4.5' stroke-linecap='round' stroke-linejoin='round'/%3E%3Cpath d='M27 66v6.5a2 2 0 0 0 2 2h38a2 2 0 0 0 2-2V66' fill='none' stroke='%23fff' stroke-width='4.5' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
<link rel="icon" type="image/png" href="index.php?_app.192">
<style><?= stijl() ?></style>
</head>
<body>
<?php if (!$ingelogd): ?>
<main class="login">
  <p style="margin:0 0 20px"><svg width="72" height="72" viewBox="0 0 96 96" aria-hidden="true"><rect width="96" height="96" rx="24" fill="#6675ff"/><path d="M48 17C48 17 63 34 63 45a15 15 0 0 1-30 0C33 34 48 17 48 17Z" fill="#fff"/><path d="M48 34v18M40.5 45.5 48 53l7.5-7.5" fill="none" stroke="#6675ff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M27 66v6.5a2 2 0 0 0 2 2h38a2 2 0 0 0 2-2V66" fill="none" stroke="#fff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/></svg></p>
  <h1>Welkom terug.</h1>
  <p class="grijs">Log in op je AngstDrop.</p>
  <p class="melding" role="status"><?= veilig($melding) ?></p>
  <form method="post" class="paneel"><?= $token ?><input type="hidden" name="actie" value="login">
    <label>Wachtwoord<input type="password" name="wachtwoord" autocomplete="current-password" required autofocus></label>
    <?php if (totpAan()): ?><label>Code uit je app<input name="totp" inputmode="numeric" autocomplete="one-time-code" maxlength="7" required></label><?php endif; ?>
    <button class="hoofd breed">Inloggen</button>
  </form>
</main>
<?php else:
    $soortVan = fn(array $l) => isset($l['inbox']) ? 'inbox' : (isset($l['album']) ? 'album' : (isset($l['taal']) ? 'code' : (isset($l['bestand']) ? 'bestand' : 'link')));
    $opslag = array_sum(array_column($links, 'grootte'));
    $instel = gegevens();
    $dagen = [];
    for ($i = 13; $i >= 0; $i--) {
        $dag = date('Y-m-d', strtotime("-$i days"));
        $dagen[$dag] = (int) ($instel['dagen'][$dag] ?? 0);
    }
    $populair = $links;
    uasort($populair, fn($a, $b) => $b['kliks'] <=> $a['kliks']);
    $populair = array_slice(array_filter($populair, fn($l) => $l['kliks'] > 0), 0, 5, true);
?>
<header class="balk">
  <a class="merk" href="index.php" onclick="try { sessionStorage.removeItem('tab'); } catch {}"><svg width="30" height="30" viewBox="0 0 96 96" aria-hidden="true"><rect width="96" height="96" rx="24" fill="#6675ff"/><path d="M48 17C48 17 63 34 63 45a15 15 0 0 1-30 0C33 34 48 17 48 17Z" fill="#fff"/><path d="M48 34v18M40.5 45.5 48 53l7.5-7.5" fill="none" stroke="#6675ff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M27 66v6.5a2 2 0 0 0 2 2h38a2 2 0 0 0 2-2V66" fill="none" stroke="#fff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/></svg><span><b style="font-weight:800">Angst</b><b style="font-weight:300;color:var(--accent)">Drop</b></span></a>
  <nav class="tabs">
    <button type="button" data-tab="upload">Uploaden</button>
    <button type="button" data-tab="link">Link &amp; code</button>
    <button type="button" data-tab="muziek">Muziek</button>
    <button type="button" data-tab="albums">Albums</button>
    <button type="button" data-tab="overzicht">Archief</button>
  </nav>
  <div class="rechts">
    <form method="post"><?= $token ?><button class="stil" name="actie" value="uitloggen">Uitloggen</button></form>
    <button type="button" class="rond" data-tab="instellingen" aria-label="Instellingen" title="Instellingen">⚙</button>
    <button type="button" class="rond" id="thema" aria-label="Wissel licht en donker">◐</button>
  </div>
</header>
<main>
  <h1 class="paginakop">Wat wil je delen?</h1>

  <p class="melding" role="status"><?= veilig($melding) ?></p>
  <progress id="voortgang" max="1" value="0" hidden></progress>


  <section class="smal" data-paneel="link">
  <div class="paneel">
    <form method="post"><?= $token ?><input type="hidden" name="actie" value="maak">
      <label>Lange link<input type="url" name="doel" placeholder="https://..." required></label>
      <details class="meer"><summary>Meer opties</summary>
      <div class="twee">
        <label>Eigen naam<input name="code" placeholder="Optioneel" pattern="[A-Za-z0-9_\-]{1,40}"></label>
        <label>Verloopt na<input type="date" name="verloopt"></label>
      </div>
      <div class="twee">
        <label>Wachtwoord<input type="password" name="linkwachtwoord" placeholder="Optioneel, min. 8 tekens" minlength="8" autocomplete="new-password"></label>
        <label>Max. keer openen<input type="number" name="max" min="1" placeholder="1 = eenmalig"></label>
      </div>
      </details>
      <button class="hoofd breed">Verkorten</button>
    </form>
  </div>
  <details class="paneel blok">
    <summary>Code delen</summary>
    <form method="post"><?= $token ?><input type="hidden" name="actie" value="code">
      <div class="twee">
        <label>Titel<input name="titel" placeholder="script.py" maxlength="80"></label>
        <label>Taal<select name="taal">
          <option value="auto">Automatisch herkennen</option>
          <?php foreach (TALEN as $sleutel => [$taalnaam]): ?>
          <option value="<?= $sleutel ?>"><?= veilig($taalnaam) ?></option>
          <?php endforeach; ?>
        </select></label>
      </div>
      <label>Code<textarea name="inhoud" rows="12" spellcheck="false" required></textarea></label>
      <details class="meer"><summary>Meer opties</summary>
      <label>Verloopt na<input type="date" name="verloopt"></label>
      <div class="twee">
        <label>Wachtwoord<input type="password" name="linkwachtwoord" placeholder="Optioneel, min. 8 tekens" minlength="8" autocomplete="new-password"></label>
        <label>Max. keer openen<input type="number" name="max" min="1" placeholder="1 = eenmalig"></label>
      </div>
      </details>
      <button class="hoofd breed">Delen</button>
    </form>
  </details>
  </section>

  <section class="smal" data-paneel="upload">
    <form method="post" enctype="multipart/form-data" id="uploadformulier"><?= $token ?><input type="hidden" name="actie" value="upload">
      <div class="dropzone">
        <input type="file" name="bestanden[]" multiple required aria-label="Kies bestanden">
        <div class="stapel"><b>↓</b></div>
        <strong id="gekozen">Sleep je bestanden hierheen</strong>
        <span class="kies">Bestanden kiezen</span>
        <small>Tot <?= grootte(maxUpload()) ?> per bestand. Plakken kan met Ctrl+V.</small>
      </div>
      <details class="meer"><summary>Meer opties</summary>
      <div class="twee">
        <label>Album<select name="album">
          <option value="">Geen album</option>
          <option value="nieuw">Nieuw album</option>
          <?php foreach ($albums as $code => $album): ?>
          <option value="<?= veilig((string) $code) ?>">Aan "<?= veilig($album['naam']) ?>" toevoegen</option>
          <?php endforeach; ?>
        </select></label>
        <label>Verloopt na<input type="date" name="verloopt"></label>
      </div>
      <label id="albumveld">Naam van nieuw album<input name="albumnaam" maxlength="80"></label>
      <div class="twee">
        <label>Wachtwoord<input type="password" name="linkwachtwoord" placeholder="Optioneel, min. 8 tekens" minlength="8" autocomplete="new-password"></label>
        <label>Max. keer openen<input type="number" name="max" min="1" placeholder="1 = eenmalig"></label>
      </div>
      </details>
      <button class="hoofd breed">Uploaden</button>
    </form>
  <details class="paneel blok">
    <summary>Gedeelde map</summary>
    <p class="grijs">Maak een tijdelijke pagina waarop anderen bestanden kunnen zetten.</p>
    <form method="post"><?= $token ?><input type="hidden" name="actie" value="inbox">
      <label>Titel<input name="naam" placeholder="Onze foto's" maxlength="80"></label>
      <label><input type="checkbox" name="gedeeld" value="1" checked style="display:inline;width:auto;margin:0 8px 0 0">Iedereen met de link ziet wat erin staat</label>
      <label><input type="checkbox" name="wisbestanden" value="1" style="display:inline;width:auto;margin:0 8px 0 0">Bestanden verwijderen als de map verloopt</label>
      <div class="twee">
        <label>Max. aantal bestanden<input type="number" name="aantal" min="1" max="500" value="10" required></label>
        <label>Geldig tot en met<input type="date" name="verloopt" value="<?= date('Y-m-d', strtotime('+7 days')) ?>" required></label>
      </div>
      <label>Max. totaal in MB (leeg = alleen je opslaglimiet)<input type="number" name="ruimte" min="1" value="1000"></label>
      <label>Wachtwoord<input type="password" name="linkwachtwoord" placeholder="Optioneel, min. 8 tekens" minlength="8" autocomplete="new-password"></label>
      <button class="hoofd breed">Maak map</button>
    </form>
  </details>
  </section>


  <section class="paneel smal" data-paneel="muziek">
    <form method="post"><?= $token ?><input type="hidden" name="actie" value="muziek">
      <label>Spotify-links<textarea name="links" rows="4" required placeholder="Eén link: muziekpagina (ook een playlist)&#10;Meer links, elk op een regel: muziekalbum"></textarea></label>
      <label>Naam<input name="naam" maxlength="80" placeholder="Leeg = naam van Spotify of het eerste nummer"></label>
      <label>Berichtje<input name="bericht" maxlength="200" placeholder="Deze moet je horen"></label>
      <details class="meer"><summary>Meer opties</summary>
      <div class="twee">
        <label>Wachtwoord<input type="password" name="linkwachtwoord" placeholder="Optioneel, min. 8 tekens" minlength="8" autocomplete="new-password"></label>
        <label>Max. keer openen<input type="number" name="max" min="1" placeholder="1 = eenmalig"></label>
      </div>
      </details>
      <button class="hoofd breed">Maken</button>
    </form>
  </section>

  <section class="paneel smal" data-paneel="albums">
    <form method="post" id="albumformulier"><?= $token ?><input type="hidden" name="actie" value="albummaken">
      <label>Naam<input name="albumnaam" maxlength="80" placeholder="Albumnaam"></label>
      <label>Foto's of bestanden<input type="file" id="albumbestanden" multiple></label>
      <details class="meer"><summary>Meer opties</summary>
      <div class="twee">
        <label>Wachtwoord<input type="password" name="linkwachtwoord" placeholder="Optioneel, min. 8 tekens" minlength="8" autocomplete="new-password"></label>
        <label>Max. keer openen<input type="number" name="max" min="1" placeholder="1 = eenmalig"></label>
      </div>
      </details>
      <button class="hoofd breed">Album maken</button>
    </form>
  </section>

  <section class="paneel smal" data-paneel="overzicht">
    <details class="blok"><summary>Statistieken</summary>
    <h3>Laatste 14 dagen</h3>
    <div class="grafiek">
      <?php $hoogste = max(1, ...array_values($dagen)); foreach ($dagen as $dag => $aantal): ?>
      <div title="<?= date('d-m', strtotime($dag)) ?>: <?= $aantal ?> kliks"><?= $aantal ?: '' ?><i style="height:<?= round($aantal / $hoogste * 80) ?>%"></i><?= date('d', strtotime($dag)) ?></div>
      <?php endforeach; ?>
    </div>
    <h3>Opslag</h3>
    <?php if ($instel['opslaglimiet'] > 0): ?>
    <?php $procent = min(100, $opslag / ($instel['opslaglimiet'] * 1024 ** 3) * 100); ?>
    <div class="balkje<?= $procent > 85 ? ' vol' : '' ?>" role="img" aria-label="<?= round($procent) ?>% van de opslag gebruikt"><i style="width:<?= number_format($procent, 2, '.', '') ?>%"></i></div>
    <p class="grijs"><?= $opslag ? grootte($opslag) : '0 KB' ?> van <?= (float) $instel['opslaglimiet'] ?> GB gebruikt</p>
    <?php else: ?>
    <p class="grijs"><?= $opslag ? grootte($opslag) : '0 KB' ?> gebruikt, zonder limiet</p>
    <?php endif; ?>
    <h3>Meest geopend</h3>
    <?php if (!$populair): ?><p class="grijs">Nog niets geopend.</p><?php endif; ?>
    <ul class="inalbum">
      <?php foreach ($populair as $naam => $l): ?>
      <li><a href="<?= veilig(korteUrl((string) $naam)) ?>"><?= veilig($l['naam'] ?? (string) $naam) ?></a><span><?= (int) $l['kliks'] ?> kliks</span></li>
      <?php endforeach; ?>
    </ul>
    </details>
  </section>

  <section class="paneel smal" data-paneel="instellingen">
    <details class="blok"><summary>Domein</summary>
    <p class="grijs">Korte links gebruiken nu <?= veilig(basisUrl()) ?></p>
    <form method="post"><?= $token ?>
      <label>Eigen domein<input name="domein" value="<?= veilig(gegevens()['domein'] ?? '') ?>" placeholder="Leeg = automatisch"></label>
      <button class="hoofd" name="actie" value="domein">Opslaan</button>
      <button name="actie" value="domeinhuidig">Gebruik <?= veilig(huidigAdres()) ?></button>
    </form>
    </details>
    <details class="blok"><summary>ShareX</summary>
    <form method="post"><?= $token ?>
      <button class="hoofd" name="actie" value="sharexupload">Uploads .sxcu</button>
      <button class="hoofd" name="actie" value="sharex">Links .sxcu</button>
      <button name="actie" value="nieuwesleutel" onclick="return confirm('Oude sleutel ongeldig maken?')">Nieuwe sleutel</button>
    </form>
    </details>
    <details class="blok"><summary>Opslaglimiet</summary>
    <form method="post"><?= $token ?>
      <label>In GB, 0 = geen limiet<input type="number" name="opslaglimiet" min="0" step="any" value="<?= (float) $instel['opslaglimiet'] ?>"></label>
      <button class="hoofd" name="actie" value="opslag">Opslaan</button>
    </form>
    </details>
    <details class="blok"><summary>API voor bots</summary>
    <p class="grijs">Eigen sleutels voor bijvoorbeeld een Discord-bot. Elke sleutel krijgt alleen de rechten die je aanvinkt en is los in te trekken.</p>
    <?php foreach ($instel['api'] as $kid => $k): ?>
    <form method="post"><?= $token ?><input type="hidden" name="id" value="<?= veilig((string) $kid) ?>">
      <p><b><?= veilig($k['naam']) ?></b> · <?= veilig(implode(', ', $k['rechten'])) ?> · laatst gebruikt: <?= $k['laatst'] !== '' ? veilig($k['laatst']) : 'nog niet' ?></p>
      <button class="gevaar" name="actie" value="apiintrek" onclick="return confirm('Sleutel intrekken? De bot werkt dan niet meer.')">Intrekken</button>
    </form>
    <?php endforeach; ?>
    <form method="post"><?= $token ?>
      <label>Naam van de bot<input type="text" name="botnaam" maxlength="40" placeholder="bijv. Muziekbot" required></label>
      <?php foreach (API_RECHTEN as $recht => $uitleg): ?>
      <label><input type="checkbox" name="rechten[]" value="<?= $recht ?>"<?= $recht === 'uploaden' ? ' checked' : '' ?>> <?= $uitleg ?></label>
      <?php endforeach; ?>
      <button class="hoofd" name="actie" value="apinieuw">Sleutel maken</button>
    </form>
    <pre class="grijs" style="overflow:auto">curl -H "Authorization: Bearer adk_..." \
  -F file=@foto.png "<?= veilig(basisUrl()) ?>/?_api=upload"</pre>
    </details>
    <details class="blok"><summary>Foto's zonder locatie</summary>
    <?php $ongeschoond = count(array_filter($links, fn($l) => !empty($l['bestand']) && empty($l['schoon']) && in_array($l['mime'] ?? '', ['image/jpeg', 'image/png', 'image/webp'], true))); ?>
    <form method="post"><?= $token ?>
      <p class="grijs">Haalt GPS-locatie, cameragegevens en tijdstip uit JPEG-, PNG- en WebP-foto's bij het uploaden. De foto zelf blijft ongewijzigd.</p>
      <label>Bij nieuwe uploads
        <select name="exif">
          <option value="altijd"<?= ($instel['exif'] ?? 'altijd') !== 'uit' ? ' selected' : '' ?>>Altijd opschonen</option>
          <option value="uit"<?= ($instel['exif'] ?? 'altijd') === 'uit' ? ' selected' : '' ?>>Niet aanraken</option>
        </select>
      </label>
      <button class="hoofd" name="actie" value="exifmodus">Opslaan</button>
    </form>
    <form method="post"><?= $token ?>
      <p class="grijs"><?= $ongeschoond ?> bestaande foto('s) nog niet opgeschoond.</p>
      <?php if ($ongeschoond): ?><button name="actie" value="exifschoon" onclick="return confirm('Bestaande foto\'s opschonen? De verborgen gegevens gaan voorgoed weg.')">Bestaande foto's opschonen</button><?php endif; ?>
    </form>
    </details>
    <details class="blok"><summary>Versleuteling</summary>
    <?php
      $metBestand = array_filter($links, fn($l) => !empty($l['bestand']));
      $dicht = count(array_filter($metBestand, fn($l) => !empty($l['iv'])));
      $zonderControle = count(array_filter($metBestand, fn($l) => !empty($l['iv']) && empty($l['mac'])));
    ?>
    <p class="grijs"><?= geheim() === null ? 'Uit. Stel ANGSTDROP_SLEUTEL in bij je stack om nieuwe bestanden te versleutelen.' : 'Aan. Nieuwe bestanden worden versleuteld opgeslagen.' ?> <?= $dicht ?> van <?= count($metBestand) ?> bestanden zijn versleuteld.<?= $zonderControle ? ' ' . $zonderControle . ' daarvan zonder controle op aanpassingen (oudere bestanden): klik op "Versleutel bestaande bestanden" om die bij te werken.' : '' ?></p>
    <?php if (geheim() !== null): ?>
    <p class="grijs">Zonder de sleutel zijn versleutelde bestanden niet meer te openen. Bewaar hem buiten deze server.</p>
    <form method="post"><?= $token ?>
      <button class="hoofd" name="actie" value="versleutel">Versleutel bestaande bestanden</button>
      <button name="actie" value="ontsleutel" onclick="return confirm('Alle bestanden weer onversleuteld opslaan?')">Alles ontsleutelen</button>
    </form>
    <?php endif; ?>
    </details>
    <details class="blok"><summary>Vertrouwde IP-adressen</summary>
    <p class="grijs">Vanaf deze adressen kun je blijven inloggen, ook als anderen te vaak proberen. Je hebt zelf nog steeds <?= LOGIN_POGINGEN ?> pogingen per kwartier. Je huidige adres: <?= veilig(bezoekerIp()) ?></p>
    <form method="post"><?= $token ?>
      <label>Eén adres per regel<textarea name="adressen" rows="3" spellcheck="false"><?= veilig(implode("\n", $instel['vertrouwd'])) ?></textarea></label>
      <button class="hoofd" name="actie" value="vertrouwd">Opslaan</button>
      <button name="actie" value="vertrouwhuidig">Voeg mijn huidige IP toe</button>
    </form>
    </details>
    <details class="blok"><summary>Discord-meldingen</summary>
    <form method="post"><?= $token ?>
      <label>Webhook-URL<input type="password" name="webhook" value="<?= veilig(geheimLezen((string) $instel['webhook'])) ?>" placeholder="https://discord.com/api/webhooks/..." autocomplete="off"></label>
      <button class="hoofd" name="actie" value="webhook">Opslaan en testen</button>
    </form>
    </details>
    <?php $nieuwGeheim = $_SESSION['totp_nieuw'] ?? ''; ?>
    <details class="blok" <?= $nieuwGeheim !== '' ? 'open' : '' ?>><summary>Tweestapsverificatie</summary>
    <?php if (totpAan()): ?>
    <p class="grijs">Aan. Bij het inloggen vraagt AngstDrop ook een code uit je app. Telefoon kwijt? Maak een leeg bestand met de naam 2fa-uit in de map van de app, log in en haal het bestand daarna weer weg.</p>
    <form method="post"><?= $token ?>
      <label>Wachtwoord<input type="password" name="wachtwoord" autocomplete="current-password" required></label>
      <label>Code uit je app<input name="totp" inputmode="numeric" autocomplete="one-time-code" maxlength="7" required></label>
      <button name="actie" value="2fauit">Uitzetten</button>
    </form>
    <?php elseif ($nieuwGeheim !== ''): ?>
    <p class="grijs" style="overflow-wrap:anywhere">Scan met je authenticator-app, of typ deze sleutel over: <span class="code"><?= veilig($nieuwGeheim) ?></span></p>
    <div id="totpqr" data-adres="<?= veilig('otpauth://totp/AngstDrop?issuer=AngstDrop&secret=' . $nieuwGeheim) ?>" style="max-width:240px;margin:0 auto 12px;background:#fff;border-radius:10px"></div>
    <form method="post"><?= $token ?>
      <label>Code uit je app<input name="totp" inputmode="numeric" autocomplete="one-time-code" maxlength="7" required></label>
      <button class="hoofd" name="actie" value="2faaan">Aanzetten</button>
    </form>
    <?php else: ?>
    <p class="grijs">Uit. Hiermee heb je naast je wachtwoord ook je telefoon nodig. ShareX blijft gewoon werken.</p>
    <form method="post"><?= $token ?>
      <label>Wachtwoord<input type="password" name="wachtwoord" autocomplete="current-password" required></label>
      <button class="hoofd" name="actie" value="2fastart">Instellen</button>
    </form>
    <?php endif; ?>
    </details>
    <details class="blok"><summary>Beveiligingslogboek</summary>
    <?php $regels = array_reverse(logRegels(20)); ?>
    <?php if (!$regels): ?><p class="grijs">Nog niets gebeurd.</p><?php endif; ?>
    <?php foreach ($regels as $regel): ?><p class="grijs" style="margin:0 0 6px;font-size:.8rem;overflow-wrap:anywhere"><?= veilig(str_replace("\t", ' · ', $regel)) ?></p><?php endforeach; ?>
    </details>
    <details class="blok"><summary>Back-up</summary>
    <p class="grijs">Alle gegevens en bestanden in één zip. Bewaar hem veilig: wachtwoordhashes van beveiligde links staan erin. De ShareX-sleutel, webhook en tweestapsverificatie niet. Versleutelde bestanden blijven versleuteld en de sleutel zit er niet bij.</p>
    <form method="post"><?= $token ?><button class="hoofd" name="actie" value="backup">Download back-up</button></form>
    </details>
    <?php $prul = array_reverse($instel['prullenbak'], true); $pdagen = prullenbakDagen($instel); ?>
    <details class="blok"><summary>Prullenbak<?= $prul ? ' (' . count($prul) . ')' : '' ?></summary>
    <p class="grijs">Verwijderde items blijven <?= $pdagen ?: 'geen' ?> dagen bewaard en zijn terug te zetten. Ze tellen niet mee voor je opslaglimiet<?= $prul ? ', maar nemen nu wel ' . grootte((int) array_sum(array_map(fn($e) => (int) ($e['item']['grootte'] ?? 0), $prul))) . ' schijfruimte in' : '' ?>.</p>
    <?php foreach ($prul as $pc => $e): $pi = $e['item']; $over = max(0, (int) ceil((($e['tijd'] ?? 0) + $pdagen * 86400 - time()) / 86400)); ?>
    <form method="post"><?= $token ?><input type="hidden" name="code" value="<?= veilig((string) $pc) ?>">
      <p><b><?= veilig(itemNaam($pi)) ?></b> · <?= $soortVan($pi) ?><?= !empty($pi['grootte']) ? ' · ' . grootte((int) $pi['grootte']) : '' ?> · nog <?= $over ?> dag<?= $over === 1 ? '' : 'en' ?></p>
      <button class="hoofd" name="actie" value="herstel">Terugzetten</button>
      <button class="gevaar" name="actie" value="wisdef" onclick="return confirm('Definitief verwijderen? Dit kan niet ongedaan worden.')">Definitief weg</button>
    </form>
    <?php endforeach; ?>
    <?php if (!$prul): ?><p class="grijs">De prullenbak is leeg.</p><?php else: ?>
    <form method="post"><?= $token ?><button class="gevaar" name="actie" value="legenprullenbak" onclick="return confirm('Alles in de prullenbak definitief verwijderen?')">Prullenbak legen</button></form>
    <?php endif; ?>
    <form method="post"><?= $token ?>
      <label>Aantal dagen bewaren (0 = meteen definitief verwijderen)<input type="number" name="dagen" min="0" max="90" value="<?= $pdagen ?>"></label>
      <button name="actie" value="prullenbakdagen">Opslaan</button>
    </form>
    </details>
    <?php
      $herstelZips = array_map('basename', glob(HERSTELMAP . '/*.zip') ?: []);
      $herstelKopieen = array_map('basename', glob(HERSTELMAP . '/voor-herstel-*.php') ?: []);
      rsort($herstelKopieen);
    ?>
    <details class="blok"><summary>Back-up herstellen</summary>
    <p class="grijs">Zet de gegevens en bestanden uit een back-up van AngstDrop terug. De huidige gegevens worden eerst bewaard, bestanden die al op de server staan blijven staan. Je wachtwoord, de tweestapsverificatie, de ShareX-sleutel en de webhook blijven zoals ze nu zijn. De API-sleutels voor bots komen uit de back-up.</p>
    <form method="post" enctype="multipart/form-data"><?= $token ?>
      <label>Zip uploaden<input type="file" name="zip" accept=".zip,application/zip" required></label>
      <label><input type="checkbox" name="bevestig" value="ja" required style="display:inline-block;width:auto;margin:0 8px 0 0;vertical-align:middle"> Ik begrijp dat dit de huidige gegevens vervangt</label>
      <button class="gevaar" name="actie" value="herstelupload" onclick="return confirm('Back-up herstellen? De huidige gegevens worden vervangen.')">Herstellen</button>
    </form>
    <p class="grijs">Grote back-up? Zet het zipbestand zelf in de map <code>herstel</code> naast index.php en kies hem hier.</p>
    <?php if ($herstelZips): ?>
    <form method="post"><?= $token ?>
      <label>Zip in de map herstel<select name="zip"><?php foreach ($herstelZips as $z): ?><option value="<?= veilig($z) ?>"><?= veilig($z) ?> (<?= grootte((int) filesize(HERSTELMAP . '/' . $z)) ?>)</option><?php endforeach; ?></select></label>
      <label><input type="checkbox" name="bevestig" value="ja" required style="display:inline-block;width:auto;margin:0 8px 0 0;vertical-align:middle"> Ik begrijp dat dit de huidige gegevens vervangt</label>
      <button class="gevaar" name="actie" value="herstelkies" onclick="return confirm('Back-up herstellen? De huidige gegevens worden vervangen.')">Herstellen</button>
    </form>
    <?php endif; ?>
    <?php if ($herstelKopieen): ?>
    <form method="post"><?= $token ?>
      <label>Ongedaan maken: gegevens van vóór een herstel terugzetten<select name="kopie"><?php foreach ($herstelKopieen as $k): ?><option value="<?= veilig($k) ?>"><?= veilig(preg_replace('/^voor-herstel-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})\.php$/', '$3-$2-$1 $4:$5', $k)) ?></option><?php endforeach; ?></select></label>
      <label><input type="checkbox" name="bevestig" value="ja" required style="display:inline-block;width:auto;margin:0 8px 0 0;vertical-align:middle"> Ik begrijp dat dit de huidige gegevens vervangt</label>
      <button class="gevaar" name="actie" value="herstelkopie" onclick="return confirm('Deze gegevens terugzetten?')">Terugzetten</button>
    </form>
    <?php endif; ?>
    </details>
  </section>

  <div class="archief">
  <h2 id="archiefkop">Mijn archief</h2>
  <p class="cijfers"><span><b><?= count($links) ?></b> items</span><span><b><?= $totaal ?></b> kliks</span><span><b><?= $opslag ? grootte($opslag) : '0 KB' ?></b> opslag</span></p>
  <div class="werkbalk">
    <input type="search" id="zoek" placeholder="Zoek in je archief..." aria-label="Zoeken">
    <div class="filters">
      <button type="button" data-filter="" class="actief">Alles</button>
      <button type="button" data-filter="link">Links</button>
      <button type="button" data-filter="bestand">Bestanden</button>
      <button type="button" data-filter="code">Code</button>
      <button type="button" data-filter="inbox">Ontvangen</button>
    </div>
  </div>

  <?php if (!$links): ?><p class="leeg">Je archief is nog leeg.</p><?php endif; ?>

  <form method="post" id="bulk" class="bulk" hidden><?= $token ?>
    <strong id="aantal"></strong>
    <select name="album" aria-label="Album">
      <option value="nieuw">Nieuw album</option>
      <?php foreach ($albums as $code => $album): ?>
      <option value="<?= veilig((string) $code) ?>"><?= veilig($album['naam']) ?></option>
      <?php endforeach; ?>
    </select>
    <input name="albumnaam" placeholder="Albumnaam" maxlength="80">
    <button name="actie" value="bulkalbum">In album</button>
    <button class="gevaar" name="actie" value="bulkverwijder" onclick="return confirm('Geselecteerde items verwijderen?')">Verwijderen</button>
  </form>

  <div class="lijst">
  <?php foreach ($links as $naam => $link): $naam = (string) $naam; $kort = korteUrl($naam); $soort = $soortVan($link); ?>
  <?php
    if (isset($inMuziekalbum[$naam])) continue;
    $groep = isset($link['muziek']) || isMuziekalbum($link) ? 'muziek' : ($soort === 'album' ? 'albums' : 'overzicht');
  ?>
  <article class="link" data-soort="<?= $soort ?>" data-groep="<?= $groep ?>">
    <input type="checkbox" class="kies-item" name="codes[]" value="<?= veilig($naam) ?>" form="bulk" aria-label="Selecteer">
    <div class="voorbeeld">
      <?php
        // Eerste onbeveiligde foto als omslag van een album
        $omslag = '';
        foreach ($soort === 'album' ? $link['album'] : [] as $c) {
            $f = $links[$c] ?? null;
            if (!$f || !empty($f['wachtwoord']) || !empty($f['max'])) continue;
            if (!empty($f['hoes'])) { $omslag = $f['hoes']; break; }
            if (isAfbeelding($f['mime'] ?? '')) { $omslag = '?' . $c . '&voorbeeld'; break; }
        }
        if (!empty($link['hoes']) && empty($link['wachtwoord']) && empty($link['max'])) $omslag = $link['hoes'];
      ?>
      <?php if ($omslag !== ''): ?>
      <img src="<?= veilig($omslag) ?>" alt="" loading="lazy">
      <?php elseif ($soort === 'bestand' && isAfbeelding($link['mime']) && empty($link['wachtwoord']) && empty($link['max'])): ?>
      <img src="?<?= veilig($naam) ?>&amp;voorbeeld" alt="" loading="lazy">
      <?php else: ?>
      <span><?= ['link' => '↗', 'bestand' => '▤', 'album' => '▦', 'code' => '&lt;/&gt;', 'inbox' => '📥'][$soort] ?></span>
      <?php endif; ?>
    </div>
    <div class="inhoud">
      <a class="titel" href="<?= veilig($kort) ?>"><?= veilig(itemNaam($link)) ?></a>
      <p><span class="code">/?<?= veilig($naam) ?></span><?php
        if ($soort === 'album') echo ' · ' . count(array_filter($link['album'], fn($c) => isset($links[$c]))) . ' ' . (isMuziekalbum($link) ? 'nummers' : 'bestanden');
        elseif ($soort === 'inbox') echo (!empty($link['gedeeld']) ? ' · gedeelde map · ' . count(array_filter($links, fn($l) => ($l['map'] ?? '') === $naam)) . ' bestanden' : '') . ' · nog plek voor ' . (int) $link['resterend'];
        elseif ($soort !== 'link') echo ' · ' . grootte($link['grootte']) . (isset($link['van']) ? ' · via ' . veilig($link['van']) : '');
      ?></p>
      <small><?= (int) $link['kliks'] ?> kliks<?= $link['laatst'] ? ' · laatst ' . veilig($link['laatst']) : '' ?><?= $link['verloopt'] ? ' · verloopt na ' . veilig($link['verloopt']) : '' ?><?= !empty($link['max']) ? ' · max. ' . (int) $link['max'] . ' keer' : '' ?><?= isset($link['prive']) ? ' · 🔒 privé' : '' ?><?php $afgesloten = mapDicht((string) $naam, $links); ?><?= $afgesloten ? ' · niet meer openbaar' : '' ?><?= !empty($link['wachtwoord']) ? ' · 🔒 wachtwoord' : '' ?></small>
      <div class="acties">
        <button type="button" data-kopieer="<?= veilig($kort) ?>">Kopieer</button>
        <button type="button" data-qr="<?= veilig($kort) ?>">QR</button>
        <details><summary>Beheren</summary>
          <?php if ($soort === 'code'): ?>
          <button type="button" data-bewerk="<?= veilig($naam) ?>">Bewerk code</button>
          <?php endif; ?>
          <?php if ($soort !== 'link'): ?>
          <form method="post"><?= $token ?><input type="hidden" name="code" value="<?= veilig($naam) ?>">
            <input name="naam" value="<?= veilig($link['naam']) ?>" maxlength="200" aria-label="Naam" required>
            <button name="actie" value="hernoem">Hernoem</button>
          </form>
          <?php endif; ?>
          <?php if (isMuziekalbum($link)): ?>
          <form method="post"><?= $token ?><input type="hidden" name="actie" value="albumlinks"><input type="hidden" name="code" value="<?= veilig($naam) ?>">
            <textarea name="links" rows="2" placeholder="Spotify-links toevoegen, één per regel" aria-label="Nummers toevoegen" required></textarea>
            <button>Toevoegen</button>
          </form>
          <?php endif; ?>
          <?php if ($soort !== 'link' || isset($link['muziek'])): $kaart = embedGegevens($link, $naam, true); ?>
          <div class="voorbeeldkaart"><img src="<?= veilig($kaart['beeld']) ?>" alt="" loading="lazy"><div><b><?= veilig($kaart['titel']) ?></b><span><?= veilig($kaart['tekst']) ?></span></div></div>
          <form method="post"><?= $token ?><input type="hidden" name="actie" value="voorbeeld"><input type="hidden" name="code" value="<?= veilig($naam) ?>">
            <input name="bericht" value="<?= veilig((string) ($link['bericht'] ?? '')) ?>" maxlength="200" placeholder="Eigen beschrijving in het voorbeeld" aria-label="Beschrijving in het voorbeeld">
            <?php if ($soort === 'album'): ?>
            <select name="omslag" aria-label="Omslag voor het voorbeeld">
              <option value="">Omslag: eerste foto</option>
              <?php foreach ($link['album'] as $c): if (!isset($links[$c]) || (empty($links[$c]['hoes']) && !isAfbeelding($links[$c]['mime'] ?? ''))) continue; ?>
              <option value="<?= veilig((string) $c) ?>"<?= (string) ($link['omslag'] ?? '') === (string) $c ? ' selected' : '' ?>><?= veilig(itemNaam($links[$c])) ?></option>
              <?php endforeach; ?>
            </select>
            <?php endif; ?>
            <button>Voorbeeld opslaan</button>
          </form>
          <p class="grijs" style="font-size:.78rem;margin:0 0 8px;white-space:normal;overflow:visible">Zo zien anderen de link in Discord en WhatsApp. Beveiligde links tonen niets over de inhoud.</p>
          <?php endif; ?>
          <?php if ($soort === 'album' || $soort === 'inbox'): ?>
          <form method="post"><?= $token ?><input type="hidden" name="actie" value="alias"><input type="hidden" name="code" value="<?= veilig($naam) ?>">
            <input type="text" name="alias" value="<?= veilig((string) ($link['alias'] ?? '')) ?>" placeholder="Eigen korte naam, bv. zomer-2026" maxlength="40" pattern="[a-z0-9][a-z0-9\-]{2,39}|" autocapitalize="none" spellcheck="false" aria-label="Eigen korte naam">
            <button>Naam opslaan</button>
          </form>
          <?php endif; ?>
          <?php if ($soort === 'album'): ?>
          <form method="post"><?= $token ?><input type="hidden" name="actie" value="uitalbum"><input type="hidden" name="code" value="<?= veilig($naam) ?>">
            <ul class="inalbum">
              <?php foreach ($link['album'] as $c): if (!isset($links[$c])) continue; ?>
              <li><span><?= veilig(itemNaam($links[$c])) ?></span><button name="item" value="<?= veilig((string) $c) ?>">Uit album</button></li>
              <?php endforeach; ?>
            </ul>
          </form>
          <?php endif; ?>
          <form method="post"><?= $token ?><input type="hidden" name="code" value="<?= veilig($naam) ?>">
            <?php if ($soort === 'link'): ?>
            <input type="url" name="doel" value="<?= veilig($link['doel']) ?>" aria-label="Doel" required>
            <button name="actie" value="wijzig">Opslaan</button>
            <?php endif; ?>
            <?php $doelalbums = isset($link['muziek']) ? $muziekalbums : (isset($link['bestand']) ? $albums : []); if ($doelalbums): ?>
            <select name="album" aria-label="Album">
              <?php foreach ($doelalbums as $code => $album): ?>
              <option value="<?= veilig((string) $code) ?>"><?= veilig($album['naam']) ?></option>
              <?php endforeach; ?>
            </select>
            <button name="actie" value="inalbum" formnovalidate>In album zetten</button>
            <?php endif; ?>
            <input type="password" name="linkwachtwoord" placeholder="Nieuw wachtwoord (min. 8)" minlength="8" aria-label="Wachtwoord voor deze link" autocomplete="new-password">
            <input type="number" name="max" min="1" placeholder="Nog zoveel keer te openen" aria-label="Maximum aantal keer openen">
            <button name="actie" value="beveilig" formnovalidate>Beveiligen</button>
            <?php if (!empty($link['wachtwoord']) || !empty($link['max']) || isset($link['prive'])): ?>
            <button name="actie" value="ontgrendel" formnovalidate>Beveiliging weg</button>
            <?php endif; ?>
            <?php if ($afgesloten): ?>
            <button name="actie" value="openbaar" formnovalidate>Weer openbaar maken</button>
            <?php endif; ?>
            <button class="gevaar" name="actie" value="verwijder" formnovalidate onclick="return confirm('Verwijderen?')">Verwijderen</button>
          </form>
        </details>
      </div>
    </div>
  </article>
  <?php endforeach; ?>
  </div>
  <button type="button" id="meer" class="breed" hidden>Meer tonen</button>
  </div>
  <dialog id="codevenster">
    <form method="post"><?= $token ?><input type="hidden" name="actie" value="wijzigcode"><input type="hidden" name="code" id="codesleutel">
      <textarea name="inhoud" id="codeinhoud" rows="18" spellcheck="false" required aria-label="Code"></textarea>
      <button class="hoofd">Opslaan</button>
      <button type="button" onclick="this.closest('dialog').close()">Annuleren</button>
    </form>
  </dialog>
  <dialog id="qrvenster">
    <div id="qrbeeld"></div>
    <p id="qrtekst"></p>
    <form method="dialog"><button class="hoofd breed">Sluiten</button></form>
  </dialog>
  <footer>
    <div><b>AngstDrop</b>Bestanden delen vanaf je eigen server.</div>
  </footer>
</main>
<script src="https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.js" integrity="sha384-8FWZA6BGMXhsfO+BLtrJK0We6gg5o1JyO8xQm6peWDEUs17ACA5ziE/NIAkl9z2k" crossorigin="anonymous"></script>
<script>
const alle = (kiezer) => document.querySelectorAll(kiezer);

// QR-code voor tweestapsverificatie
const totp = document.getElementById("totpqr");
if (totp && window.qrcode) {
  const qr = qrcode(0, "M");
  qr.addData(totp.dataset.adres);
  qr.make();
  totp.innerHTML = qr.createSvgTag({ cellSize: 4, margin: 12, scalable: true });
}

// ---------- Licht en donker ----------
document.getElementById("thema").onclick = () => {
  const nieuw = document.documentElement.dataset.thema === "licht" ? "donker" : "licht";
  document.documentElement.dataset.thema = nieuw;
  try { localStorage.setItem("thema", nieuw); } catch {}
};

// ---------- Tabbladen ----------
let huidigeTab = "upload";
let soortFilter = "";
let zichtbaar = 50;
const zoek = document.getElementById("zoek");
function kiesTab(naam) {
  if (!document.querySelector(`[data-paneel="${naam}"]`)) naam = "upload";
  alle("[data-paneel]").forEach((p) => { p.hidden = p.dataset.paneel !== naam; });
  alle("[data-tab]").forEach((k) => k.classList.toggle("actief", k.dataset.tab === naam));
  // De lijst hoort bij Muziek, Albums en Archief
  const koppen = { muziek: "Mijn muziek", albums: "Mijn albums", overzicht: "Mijn archief" };
  document.querySelector(".archief").hidden = !koppen[naam];
  document.getElementById("archiefkop").textContent = koppen[naam] || "";
  document.querySelector(".filters").hidden = naam !== "overzicht";
  document.querySelector(".cijfers").hidden = naam !== "overzicht";
  if (huidigeTab !== naam) zichtbaar = 50;
  huidigeTab = naam;
  filterLijst();
  try { sessionStorage.setItem("tab", naam); } catch {}
}
alle("[data-tab]").forEach((k) => {
  k.onclick = () => {
    alle(".kies-item:checked").forEach((vak) => { vak.checked = false; });
    kiesTab(k.dataset.tab);
    telSelectie();
  };
});
let laatsteTab = "upload";
try { laatsteTab = sessionStorage.getItem("tab") || "upload"; } catch {}

// ---------- Zoeken en filteren ----------
function filterLijst() {
  const tekst = zoek.value.toLowerCase();
  let gevonden = 0;
  alle(".link").forEach((blok) => {
    // Code is ook een bestand, maar heeft een eigen filter
    const past = blok.dataset.groep === huidigeTab
      && !(huidigeTab === "overzicht" && soortFilter !== "" && blok.dataset.soort !== soortFilter)
      && blok.querySelector(".inhoud").textContent.toLowerCase().includes(tekst);
    if (past) gevonden++;
    blok.hidden = !past || gevonden > zichtbaar;
  });
  const meer = document.getElementById("meer");
  meer.hidden = gevonden <= zichtbaar;
  meer.textContent = `Meer tonen (${gevonden - zichtbaar})`;
}
zoek.addEventListener("input", () => { zichtbaar = 50; filterLijst(); });
document.getElementById("meer").onclick = () => { zichtbaar += 50; filterLijst(); };
alle("[data-filter]").forEach((knop) => {
  knop.onclick = () => {
    soortFilter = knop.dataset.filter;
    zichtbaar = 50;
    alle("[data-filter]").forEach((k) => k.classList.toggle("actief", k === knop));
    filterLijst();
  };
});

const bindKopieer = () => document.querySelectorAll("[data-kopieer]").forEach((knop) => {
  knop.onclick = async () => {
    try {
      await navigator.clipboard.writeText(knop.dataset.kopieer);
      knop.textContent = "Gekopieerd";
    } catch {
      prompt("Kopieer de link:", knop.dataset.kopieer);
    }
  };
});

kiesTab(laatsteTab);

// ---------- Slepen en plakken ----------
const uploadformulier = document.getElementById("uploadformulier");
const voortgang = document.getElementById("voortgang");
const melding = document.querySelector(".melding");
let bezig = false;

function verstuur(gegevens) {
  return new Promise((klaar, mislukt) => {
    const verzoek = new XMLHttpRequest();
    verzoek.open("POST", location.pathname);
    verzoek.setRequestHeader("X-Ajax", "1");
    verzoek.upload.onprogress = (e) => { if (e.lengthComputable) voortgang.value = e.loaded / e.total; };
    verzoek.onload = () => {
      try { klaar(JSON.parse(verzoek.responseText)); }
      catch { mislukt(new Error(verzoek.responseText.slice(0, 200))); }
    };
    verzoek.onerror = () => mislukt(new Error("Verbinding verbroken."));
    verzoek.send(gegevens);
  });
}

// Eén bestand per verzoek, zodat de PHP-limiet per bestand geldt
async function upload(bestanden) {
  if (bezig || !bestanden.length) return;
  bezig = true;
  voortgang.hidden = false;
  let album = uploadformulier.album.value;
  const wasNieuw = album === "nieuw";
  const fouten = [];
  for (const [nummer, bestand] of bestanden.entries()) {
    melding.textContent = `Uploaden ${nummer + 1} van ${bestanden.length}: ${bestand.name}`;
    const gegevens = new FormData(uploadformulier);
    gegevens.set("album", album);
    if (wasNieuw && album !== "nieuw") gegevens.set("albumgemaakt", "1");
    gegevens.delete("bestanden[]");
    gegevens.append("bestanden[]", bestand);
    try {
      const antwoord = await verstuur(gegevens);
      album = antwoord.album;
      if (antwoord.fout) fouten.push(antwoord.fout);
    } catch (fout) {
      fouten.push(`${bestand.name}: ${fout.message}`);
    }
  }
  bezig = false;
  if (fouten.length) {
    voortgang.hidden = true;
    melding.textContent = fouten.join(" ") + " Ververs de pagina om de rest te zien.";
  } else {
    // Laat meteen zien wat er is bijgekomen
    try { sessionStorage.setItem("tab", album ? "albums" : "overzicht"); } catch {}
    location.reload();
  }
}

const heeftBestanden = (e) => e.dataTransfer.types.includes("Files");
window.addEventListener("dragover", (e) => {
  if (!heeftBestanden(e)) return;
  e.preventDefault();
  document.body.classList.add("slepen");
});
window.addEventListener("dragleave", (e) => { if (!e.relatedTarget) document.body.classList.remove("slepen"); });
window.addEventListener("drop", (e) => {
  if (!heeftBestanden(e)) return;
  e.preventDefault();
  document.body.classList.remove("slepen");
  upload([...e.dataTransfer.files]);
});
window.addEventListener("paste", (e) => {
  if (e.target.closest?.("textarea, input")) return;
  const bestanden = [...e.clipboardData.files];
  if (!bestanden.length) return;
  e.preventDefault();
  upload(bestanden);
});
uploadformulier.addEventListener("submit", (e) => {
  e.preventDefault();
  upload([...uploadformulier.querySelector('[type="file"]').files]);
});

// ---------- Album maken: eerst het album, daarna de bestanden één voor één ----------
const albumformulier = document.getElementById("albumformulier");
albumformulier.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (bezig) return;
  bezig = true;
  const knop = albumformulier.querySelector("button.hoofd");
  knop.disabled = true;
  melding.textContent = "Album maken...";
  const fouten = [];
  try {
    const antwoord = await verstuur(new FormData(albumformulier));
    if (antwoord.fout) fouten.push(antwoord.fout);
    const bestanden = [...document.getElementById("albumbestanden").files];
    voortgang.hidden = !bestanden.length;
    for (const [nummer, bestand] of bestanden.entries()) {
      melding.textContent = `Uploaden ${nummer + 1} van ${bestanden.length}: ${bestand.name}`;
      const gegevens = new FormData();
      gegevens.set("token", albumformulier.elements.token.value);
      gegevens.set("actie", "upload");
      gegevens.set("album", antwoord.album);
      gegevens.set("albumgemaakt", "1");
      gegevens.append("bestanden[]", bestand);
      const resultaat = await verstuur(gegevens);
      if (resultaat.fout) fouten.push(resultaat.fout);
    }
    if (!fouten.length) { location.reload(); return; }
    melding.textContent = "Album gemaakt, maar: " + fouten.join(" ") + " Ververs de pagina.";
  } catch (fout) {
    melding.textContent = fout.message;
    knop.disabled = false;
  }
  voortgang.hidden = true;
  bezig = false;
});

// ---------- Kopieerknop bij een nieuwe link ----------
const nieuweLink = melding.textContent.match(/https?:\/\/\S+/);
if (nieuweLink) {
  const knop = document.createElement("button");
  knop.type = "button";
  knop.textContent = "Kopieer";
  knop.onclick = async () => {
    try { await navigator.clipboard.writeText(nieuweLink[0]); knop.textContent = "Gekopieerd"; }
    catch { prompt("Kopieer de link:", nieuweLink[0]); }
  };
  melding.append(knop);
}

// ---------- QR-code ----------
const bindQr = () => alle("[data-qr]").forEach((knop) => {
  knop.onclick = () => {
    if (!window.qrcode) { prompt("QR-code niet geladen. De link:", knop.dataset.qr); return; }
    const qr = qrcode(0, "M");
    qr.addData(knop.dataset.qr);
    qr.make();
    document.getElementById("qrbeeld").innerHTML = qr.createSvgTag({ cellSize: 6, margin: 24, scalable: true });
    document.getElementById("qrtekst").textContent = knop.dataset.qr;
    document.getElementById("qrvenster").showModal();
  };
});

// ---------- Meerdere items tegelijk ----------
const bulk = document.getElementById("bulk");
function telSelectie() {
  const aantal = document.querySelectorAll(".kies-item:checked").length;
  bulk.hidden = aantal === 0;
  document.getElementById("aantal").textContent = `${aantal} geselecteerd`;
  // Muziek hoort niet in een album met bestanden
  const muziek = huidigeTab === "muziek";
  bulk.album.hidden = muziek;
  bulk.querySelector('[value="bulkalbum"]').hidden = muziek;
  bulk.albumnaam.hidden = muziek || bulk.album.value !== "nieuw";
}
const bindKies = () => alle(".kies-item").forEach((k) => k.addEventListener("change", telSelectie));
bulk.album.addEventListener("change", telSelectie);
telSelectie();

// ---------- Code bewerken ----------
const bindBewerk = () => alle("[data-bewerk]").forEach((knop) => {
  knop.onclick = async () => {
    const gegevens = new FormData();
    gegevens.set("token", uploadformulier.elements.token.value);
    gegevens.set("actie", "haalcode");
    gegevens.set("code", knop.dataset.bewerk);
    try {
      const antwoord = await (await fetch(location.pathname, { method: "POST", body: gegevens })).json();
      if (antwoord.fout) throw new Error(antwoord.fout);
      document.getElementById("codesleutel").value = knop.dataset.bewerk;
      document.getElementById("codeinhoud").value = antwoord.inhoud;
      document.getElementById("codevenster").showModal();
    } catch {
      melding.textContent = "Code ophalen mislukt. Ververs de pagina.";
    }
  };
});

// Toon gekozen bestanden en het naamveld voor een nieuw album
const albumveld = document.getElementById("albumveld");
const toonAlbumveld = () => { albumveld.hidden = uploadformulier.album.value !== "nieuw"; };
uploadformulier.album.addEventListener("change", toonAlbumveld);
toonAlbumveld();
uploadformulier.querySelector('[type="file"]').addEventListener("change", (e) => {
  const aantal = e.target.files.length;
  document.getElementById("gekozen").textContent = aantal === 1 ? e.target.files[0].name : `${aantal} bestanden gekozen`;
});

// ---------- Live bijwerken: nieuwe uploads, ook via ShareX of een gedeelde map, verschijnen vanzelf ----------
const bindLijst = () => { bindKopieer(); bindQr(); bindKies(); bindBewerk(); };
bindLijst();
let liveStand = "<?= dataStand() ?>";
let liveBezig = false;
const liveRustig = () => !document.hidden && !bezig && !document.querySelector("dialog[open]")
  && !document.querySelector(".lijst details[open]")
  && !document.querySelector(".lijst :is(input:not([type=checkbox]), textarea, select):focus");
async function liveVerversen() {
  if (liveBezig) return;
  liveBezig = true;
  try {
    const stand = await (await fetch(location.pathname + "?_live", { cache: "no-store" })).json();
    if (stand.r && stand.r !== liveStand && liveRustig()) {
      const tekst = await (await fetch(location.pathname, { cache: "no-store" })).text();
      const nieuw = new DOMParser().parseFromString(tekst, "text/html");
      if (nieuw.querySelector(".lijst") && liveRustig()) {
        const gekozen = new Set([...alle(".kies-item:checked")].map((vak) => vak.value));
        document.querySelector(".lijst").innerHTML = nieuw.querySelector(".lijst").innerHTML;
        document.querySelector(".cijfers").innerHTML = nieuw.querySelector(".cijfers").innerHTML;
        for (const kiezer of ["#bulk select[name=album]", "#uploadformulier select[name=album]"]) {
          const oud = document.querySelector(kiezer);
          const vers = nieuw.querySelector(kiezer);
          if (!oud || !vers) continue;
          const keuze = oud.value;
          oud.innerHTML = vers.innerHTML;
          oud.value = keuze;
        }
        alle(".kies-item").forEach((vak) => { vak.checked = gekozen.has(vak.value); });
        bindLijst();
        filterLijst();
        telSelectie();
        liveStand = (tekst.match(/let liveStand = "(\w*)"/) || [])[1] || stand.r;
      }
    }
  } catch {}
  liveBezig = false;
}
setInterval(liveVerversen, 5000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) liveVerversen(); });
</script>
<?php endif; ?>
</body>
</html>
