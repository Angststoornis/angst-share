#!/usr/bin/env python3
"""Tests voor: minimale lengte linkwachtwoord (SEC-020), HSTS (SEC-011) en de verwijderlink (SEC-017).
Gebruik: python3 stap1test.py /pad/naar/index.php
Draait op een kopie in een tijdelijke map; er wordt nooit iets van je echte server aangeraakt. Nodig: php, python3, requests."""
import shutil
import json, os, pathlib, re, socket, subprocess, sys, tempfile, time
import requests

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
def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)
def data(): return json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])
def token(s): return re.search(r'name="token" value="(\w+)"', s.get(R).text)[1]
def melding(r):
    m = re.search(r'class="melding"[^>]*>(.*?)</', r.text, re.S)
    return re.sub(r"<[^>]+>", "", m[1]).strip() if m else ""

try:
    s = requests.Session(); s.t = token(s)
    s.post(R, data={"token": s.t, "actie": "login", "wachtwoord": "testwachtwoord"}); s.t = token(s)

    # ---------- HSTS ----------
    ok("Geen HSTS over gewone HTTP", "Strict-Transport-Security" not in requests.get(R).headers)
    h = requests.get(R, headers={"X-Forwarded-Proto": "https"}).headers
    ok("HSTS achter HTTPS (proxy)", "max-age=15552000" in h.get("Strict-Transport-Security", "") and "preload" not in h["Strict-Transport-Security"])
    ok("HSTS ook op een bestandslink", "Strict-Transport-Security" in requests.get(R + "?nietbestaand", headers={"X-Forwarded-Proto": "https"}).headers)

    # ---------- Linkwachtwoord: minimaal 8 tekens ----------
    n0 = len(data()["links"])
    r = s.post(R, data={"token": s.t, "actie": "maak", "doel": "https://example.com/kort", "linkwachtwoord": "abc1234"})
    ok("Wachtwoord van 7 tekens wordt geweigerd met uitleg", "minimaal 8" in melding(r))
    ok("…en er is niets aangemaakt", len(data()["links"]) == n0)
    s.t = token(s)
    r = s.post(R, data={"token": s.t, "actie": "maak", "doel": "https://example.com/lang", "linkwachtwoord": "abc12345"})
    nieuw = [c for c, i in data()["links"].items() if i["doel"].endswith("/lang")]
    ok("Wachtwoord van 8 tekens werkt", nieuw and data()["links"][nieuw[0]]["wachtwoord"].startswith("$"))
    s.t = token(s)
    r = s.post(R, data={"token": s.t, "actie": "maak", "doel": "https://example.com/zonder", "linkwachtwoord": ""})
    ok("Zonder wachtwoord kan nog steeds", any(i["doel"].endswith("/zonder") for i in data()["links"].values()))
    s.t = token(s)
    r = s.post(R, data={"token": s.t, "actie": "beveilig", "code": nieuw[0], "linkwachtwoord": "kort"})
    ok("Wachtwoord later wijzigen naar kort wordt geweigerd", "minimaal 8" in melding(r))
    ok("…en het oude wachtwoord blijft staan", data()["links"][nieuw[0]]["wachtwoord"].startswith("$"))
    s.t = token(s)
    r = s.post(R, data={"token": s.t, "actie": "upload", "linkwachtwoord": "kort1"}, files=[("bestanden[]", ("kort.txt", b"x"))], headers={"X-Ajax": "1"})
    ok("Upload met kort wachtwoord wordt niet opgeslagen", not any(i.get("naam") == "kort.txt" for i in data()["links"].values()))
    s.t = token(s)

    # API
    r = s.post(R, data={"token": s.t, "actie": "apinieuw", "botnaam": "t", "rechten[]": ["uploaden", "lezen", "verwijderen"]})
    sl = re.search(r"(adk_[0-9a-f]{48})", r.text)[1]
    H = {"Authorization": "Bearer " + sl}
    r = requests.post(R + "?_api=upload", headers=H, data={"wachtwoord": "kort"}, files={"file": ("api.txt", b"x")})
    ok("API: kort wachtwoord geeft 400 met uitleg", r.status_code == 400 and "minimaal 8" in r.text)
    ok("API: er is niets opgeslagen", not any(i.get("naam") == "api.txt" for i in data()["links"].values()))
    r = requests.post(R + "?_api=verkort", headers=H, data={"url": "https://example.com/api", "wachtwoord": "kort"})
    ok("API verkort: kort wachtwoord geeft 400", r.status_code == 400)
    r = requests.post(R + "?_api=upload", headers=H, data={"wachtwoord": "langgenoeg"}, files={"file": ("api2.txt", b"x")})
    ok("API: wachtwoord van 10 tekens werkt", r.status_code == 200 and r.json()["beveiligd"])

    # ---------- Verwijderlink ----------
    r = requests.post(R + "?_api=upload", headers=H, files={"file": ("wis.txt", b"weg")})
    u = r.json()["verwijder_url"]
    code = r.json()["code"]
    u = R + u.split("/", 3)[3]
    g = requests.get(u)
    ok("Verwijderlink toont alleen een bevestiging", g.status_code == 200 and "Verwijderen?" in g.text and code in data()["links"])
    ok("…zonder referrer, cache of indexering", g.headers.get("Referrer-Policy") == "no-referrer" and "no-store" in g.headers.get("Cache-Control", "") and "noindex" in g.headers.get("X-Robots-Tag", ""))
    ok("Verkeerde sleutel geeft 404", requests.get(u[:-4] + "0000").status_code == 404)
    ok("Bevestigen verwijdert (naar de prullenbak)", requests.post(u).status_code == 200 and code not in data()["links"])
    ok("Tweede keer: niet meer gevonden", requests.get(u).status_code == 404)
finally:
    server.terminate()
print("\nKlaar:", "alles goed" if not fouten else f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
