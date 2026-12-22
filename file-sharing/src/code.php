<?php
// Gedeelde code met kleuren
defined('ANGSTDROP') or exit;

// Taal op basis van de bestandsnaam; leeg als die niets zegt
function taalVanNaam(string $naam): string {
    $klein = strtolower($naam);
    if ($klein === 'dockerfile') return 'dockerfile';
    $extensie = pathinfo($klein, PATHINFO_EXTENSION);
    foreach (TALEN as $taal => [, $extensies]) {
        if (in_array($extensie, $extensies, true)) return $taal;
    }
    return '';
}

// Is dit bestand code die we met kleuren kunnen tonen?
function isCodeBestand(string $naam, string $pad): bool {
    return taalVanNaam($naam) !== '' && filesize($pad) <= MAX_CODE && preg_match('//u', file_get_contents($pad)) === 1;
}

// Pagina met gekleurde code; het herkennen van de taal gebeurt in de browser
function toonCode(array $item, string $code): never {
    $pad = UPLOADMAP . '/' . basename($item['bestand']);
    if (!is_file($pad)) stop(404, 'Bestand niet gevonden.');
    $inhoud = leesAlles($item);
    $nonce = bin2hex(random_bytes(16));
    $bron = 'https://cdn.jsdelivr.net/npm/@highlightjs/cdn-assets@11.11.1';
    header('Content-Type: text/html; charset=utf-8');
    header('Cache-Control: no-store');
    header('X-Content-Type-Options: nosniff');
    header("Content-Security-Policy: default-src 'none'; script-src https://cdn.jsdelivr.net 'nonce-$nonce'; style-src https://cdn.jsdelivr.net 'unsafe-inline'; font-src https://cdn.jsdelivr.net");
    echo '<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">';
    echo '<title>' . veilig($item['naam']) . '</title>';
    echo "<link rel=\"stylesheet\" href=\"$bron/styles/github-dark.min.css\" integrity=\"sha384-wH75j6z1lH97ZOpMOInqhgKzFkAInZPPSPlZpYKYTOqsaizPvhQZmAtLcPKXpLyH\" crossorigin=\"anonymous\">";
    echo '<style>' . stijl() . '</style>' . homeKnop() . '<main class="breedte"><p class="boventitel" id="taal">Code</p><h1>' . veilig($item['naam']) . '</h1>';
    echo '<p class="knoppen"><button id="kopieer" class="hoofd">Kopieer code</button><a href="?' . veilig($code) . '&amp;raw">Raw</a></p>';
    $taal = isset(TALEN[$item['taal']]) ? $item['taal'] : 'auto';
    // De eerste regel na <pre> negeert de browser, daarom staat code direct achter de tag
    echo '<pre><code id="code" data-taal="' . $taal . '">' . veilig($inhoud) . '</code></pre></main>';
    $scripts = [
        'highlight.min.js' => 'RH2xi4eIQ/gjtbs9fUXM68sLSi99C7ZWBRX1vDrVv6GQXRibxXLbwO2NGZB74MbU',
        'languages/dockerfile.min.js' => 'hly+Rz036+A3/domxShxHoja13X3lfx8nyG3V8aMeOe7Efwu6gUaSrDxq9BKwYk4',
        'languages/powershell.min.js' => 'q/8iVbv95DiFN+l7qeoBwJ0Wju7gozJemMfG3DdxiOR8CfA/2dKvKA3W5t4l/n9t',
        'languages/nginx.min.js' => 'CppArOy5YFkx1rJ0ZUWNnkF+CAV5OO9pHj3Fk7Kox4p/9H581UDmEck1buzehnjF',
    ];
    foreach ($scripts as $script => $hash) {
        echo "<script src=\"$bron/$script\" integrity=\"sha384-$hash\" crossorigin=\"anonymous\"></script>";
    }
    $namen = json_encode(array_map(fn($regel) => $regel[0], TALEN), JSON_HEX_TAG);
    echo "<script nonce=\"$nonce\">const NAMEN = $namen;";
    echo <<<'JS'

const blok = document.getElementById("code");
const tekst = blok.textContent;
document.getElementById("kopieer").onclick = async (e) => {
  try { await navigator.clipboard.writeText(tekst); e.target.textContent = "Gekopieerd"; }
  catch { getSelection().selectAllChildren(blok); }
};
// Eerst duidelijke kenmerken, daarna laat highlight.js raden
function herken() {
  if (/^\s*<\?php/i.test(tekst)) return "php";
  if (/^#!.*\bpython/.test(tekst)) return "python";
  if (/^#!.*\b(ba|z)?sh\b/.test(tekst)) return "bash";
  if (/^#!.*\bnode\b/.test(tekst)) return "javascript";
  if (/^\s*<(!doctype|html)/i.test(tekst)) return "xml";
  if (/^FROM \S+/m.test(tekst) && /^(RUN|COPY|CMD|ENTRYPOINT) /m.test(tekst)) return "dockerfile";
  try { if (/^\s*[\[{]/.test(tekst)) { JSON.parse(tekst); return "json"; } } catch {}
  if (!window.hljs) return "plaintext";
  const gok = hljs.highlightAuto(tekst, Object.keys(NAMEN).filter((t) => t !== "plaintext" && hljs.getLanguage(t)));
  return gok.relevance >= 3 ? gok.language : "plaintext";
}
const taal = blok.dataset.taal === "auto" ? herken() : blok.dataset.taal;
document.getElementById("taal").textContent = NAMEN[taal] || taal;
if (window.hljs) {
  blok.innerHTML = hljs.highlight(tekst, { language: taal, ignoreIllegals: true }).value;
  blok.className = "hljs";
}
</script></html>
JS;
    exit;
}
