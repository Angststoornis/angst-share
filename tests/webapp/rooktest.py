#!/usr/bin/env python3
"""Rooktest voor AngstDrop. Gebruik: python3 rooktest.py /pad/naar/index.php
Draait op een kopie in een tijdelijke map; je echte gegevens blijven ongemoeid.
Nodig: php (8.1+), python3 en het pakket requests."""
import shutil
import json, re, subprocess, sys, tempfile, time, pathlib, socket
import requests

bron = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
map_ = pathlib.Path(tempfile.mkdtemp())
(map_ / "index.php").write_text(re.sub(r"const BASIS_URL  = '[^']*';", "const BASIS_URL  = '';", bron), encoding="utf-8")
_s = pathlib.Path(sys.argv[1]).resolve().parent / "src"
shutil.copytree(_s, map_ / "src", dirs_exist_ok=True) if _s.is_dir() else None
(map_ / "config.php").write_text("<?php return 'testwachtwoord';")
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    poort = s.getsockname()[1]
server = subprocess.Popen(["php", "-S", f"127.0.0.1:{poort}", "-t", str(map_)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
B = f"http://127.0.0.1:{poort}/index.php"
fouten = 0

def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat)

def gegevens():
    return json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])["links"]

def nieuwste(**eis):
    return [c for c, i in gegevens().items() if all(i.get(k) == v for k, v in eis.items())][-1]

try:
    ik = requests.Session()
    token = lambda: re.search(r'name="token" value="(\w+)"', ik.get(B).text)[1]
    ik.post(B, data={"token": token(), "actie": "login", "wachtwoord": "testwachtwoord"})
    t = token()
    doe = lambda files=None, **velden: ik.post(B, data={"token": t, **velden}, files=files, headers={"X-Ajax": "1"})

    ok("niet ingelogd kan niets wijzigen", requests.post(B, data={"actie": "verwijder"}).status_code == 403)
    doe(actie="maak", doel="https://example.com", code="kort")
    r = requests.get(B + "?kort", allow_redirects=False)
    ok("korte link stuurt door", r.status_code == 302 and r.headers["Location"] == "https://example.com")
    album = doe(files={"bestanden[]": ("a.txt", b"geheim")}, actie="upload", album="nieuw", linkwachtwoord="abc12345").json()["album"]
    item = gegevens()[album]["album"][0]
    ok("albumwachtwoord geldt ook voor los bestand", requests.get(B + "?" + item).status_code == 401)
    doe(actie="inbox", naam="Map", aantal="5", verloopt="2099-01-01", gedeeld="1")
    m = nieuwste(naam="Map")
    r = requests.post(B + "?" + m, files={"inzending[]": ("b.txt", b"x")}, headers={"X-Ajax": "1"})
    ok("uploaden in gedeelde map", r.json().get("gelukt") == 1)
    doe(actie="beveilig", code=m, max="1")
    ok("maximum op gedeelde map", [requests.get(B + "?" + m).status_code for _ in range(2)] == [200, 410])
    doe(actie="inbox", naam="Weg", aantal="5", verloopt="2099-01-01", gedeeld="1", wisbestanden="1")
    w = nieuwste(naam="Weg")
    requests.post(B + "?" + w, files={"inzending[]": ("c.txt", b"y")}, headers={"X-Ajax": "1"})
    bestand = nieuwste(map=w)
    pad = map_ / "bestanden" / gegevens()[bestand]["bestand"]
    data = json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])
    data["links"][w]["verloopt"] = "2000-01-01"
    (map_ / "gegevens.php").write_text("<?php exit; ?>\n" + json.dumps(data))
    (map_ / "gegevens.php.opgeruimd").unlink(missing_ok=True)
    requests.get(B + "?kort", allow_redirects=False)
    ok("verlopen map met wisoptie ruimt bestanden op", bestand not in gegevens() and not pad.exists())
    ok("bestanden van andere mappen blijven", any(i.get("map") == m for i in gegevens().values()))
    ok("beveiligingsheaders", requests.get(B).headers.get("X-Frame-Options") == "SAMEORIGIN")
    def probeer(adres):
        s = requests.Session()
        tk = re.search(r'name="token" value="(\w+)"', s.get(B, headers={"CF-Connecting-IP": adres}).text)[1]
        return s.post(B, data={"token": tk, "actie": "login", "wachtwoord": "fout"}, headers={"CF-Connecting-IP": adres}).text
    # Na 50 foute pogingen samen krijgt elk adres nog maar één poging
    for n in range(50):
        probeer(f"203.0.113.{n}")
    probeer("198.51.100.1")
    ok("loginlimiet niet te omzeilen met nep-IP", "Te veel pogingen" in probeer("198.51.100.1"))
finally:
    server.terminate()
print(f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
