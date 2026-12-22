<?php
// Stijlblad en de Content-Security-Policy voor publieke pagina's
defined('ANGSTDROP') or exit;

// CSP voor de pagina's die bezoekers zien (album, map, wachtwoord, foutmeldingen): alleen eigen scripts en stijl via een nonce
function cspNonce(): string { static $n = null; return $n ??= bin2hex(random_bytes(16)); }
function cspStijl(): string { return '<style nonce="' . cspNonce() . '">'; }
function cspScript(): string { return '<script nonce="' . cspNonce() . '">'; }
function stuurCsp(): void {
    if (headers_sent()) return;
    $n = cspNonce();
    header("Content-Security-Policy: default-src 'none'; script-src 'nonce-$n'; style-src 'nonce-$n'; style-src-attr 'unsafe-inline'; font-src https://cdn.jsdelivr.net; img-src 'self' data: blob:; media-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'self'");
}

function stijl(): string {
    return <<<'CSS'
@font-face{font-family:Kop;src:url(https://cdn.jsdelivr.net/npm/@fontsource-variable/bricolage-grotesque@5.3.0/files/bricolage-grotesque-latin-wght-normal.woff2) format("woff2");font-weight:200 800;font-display:swap}
@font-face{font-family:Broodtekst;src:url(https://cdn.jsdelivr.net/npm/@fontsource-variable/instrument-sans@5.3.0/files/instrument-sans-latin-wght-normal.woff2) format("woff2");font-weight:400 700;font-display:swap}
:root{color-scheme:dark;--bg:#0b0d1a;--vlak:#14172a;--veld:#0f1122;--rand:#262c48;--tekst:#eef0fa;--grijs:#9298b4;--accent:#6675ff;--zacht:#1b1f35;--rood:#ff7b86;--kop:Kop,system-ui,sans-serif}
:root[data-thema=licht]{color-scheme:light;--bg:#f6f7fc;--vlak:#fff;--veld:#fff;--rand:#dde0ee;--tekst:#12152a;--grijs:#5c6280;--zacht:#e9ebf8;--rood:#c4303f}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;min-height:100vh;background:var(--bg);color:var(--tekst);font:16px/1.6 Broodtekst,system-ui,sans-serif}
main,.balk{max-width:1120px;margin:auto;padding-inline:16px}
main{padding-bottom:40px}
main.breedte{padding-top:40px}
main.login{max-width:440px;padding-top:12vh;text-align:center}
.smal{max-width:736px;margin:auto}
.balk{display:flex;align-items:center;justify-content:space-between;gap:8px 16px;flex-wrap:wrap;padding-block:16px}
.merk{display:flex;align-items:center;gap:9px;font:700 1.2rem var(--kop);color:var(--tekst)}
.merk i{display:grid;place-items:center;width:28px;height:28px;border-radius:8px;background:var(--accent);color:#fff;font:700 1rem system-ui}
.rechts{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.tabs{display:flex;gap:4px;overflow-x:auto}
h1{font:800 clamp(2rem,6vw,3rem)/1.05 var(--kop);letter-spacing:-.03em;margin:0 0 12px;overflow-wrap:anywhere}
.held{text-align:center;padding:48px 0 36px}
.held h1{font-size:clamp(2.7rem,10vw,5rem);line-height:1;margin-bottom:20px}
.held h1 span{display:block}
.held p{max-width:36rem;margin:auto;color:var(--grijs);font-size:1.1rem}
h2{font:700 1.35rem var(--kop);margin:0 0 10px}
form+h2{margin-top:28px;padding-top:24px;border-top:1px solid var(--rand)}
.boventitel{margin:0 0 4px;color:var(--accent);font-weight:600;font-size:.85rem}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
label{display:block;color:var(--grijs);font-size:.85rem;margin-bottom:12px}
input,select,textarea,button{font:inherit;font-size:.95rem;color:var(--tekst);background:var(--veld);border:1px solid var(--rand);border-radius:10px;padding:10px 14px}
input,select,textarea{display:block;width:100%;margin-top:5px}
textarea{font:13px/1.55 ui-monospace,Consolas,monospace;resize:vertical}
input:focus,select:focus,textarea:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 3px #6675ff33}
button{cursor:pointer;background:transparent;transition:background .2s,border-color .2s,transform .1s}
button:hover{border-color:var(--accent)}
button:active{transform:scale(.98)}
button:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.hoofd{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600}
.hoofd:hover{filter:brightness(1.1)}
.breed{width:100%;margin-top:6px}
.gevaar{color:var(--rood)}
.tabs button,.filters button,.stil{border-color:transparent;color:var(--grijs);white-space:nowrap;padding:6px 11px}
.tabs button.actief,.filters button.actief{background:var(--zacht);color:var(--tekst)}
.rond{width:36px;height:36px;padding:0;border-radius:50%}
.paneel{background:var(--vlak);border:1px solid var(--rand);border-radius:24px;padding:24px;box-shadow:0 30px 70px #0004;text-align:left}
.paneel form button{margin:0 6px 6px 0}
details.blok{border-top:1px solid var(--rand);padding:4px 0}
details.blok:first-child{border-top:0}
details.blok>summary{cursor:pointer;font:700 1.1rem var(--kop);color:var(--tekst);border:0;background:none;padding:10px 0;display:list-item}
@media (max-width:640px){.tabs{order:3;width:100%;flex-wrap:wrap;justify-content:center;overflow:visible}}
details.blok>form{margin-bottom:8px}
details.blok h3{font:700 1rem var(--kop);margin:14px 0 6px}
section>details.paneel{margin-top:16px;padding:8px 24px}
.melding button{margin-left:10px;padding:4px 12px}
.paneel form .breed{margin:6px 0 0}
.twee{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0 12px}
.dropzone{position:relative;border:1px dashed #4f5ac4;border-radius:28px;padding:44px 20px 28px;text-align:center;margin-bottom:16px;background:radial-gradient(ellipse at 50% 115%,#6675ff38,transparent 65%),var(--vlak);box-shadow:0 30px 70px #0004;transition:border-color .2s,transform .2s}
.dropzone:hover,body.slepen .dropzone{border-color:var(--accent);transform:translateY(-2px)}
.dropzone input{position:absolute;inset:0;z-index:2;margin:0;height:100%;opacity:0;cursor:pointer}
.stapel{position:relative;width:52px;height:70px;margin:0 auto 20px}
.stapel::before,.stapel::after{content:"";position:absolute;inset:3px -9px 0;border-radius:10px;background:#6675ff1c;border:1px solid #6675ff2e;transform:rotate(9deg)}
.stapel::after{transform:rotate(-9deg)}
.stapel b{position:absolute;inset:0;z-index:1;display:grid;place-items:center;border-radius:10px;background:linear-gradient(160deg,#a3abff,#6070ff);color:#fff;font:700 1.8rem system-ui;box-shadow:0 12px 28px #6675ff80}
.dropzone strong{display:block;font:700 1.35rem var(--kop);overflow-wrap:anywhere}
.kies{display:inline-block;margin:12px 0 18px;padding:7px 18px;border-radius:10px;background:var(--accent);color:#fff;font-weight:600;font-size:.95rem}
.dropzone small{display:block;max-width:34rem;margin:auto}
.dropzone input:focus-visible~.kies{outline:2px solid var(--tekst);outline-offset:2px}
body.slepen{outline:3px dashed var(--accent);outline-offset:-12px}
.melding{max-width:736px;margin:16px auto;padding:10px 16px;border:1px solid var(--accent);border-radius:12px;background:#6675ff1a;overflow-wrap:anywhere;text-align:left}
.melding:empty{display:none}
progress{display:block;width:100%;max-width:736px;margin:0 auto 16px;accent-color:var(--accent)}
.archief{margin-top:48px;padding-top:44px;border-top:1px solid var(--rand)}
.cijfers{display:flex;flex-wrap:wrap;gap:4px 24px;margin:0 0 18px;color:var(--grijs)}
.cijfers b{color:var(--tekst)}
.werkbalk{display:flex;flex-wrap:wrap;gap:10px;justify-content:space-between;align-items:center;margin-bottom:16px}
.werkbalk input{max-width:340px;margin:0}
.filters{display:flex;gap:4px;overflow-x:auto;max-width:100%}
.lijst{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:12px;align-items:start}
.link{display:flex;gap:14px;align-items:flex-start;background:var(--vlak);border:1px solid var(--rand);border-radius:16px;padding:14px;transition:border-color .2s}
.link:hover{border-color:#4f5ac4}
.voorbeeld{flex:none;width:60px;height:60px;border-radius:12px;overflow:hidden;display:grid;place-items:center;background:var(--zacht);color:var(--accent);font:700 1.1rem system-ui}
.voorbeeld img{width:100%;height:100%;object-fit:cover}
.inhoud{flex:1;min-width:0;overflow-wrap:anywhere}
.inhoud p{margin:2px 0;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
small,.grijs{color:var(--grijs)}
.acties{display:flex;gap:8px;align-items:flex-start;flex-wrap:wrap;margin-top:8px}
.acties button,summary{padding:4px 12px;font-size:.85rem}
summary{cursor:pointer;list-style:none;border:1px solid var(--rand);border-radius:10px}
summary::-webkit-details-marker{display:none}
details[open]{flex-basis:100%}
details[open] summary{display:inline-block;margin-bottom:8px}
details form button{margin:6px 6px 0 0}
.link details input{margin:0 0 6px}
dialog{width:min(340px,92vw);border:1px solid var(--rand);border-radius:20px;padding:20px;background:var(--vlak);color:var(--tekst);text-align:center;overflow-wrap:anywhere}
dialog::backdrop{background:#000b}
#qrbeeld{background:#fff;border-radius:12px;overflow:hidden}
#qrbeeld svg{display:block;width:100%;height:auto}
.knop{display:inline-block;border:1px solid var(--rand);border-radius:10px;padding:10px 14px;font-size:.95rem;color:var(--tekst)}
.knop.hoofd{border-color:var(--accent);color:#fff}
a.knop:hover{text-decoration:none}
.albumkop{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:8px;padding-bottom:12px;margin-bottom:20px;border-bottom:1px solid var(--rand)}
.albumkop p{margin-bottom:4px}
.galerij{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(46%,240px),1fr));gap:12px}
.tegel{position:relative;aspect-ratio:4/3;border-radius:18px;overflow:hidden;background:var(--vlak);border:1px solid var(--rand);display:block;transition:transform .2s,border-color .2s}
.tegel:hover{transform:translateY(-3px);border-color:var(--accent);text-decoration:none}
.tegel img,.tegel video{width:100%;height:100%;object-fit:cover;display:block}
.tegel video{object-fit:contain;background:#000}
.tegel span{position:absolute;inset:auto 0 0;padding:22px 12px 8px;font-size:.82rem;color:#fff;background:linear-gradient(transparent,#000c);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tegel.bestand{display:grid;place-items:center}
.tegel.bestand b{font:800 1.6rem var(--kop);color:var(--accent)}
#kijker{width:min(1000px,96vw);max-height:96vh}
#groot{display:block;max-width:100%;max-height:72vh;margin:auto;border-radius:12px}
#kijker .knoppen{justify-content:center;margin:0}
.kies-item{appearance:none;width:20px!important;height:20px;margin:2px 0 0!important;padding:0!important;flex:none;border-radius:6px!important;background:var(--veld);border:1px solid var(--rand);cursor:pointer;display:grid!important;place-items:center}
.kies-item:hover{border-color:var(--accent)}
.kies-item:checked{background:var(--accent);border-color:var(--accent)}
.kies-item:checked::after{content:"✓";color:#fff;font:700 .8rem system-ui}
.link:has(.kies-item:checked){border-color:var(--accent)}
.paginakop{font-size:clamp(1.6rem,5vw,2.2rem);text-align:center;padding:20px 0 6px}
.paneel .meer,.smal .meer{margin:4px 0 12px}
.meer>summary{display:inline-block;border:0;padding:4px 0;color:var(--grijs)}
.meer>summary::before{content:"+ "}
.meer[open]>summary::before{content:"− "}
.meer[open]>summary{display:block;margin-bottom:10px}
.titel{display:block;font-weight:600;color:var(--tekst);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.inhoud .code{color:var(--accent)}
.bulk{position:sticky;top:8px;z-index:5;display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 14px;margin-bottom:12px;background:var(--vlak);border:1px solid var(--accent);border-radius:14px}
.bulk select,.bulk input{width:auto;margin:0}
.grafiek{display:flex;gap:4px;align-items:flex-end;height:150px;margin:12px 0 24px}
.grafiek div{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%;font-size:.7rem;color:var(--grijs);min-width:0}
.grafiek i{width:100%;min-height:2px;border-radius:5px 5px 0 0;background:linear-gradient(#a3abff,#6070ff)}
.balkje{height:10px;border-radius:99px;background:var(--zacht);overflow:hidden}
.balkje i{display:block;height:100%;min-width:6px;border-radius:99px;background:linear-gradient(90deg,#6070ff,#a3abff)}
.balkje.vol i{background:var(--rood)}
#codevenster{width:min(900px,96vw);text-align:left}
.voorbeeldkaart{display:flex;gap:12px;align-items:center;border:1px solid var(--rand);border-left:4px solid var(--accent);border-radius:10px;background:var(--veld);padding:10px;margin:8px 0;max-width:460px}
.voorbeeldkaart img{width:64px;height:64px;object-fit:cover;border-radius:8px;flex:none;background:var(--zacht)}
.voorbeeldkaart b{display:block;overflow-wrap:anywhere}
.voorbeeldkaart span{display:block;color:var(--grijs);font-size:.85rem;overflow-wrap:anywhere}
.inalbum{list-style:none;padding:0;margin:8px 0}
.inalbum li{display:flex;justify-content:space-between;gap:8px;align-items:center;font-size:.85rem}
.leeg{text-align:center;color:var(--grijs);padding:30px}
footer{display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;margin-top:48px;padding-top:28px;border-top:1px solid var(--rand);color:var(--grijs);font-size:.9rem}
footer b{display:block;color:var(--tekst);font-family:var(--kop)}
.raster{columns:3 240px;column-gap:12px;margin-top:24px}
.raster>*{display:block;width:100%;margin-bottom:12px;border-radius:16px;break-inside:avoid}
.raster>a:not(:has(img)){padding:20px;border:1px solid var(--rand);background:var(--vlak);overflow-wrap:anywhere}
.raster img{display:block;width:100%;border-radius:16px}
pre{border:1px solid var(--rand);border-radius:16px;overflow:auto;background:#0d1117;padding:4px}
pre code{font:13px/1.6 ui-monospace,Consolas,monospace;tab-size:4}
.knoppen{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:18px 0}
@media(max-width:560px){.balk .tabs{order:3;width:100%}.paneel{padding:18px}.werkbalk input{max-width:none}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
CSS;
}
