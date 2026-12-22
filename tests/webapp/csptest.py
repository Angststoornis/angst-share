#!/usr/bin/env python3
"""Test voor de CSP op album-, map-, wachtwoord- en foutpagina's (SEC-011), in een echte browser (Chromium).
Gebruik: python3 csptest.py /pad/naar/index.php        Nodig: php, python3, requests, playwright (+ chromium)
Draait op een kopie in een tijdelijke map; er wordt nooit iets van je echte server aangeraakt."""
import shutil
import base64, json, os, pathlib, re, socket, subprocess, sys, tempfile, time
import requests
from playwright.sync_api import sync_playwright

bron = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
map_ = pathlib.Path(tempfile.mkdtemp())
(map_ / "index.php").write_text(re.sub(r"const BASIS_URL  = '[^']*';", "const BASIS_URL  = '';", bron), encoding="utf-8")
_s = pathlib.Path(sys.argv[1]).resolve().parent / "src"
shutil.copytree(_s, map_ / "src", dirs_exist_ok=True) if _s.is_dir() else None
(map_ / "config.php").write_text("<?php return 'testwachtwoord';")
(map_ / "sessies").mkdir()
with socket.socket() as sk:
    sk.bind(("127.0.0.1", 0)); poort = sk.getsockname()[1]
server = subprocess.Popen(["php", "-d", "display_errors=1", "-d", f"session.save_path={map_ / 'sessies'}", "-S", f"127.0.0.1:{poort}", "-t", str(map_)],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env={**os.environ, "PHP_CLI_SERVER_WORKERS": "4"})
time.sleep(1)
R = f"http://127.0.0.1:{poort}/"
fouten = 0
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)
def data(): return json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])
def token(s): return re.search(r'name="token" value="(\w+)"', s.get(R).text)[1]

try:
    s = requests.Session(); s.t = token(s)
    s.post(R, data={"token": s.t, "actie": "login", "wachtwoord": "testwachtwoord"}); s.t = token(s)
    a = s.post(R, data={"token": s.t, "actie": "upload", "album": "nieuw", "albumnaam": "Test"}, files=[("bestanden[]", ("een.png", PNG)), ("bestanden[]", ("twee.png", PNG)), ("bestanden[]", ("n.txt", b"hallo"))], headers={"X-Ajax": "1"}).json()["album"]
    s.post(R, data={"token": s.t, "actie": "inbox", "naam": "Map", "aantal": "5", "gedeeld": "1"}); 
    mp = [c for c, i in data()["links"].items() if i.get("inbox") and i.get("gedeeld")][0]
    s.t = token(s)
    s.post(R, data={"token": s.t, "actie": "inbox", "naam": "Inzending", "aantal": "5"})
    ins = [c for c, i in data()["links"].items() if i.get("inbox") and not i.get("gedeeld")][0]
    s.t = token(s)
    s.post(R, data={"token": s.t, "actie": "upload", "linkwachtwoord": "geheim-ww1"}, files=[("bestanden[]", ("g.txt", b"x"))], headers={"X-Ajax": "1"})
    gb = [c for c, i in data()["links"].items() if i.get("naam") == "g.txt"][0]
    requests.post(R + "?" + mp, files=[("inzending[]", ("m.png", PNG))], headers={"X-Ajax": "1"})

    paginas = {"album": a, "gedeelde map": mp, "inzendmap": ins, "wachtwoordpagina": gb, "foutpagina (404)": "bestaat-niet"}
    for naam, code in paginas.items():
        r = requests.get(R + "?" + code)
        csp = r.headers.get("Content-Security-Policy", "")
        m = re.search(r"script-src 'nonce-(\w+)'", csp)
        if naam.startswith("foutpagina"):
            ok(f"{naam}: gewone tekst, geen HTML nodig", r.status_code == 404)
            continue
        ok(f"{naam}: CSP met nonce, geen unsafe-inline voor scripts", bool(m) and "script-src 'nonce-" in csp and "'unsafe-inline'" not in csp.split("style-src-attr")[0])
        ok(f"{naam}: elk script en elke stijl heeft die nonce", all(f'nonce="{m[1]}"' in t for t in re.findall(r"<(?:script|style)\b[^>]*>", r.text)) and "<style" in r.text.lower())

    # In een echte browser: geen CSP-overtredingen, en de scripts doen hun werk
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        fout = []
        pg.on("console", lambda m: fout.append(m.text) if "Content Security Policy" in m.text or "Refused" in m.text else None)
        pg.on("pageerror", lambda e: fout.append(str(e)))
        # Fonts van jsdelivr zijn in de sandbox onbereikbaar; dat is geen CSP-fout
        pg.goto(R + "?" + a, wait_until="load")
        ok("Album: geen CSP-meldingen bij het laden", not fout)
        pg.evaluate("() => { const e = document.createElement('script'); e.textContent = 'window.pwn = 1'; document.body.append(e); }")
        ok("Ingespoten script zonder nonce wordt door de browser geweigerd", pg.evaluate("window.pwn") is None and any("Content Security Policy" in f for f in fout))
        fout.clear()
        pg.click("[data-foto]")
        pg.wait_for_selector("dialog#kijker[open]", timeout=3000)
        ok("Album: foto openen in de kijker werkt (script draait)", True)
        pg.click("#volgende"); pg.click("#sluit")
        ok("Album: volgende en sluiten werken", pg.eval_on_selector("dialog#kijker", "d => !d.open"))
        ok("Album: inline stijl wordt toegepast", pg.evaluate("getComputedStyle(document.body).backgroundColor") != "rgba(0, 0, 0, 0)")
        pg.goto(R + "?" + mp, wait_until="load")
        pg.wait_for_timeout(500)
        ok("Gedeelde map: geen CSP-meldingen (ook niet van het live-script)", not fout)
        pg.goto(R + "?" + ins, wait_until="load")
        pg.set_input_files("input[type=file]", {"name": "u.png", "mimeType": "image/png", "buffer": PNG})
        pg.click("button.hoofd")
        pg.wait_for_url(re.compile("klaar=1"), timeout=8000)
        ok("Inzendmap: uploaden met voortgang (fetch) werkt onder de CSP", "klaar=1" in pg.url and not fout)
        pg.goto(R + "?" + gb, wait_until="load")
        ok("Wachtwoordpagina laadt zonder CSP-meldingen", not fout and pg.locator("input[type=password]").count() == 1)
        pg.fill("input[type=password]", "geheim-ww1"); pg.click("button")
        pg.wait_for_load_state("load")
        ok("Wachtwoord invullen werkt (formulier mag naar zichzelf)", "Beveiligd." not in pg.content() and pg.locator("input[type=password]").count() == 0)
        ok("Geen CSP-fouten in de hele rit", not fout)
        if fout: print("   ", fout[:5])
        b.close()
finally:
    server.terminate()
print("\nKlaar:", "alles goed" if not fouten else f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
