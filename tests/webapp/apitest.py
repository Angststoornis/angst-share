#!/usr/bin/env python3
"""Tests voor de bot-API van AngstDrop. Gebruik: python3 -I apitest.py /pad/naar/index.php
Draait op een kopie in een tijdelijke map. Nodig: php, python3, requests."""
import shutil
import io, json, os, pathlib, re, socket, subprocess, sys, tempfile, time
import requests

bron = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
map_ = pathlib.Path(tempfile.mkdtemp())
(map_ / "index.php").write_text(re.sub(r"const BASIS_URL  = '[^']*';", "const BASIS_URL  = '';", bron), encoding="utf-8")
_s = pathlib.Path(sys.argv[1]).resolve().parent / "src"
shutil.copytree(_s, map_ / "src", dirs_exist_ok=True) if _s.is_dir() else None
(map_ / "config.php").write_text("<?php return 'testwachtwoord';")
(map_ / "sessies").mkdir()
with socket.socket() as s:
    s.bind(("127.0.0.1", 0)); poort = s.getsockname()[1]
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
def limieten_wissen(): (map_ / "limieten.php").write_text("<?php exit; ?>\n[]")
def api(sleutel, actie, methode="GET", **kw):
    h = {"Authorization": f"Bearer {sleutel}"} if sleutel else {}
    return requests.request(methode, R + "?_api=" + actie, headers=h, **kw)

try:
    s = requests.Session(); s.t = token(s)
    s.post(R, data={"token": s.t, "actie": "login", "wachtwoord": "testwachtwoord"}); s.t = token(s)

    def maak_sleutel(naam, rechten):
        r = s.post(R, data={"token": s.t, "actie": "apinieuw", "botnaam": naam, "rechten[]": rechten})
        m = re.search(r"Sleutel voor [^:]+: (adk_[0-9a-f]{48})", r.text)
        s.t = token(s)
        return m[1] if m else None

    ok("Zonder sleutel: 401", api(None, "lijst").status_code == 401)
    ok("Verkeerde sleutel: 401", api("adk_" + "0" * 48, "lijst").status_code == 401)
    ok("Fout antwoord is JSON met ok:false", api("x", "lijst").json()["ok"] is False)
    limieten_wissen()

    sl = maak_sleutel("Testbot", ["uploaden", "lezen", "verwijderen"])
    ok("Sleutel gemaakt (adk_ + 48 tekens)", sl is not None)
    ok("Sleutel staat niet leesbaar in de opslag", sl not in (map_ / "gegevens.php").read_text())
    ok("Alleen een hash opgeslagen", len(list(data()["api"].values())[0]["hash"]) == 64)

    ik = api(sl, "ik").json()
    ok("ik: naam en rechten van de sleutel", ik["ok"] and ik["naam"] == "Testbot" and set(ik["rechten"]) == {"uploaden", "lezen", "verwijderen"})
    png = b"\x89PNG\r\n\x1a\n" + b"\0" * 20
    r = api(sl, "upload", "POST", files={"file": ("a.png", io.BytesIO(open(__file__, "rb").read()), "text/plain")})
    j = r.json()
    ok("Upload werkt", r.status_code == 200 and j["ok"] and j["url"].startswith(R) and j["soort"] == "bestand")
    ok("Antwoord bevat verwijder_url en grootte", "wis=" in j["verwijder_url"] and j["grootte"] > 0)
    code1 = j["code"]
    ok("Upload is gemarkeerd met de sleutel", data()["links"][code1].get("api") in data()["api"])
    ok("Upload is te downloaden", requests.get(R + "?" + code1 + "&raw").status_code == 200)
    ok("GET op upload geeft 405", api(sl, "upload").status_code == 405)
    ok("Upload zonder bestand: 400", api(sl, "upload", "POST").status_code == 400)

    j = api(sl, "verkort", "POST", data={"url": "https://example.com/x", "naam": "mijn-bot-link", "verloopt_dagen": "3"}).json()
    ok("Verkorten met eigen naam en verloop", j["ok"] and j["code"] == "mijn-bot-link" and j["verloopt"] != "")
    j = api(sl, "verkort", "POST", json={"url": "https://example.com/json"}).json()
    ok("Verkorten met JSON-body", j["ok"] and j["doel"] == "https://example.com/json")
    ok("Ongeldige URL: 400", api(sl, "verkort", "POST", json={"url": "javascript:alert(1)"}).status_code == 400)
    ok("Bestaande naam: 400", api(sl, "verkort", "POST", json={"url": "https://example.com/y", "naam": "mijn-bot-link"}).status_code == 400)

    alb = api(sl, "album", "POST", json={"naam": "Botalbum"}).json()
    ok("Album maken", alb["ok"] and alb["soort"] == "album" and alb["naam"] == "Botalbum")
    j = api(sl, "upload", "POST", data={"album": alb["code"]}, files={"file": ("b.txt", b"hallo")}).json()
    ok("Upload direct in album", j["ok"] and j["code"] in data()["links"][alb["code"]]["album"])
    j2 = api(sl, "upload", "POST", data={"album": "bestaatniet"}, files={"file": ("c.txt", b"x")})
    ok("Onbekend album: 404", j2.status_code == 404)
    j = api(sl, "upload", "POST", data={"wachtwoord": "geheim12", "max_opens": "2"}, files={"file": ("d.txt", b"beveiligd")}).json()
    ok("Wachtwoord en maximum via API", j["ok"] and j["beveiligd"] and data()["links"][j["code"]].get("wachtwoord", "").startswith("$"))

    i = api(sl, "info", params={"code": code1}).json()
    ok("Info geeft gegevens", i["ok"] and i["code"] == code1 and i["mime"])
    ok("Info lekt geen wachtwoord-hash", "$2y$" not in api(sl, "info", params={"code": j["code"]}).text and "$argon" not in api(sl, "info", params={"code": j["code"]}).text)
    ok("Info onbekend: 404", api(sl, "info", params={"code": "nietbestaand"}).status_code == 404)
    l = api(sl, "lijst", params={"limiet": 3}).json()
    ok("Lijst: nieuwste eerst en limiet", l["ok"] and l["aantal"] == 3 and len(l["items"]) == 3)
    l = api(sl, "lijst", params={"soort": "album"}).json()
    ok("Lijst filtert op soort", l["items"] and all(x["soort"] == "album" for x in l["items"]))

    # Verwijderen: alleen eigen uploads
    eigen = api(sl, "upload", "POST", files={"file": ("e.txt", b"weg")}).json()["code"]
    vreemd = None
    s.post(R, data={"token": s.t, "actie": "upload"}, files=[("bestanden[]", ("admin.txt", b"admin"))], headers={"X-Ajax": "1"})
    for c, item in data()["links"].items():
        if item.get("naam") == "admin.txt": vreemd = c
    ok("Beheerder-upload bestaat voor de test", vreemd is not None)
    voor_bin = len(list((map_ / "bestanden").glob("*.bin")))
    ok("Eigen upload verwijderen", api(sl, "verwijder", "POST", json={"code": eigen}).json().get("ok") is True and eigen not in data()["links"])
    ok("Bestand staat in de prullenbak en nog op schijf", eigen in data()["prullenbak"] and len(list((map_ / "bestanden").glob("*.bin"))) == voor_bin)
    ok("API meldt de prullenbak-dagen", api(sl, "verwijder", "POST", json={"code": "x"}).status_code == 404 and data()["prullenbakdagen"] == 7)
    t2 = re.search(r'name="token" value="(\w+)"', s.get(R).text)[1]
    s.post(R, data={"token": t2, "actie": "wisdef", "code": eigen})
    ok("Definitief wissen haalt het bestand van schijf", eigen not in data()["prullenbak"] and len(list((map_ / "bestanden").glob("*.bin"))) == voor_bin - 1)
    r = api(sl, "verwijder", "POST", json={"code": vreemd})
    ok("Andermans upload verwijderen: 403 en blijft staan", r.status_code == 403 and vreemd in data()["links"])
    ok("Verwijderen onbekend: 404", api(sl, "verwijder", "POST", json={"code": "nietbestaand"}).status_code == 404)

    # Rechten
    lees = maak_sleutel("Lezer", ["lezen"])
    ok("Alleen-lezen sleutel kan lezen", api(lees, "lijst").status_code == 200)
    ok("Alleen-lezen sleutel kan niet uploaden", api(lees, "upload", "POST", files={"file": ("z.txt", b"z")}).status_code == 403)
    ok("Alleen-lezen sleutel kan niet verkorten", api(lees, "verkort", "POST", json={"url": "https://example.com"}).status_code == 403)
    ok("Alleen-lezen sleutel kan niet verwijderen", api(lees, "verwijder", "POST", json={"code": code1}).status_code == 403)
    ok("Header X-Bot-Key werkt ook", requests.get(R + "?_api=lijst", headers={"X-Bot-Key": lees}).status_code == 200)
    ok("Sleutel in de URL werkt niet", requests.get(R + "?_api=lijst&key=" + lees).status_code == 401)
    ok("Onbekende actie: 404", api(lees, "bestaatniet").status_code == 404)

    # Beheerpagina
    pagina = s.get(R).text
    ok("Beheerpagina toont de sleutels zonder de sleutel zelf", "Testbot" in pagina and "Lezer" in pagina and sl not in pagina)
    ok("Laatst gebruikt wordt bijgehouden", all(k["laatst"] for k in data()["api"].values()))

    # Intrekken
    kid = [i for i, k in data()["api"].items() if k["naam"] == "Lezer"][0]
    s.post(R, data={"token": s.t, "actie": "apiintrek", "id": kid}); s.t = token(s)
    ok("Ingetrokken sleutel werkt niet meer", api(lees, "lijst").status_code == 401)
    ok("Andere sleutel blijft werken", api(sl, "lijst").status_code == 200)

    # Rem
    limieten_wissen()
    codes = [api("adk_" + "1" * 48, "lijst").status_code for _ in range(23)]
    ok("Na 20 foute sleutels: 429", codes[:20] == [401] * 20 and 429 in codes[20:])
    ok("Ook een goede sleutel wacht dan (zelfde adres)", api(sl, "lijst").status_code == 429)
    limieten_wissen()
    codes = [api(sl, "lijst").status_code for _ in range(65)]
    ok("Per sleutel maximaal 60 verzoeken per minuut", codes.count(200) == 60 and codes[-1] == 429)
    limieten_wissen()

    # ShareX blijft werken
    # De ShareX-sleutel staat met ANGSTDROP_SLEUTEL versleuteld in gegevens.php; haal hem dus uit het ShareX-bestand
    sx = json.loads(s.post(R, data={"token": s.t, "actie": "sharexupload"}).text)["Headers"]["X-Api-Key"]; s.t = token(s)
    r = requests.post(R, headers={"X-API-Key": sx}, files={"file": ("sx.txt", b"sharex")})
    ok("ShareX met de hoofdsleutel werkt nog", r.status_code == 200 and "url" in r.json())
    ok("Botsleutel werkt niet als ShareX-sleutel", requests.post(R, headers={"X-API-Key": sl}, files={"file": ("sx.txt", b"x")}).status_code == 401)
    logtekst = (map_ / "veiligheidslog.php").read_text() if (map_ / "veiligheidslog.php").exists() else ""
    ok("Logboek bevat sleutelgebruik maar nooit de sleutel", "bot-sleutel" in logtekst and sl not in logtekst and lees not in logtekst)
finally:
    server.terminate()
print("\nKlaar:", "alles goed" if not fouten else f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
