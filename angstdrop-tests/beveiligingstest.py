#!/usr/bin/env python3
"""Beveiligingstests voor AngstDrop. Gebruik: python3 -I beveiligingstest.py /pad/naar/index.php
Draait op een kopie in een tijdelijke map; je echte gegevens blijven ongemoeid.
Nodig: php (8.1+), python3 en het pakket requests. Duurt ongeveer een minuut."""
import shutil
import base64, hashlib, hmac, json, os, pathlib, re, socket, struct, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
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
(map_ / "sessies").mkdir()
server = subprocess.Popen(["php", "-d", "display_errors=1", "-d", f"session.save_path={map_ / 'sessies'}", "-S", f"127.0.0.1:{poort}", "-t", str(map_)],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "PHP_CLI_SERVER_WORKERS": "8", "ANGSTDROP_PROXY": os.environ.get("TEST_PROXY", "")}, start_new_session=True)
time.sleep(1)
R = f"http://127.0.0.1:{poort}/"
B = R + "index.php"
fouten = 0

def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)

def data():
    return json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])

def bewaar(d):
    (map_ / "gegevens.php").write_text("<?php exit; ?>\n" + json.dumps(d))

def wis_limieten():
    (map_ / "limieten.php").write_text("<?php exit; ?>\n[]")

def token(s, h=None):
    return re.search(r'name="token" value="(\w+)"', s.get(B, headers=h).text)[1]

def login(wachtwoord="testwachtwoord", code="", h=None):
    s = requests.Session()
    s.t = token(s, h)
    s.antwoord = s.post(B, data={"token": s.t, "actie": "login", "wachtwoord": wachtwoord, "totp": code}, headers=h)
    s.binnen = "Welkom terug" not in s.get(B, headers=h).text
    if s.binnen:
        s.t = token(s, h)
    return s

def doe(s, actie, files=None, **velden):
    return s.post(B, data={"token": s.t, "actie": actie, **velden}, files=files, headers={"X-Ajax": "1"}, allow_redirects=False)

def maak(s, actie, files=None, **velden):
    voor = set(data()["links"])
    doe(s, actie, files, **velden)
    return [c for c in data()["links"] if c not in voor]

def upload(s, naam, inhoud, **velden):
    return maak(s, "upload", [("bestanden[]", (naam, inhoud))], **velden)[0]

def haal(q, s=requests, **kw):
    return s.get(R + "?" + q, allow_redirects=False, **kw)

def stuur(map_code, naam, inhoud):
    voor = set(data()["links"])
    r = requests.post(R + "?" + map_code, files=[("inzending[]", (naam, inhoud))], headers={"X-Ajax": "1"})
    nieuw = [c for c in data()["links"] if c not in voor]
    return r, (nieuw[0] if nieuw else None)

def totp(geheim, verschuif=0):
    sleutel = base64.b32decode(geheim)
    h = hmac.new(sleutel, struct.pack(">Q", int(time.time()) // 30 + verschuif), hashlib.sha1).digest()
    p = h[19] & 15
    return "%06d" % ((struct.unpack(">I", h[p:p + 4])[0] & 0x7FFFFFFF) % 1000000)

try:
    ik = login()
    config = (map_ / "config.php").read_text()
    ok("004 wachtwoord wordt gehasht in config.php", "testwachtwoord" not in config and "$argon2id$" in config)
    ok("004 ingelogd na het hashen", ik.binnen)
    ok("004 inloggen met hetzelfde wachtwoord blijft werken", login().binnen)
    ok("004 de hash zelf is geen wachtwoord", not login(re.search(r"return '([^']+)'", config)[1]).binnen)
    wis_limieten()
    ik = login()

    # 001
    m = maak(ik, "inbox", naam="Map", aantal="9", gedeeld="1", verloopt="2099-01-01")[0]
    _, f = stuur(m, "a.txt", b"mapgeheim")
    ok("001 bestand in open map bereikbaar", haal(f + "&raw").status_code == 200)
    d = data(); d["links"][m]["verloopt"] = "2000-01-01"; bewaar(d)
    ok("001 na verlopen niet meer openbaar", haal(f + "&raw").status_code == 410)
    ok("001 ook niet voor preview-bots", haal(f, headers={"User-Agent": "Discordbot"}).status_code == 410)
    ok("001 jij houdt toegang", haal(f + "&raw", ik).status_code == 200)
    doe(ik, "openbaar", code=f)
    ok("001 weer openbaar maken werkt", haal(f + "&raw").status_code == 200)
    m2 = maak(ik, "inbox", naam="Weg", aantal="9", gedeeld="1", verloopt="2099-01-01")[0]
    _, f2 = stuur(m2, "b.txt", b"x")
    doe(ik, "verwijder", code=m2)
    ok("001 verwijderde map sluit ook de bestanden", haal(f2 + "&raw").status_code == 410)
    doe(ik, "bulkalbum", **{"codes[]": f2, "album": "nieuw"})
    ok("001 zelf in een album zetten deelt het weer", haal(f2 + "&raw").status_code == 200)

    # 007
    nieuw = maak(ik, "upload", [("bestanden[]", ("al.txt", b"albumgeheim"))], album="nieuw", linkwachtwoord="albumww12")
    album = [c for c in nieuw if "album" in data()["links"][c]][0]
    item = [c for c in nieuw if c != album][0]
    doe(ik, "uitalbum", code=album, item=item)
    ok("007 uit beveiligd album blijft beschermd", haal(item + "&raw").status_code == 401)

    # 005
    kort = maak(ik, "maak", doel="https://example.com/a")[0]
    ok("005 nieuwe codes: link 10, bestand 16, album 17", (len(kort), len(item), len(album)) == (10, 16, 17))
    d = data(); d["links"]["abc123"] = {"doel": "https://example.com/oud", "kliks": 0, "laatst": "", "verloopt": ""}; bewaar(d)
    ok("005 oude korte link blijft werken", haal("abc123").status_code == 302)
    wis_limieten()
    antwoorden = [haal("raad%d" % i).status_code for i in range(65)]
    ok("005 raden wordt geblokkeerd na 60 keer", antwoorden.count(404) == 60 and antwoorden[-1] == 429)
    ok("005 geblokkeerde rader ziet ook geen echte link", haal("abc123").status_code == 429)
    ok("005 jij hebt er geen last van", haal("abc123", ik).status_code == 302)
    wis_limieten()

    # 006
    d = data(); gebruikt = sum(i.get("grootte", 0) for i in d["links"].values())
    doe(ik, "opslag", opslaglimiet=str((gebruikt + 1_500_000) / 1024 ** 3))
    q = maak(ik, "inbox", naam="Q", aantal="50", gedeeld="1", verloopt="2099-01-01")[0]
    blok = os.urandom(1_000_000)
    voor = len(list((map_ / "bestanden").glob("*.bin")))
    with ThreadPoolExecutor(8) as ex:
        gelukt = sum(ex.map(lambda i: requests.post(R + "?" + q, files=[("inzending[]", ("q.bin", blok))], headers={"X-Ajax": "1"}).json()["gelukt"], range(8)))
    ok("006 gelijktijdige uploads blijven binnen de limiet", gelukt == 1)
    ok("006 geen weesbestanden na weigeren", len(list((map_ / "bestanden").glob("*.bin"))) == voor + 1)
    doe(ik, "opslag", opslaglimiet="5")
    k = maak(ik, "inbox", naam="Klein", aantal="9", gedeeld="1", verloopt="2099-01-01", ruimte="1")[0]
    a, _ = stuur(k, "1.bin", os.urandom(700_000)); b, _ = stuur(k, "2.bin", os.urandom(700_000))
    ok("006 maximum per gedeelde map", (a.json()["gelukt"], b.json()["gelukt"]) == (1, 0))

    # 010
    wis_limieten()
    doel = upload(ik, "d.txt", b"d", linkwachtwoord="juist-wachtwoord")
    eigen = upload(ik, "e.txt", b"e", linkwachtwoord="eigen-ww1")
    geblokt = False
    for ronde in range(2):
        for i in range(9):
            geblokt |= "Te veel" in requests.post(R + "?" + doel, data={"linkww": "fout"}).text
        requests.post(R + "?" + eigen, data={"linkww": "eigen-ww1"}, allow_redirects=False)
    ok("010 eigen link opent de teller van een andere link niet", geblokt)

    # 009
    wis_limieten()
    fix = "zelfgekozensessie1234567890abc"
    requests.post(R + "?" + doel, data={"linkww": "juist-wachtwoord"}, cookies={"linkverkorter": fix}, allow_redirects=False)
    ok("009 zelfgekozen sessie-ID werkt niet", haal(doel + "&raw", cookies={"linkverkorter": fix}).status_code == 401)
    s = requests.Session()
    s.post(R + "?" + doel, data={"linkww": "juist-wachtwoord"})
    ok("009 gewoon ontgrendelen werkt nog", haal(doel + "&raw", s).status_code == 200)

    # 008
    r = requests.get(B, headers={"Cookie": "linkverkorter=ongeldig!!!"})
    ok("008 geen foutmeldingen met paden", "Warning" not in r.text and str(map_) not in r.text)
    ok("008 geen X-Powered-By", "X-Powered-By" not in r.headers)

    # 012
    p = maak(ik, "inbox", naam="Pdf", aantal="3", gedeeld="1", verloopt="2099-01-01")[0]
    _, pdf = stuur(p, "x.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF")
    r = haal(pdf)
    ok("012 ingestuurde PDF wordt gedownload", r.headers["Content-Disposition"].startswith("attachment") and "sandbox" in r.headers["Content-Security-Policy"])
    ok("012 jij ziet hem gewoon", haal(pdf, ik).headers["Content-Disposition"].startswith("inline"))
    mijn = upload(ik, "m.pdf", b"%PDF-1.4\n%%EOF")
    ok("012 eigen PDF's blijven inline", haal(mijn).headers["Content-Disposition"].startswith("inline"))

    # 002
    wis_limieten()
    doe(ik, "vertrouwd", adressen="2001:db8:1:1::1")
    toegestaan = sum("Te veel" not in login("fout", h={"CF-Connecting-IP": "2001:db8:1:1::%x" % (i + 10)}).antwoord.text for i in range(8))
    ok("002 wisselen binnen een IPv6-netwerk helpt niet", toegestaan == 5)
    doe(ik, "vertrouwd", adressen="")

    # 003
    wis_limieten()
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda i: login("fout", h={"CF-Connecting-IP": "198.51.100.%d" % (i + 1)}), range(50)))
    ok("003 jij komt er tijdens een aanval nog in", login(h={"CF-Connecting-IP": "192.0.2.77"}).binnen)
    login("fout", h={"CF-Connecting-IP": "192.0.2.88"})
    ok("003 tijdens een aanval één poging per adres", "Te veel" in login("fout", h={"CF-Connecting-IP": "192.0.2.88"}).antwoord.text)

    # 018
    logboek = (map_ / "veiligheidslog.php").read_text()
    ok("018 mislukte pogingen staan in het logboek", "mislukte login" in logboek and "verkeerd linkwachtwoord" in logboek)
    ok("018 logboek bevat geen wachtwoorden", "testwachtwoord" not in logboek and "juist-wachtwoord" not in logboek)
    ok("018 logboek niet leesbaar via het web", requests.get(R + "veiligheidslog.php").text == "")

    # 004 tweestapsverificatie
    wis_limieten()
    ik = login()
    ok("004 2FA staat standaard uit", 'name="totp"' not in requests.get(B).text)
    doe(ik, "2fastart", wachtwoord="testwachtwoord")
    geheim = re.search(r"secret=([A-Z2-7]{32})", ik.get(B).text)[1]
    doe(ik, "2faaan", totp="000000" if totp(geheim) != "000000" else "111111")
    ok("004 verkeerde code zet 2FA niet aan", not data()["totp"])
    doe(ik, "2faaan", totp=totp(geheim, -1))
    ok("004 2FA aanzetten", data()["totp"]["geheim"] == geheim)
    ok("004 zonder code niet binnen", not login().binnen)
    code = totp(geheim)
    ok("004 met code wel binnen", login(code=code).binnen)
    ok("004 dezelfde code werkt niet twee keer", not login(code=code).binnen)
    (map_ / "2fa-uit").write_text("")
    wis_limieten()
    ok("004 herstel met bestand 2fa-uit", login().binnen and not data()["totp"])
    (map_ / "2fa-uit").unlink()

    # 009 verlopen beheersessie
    ik = login()
    oud = ik.cookies.get("linkverkorter")
    ok("009 sessie geldig na inloggen", "Welkom terug" not in ik.get(B).text and oud)
    for veld, hoelang in (("sinds", 8 * 86400), ("actief", 2 * 86400)):
        ik = login()
        bestand = map_ / "sessies" / ("sess_" + ik.cookies.get("linkverkorter"))
        bestand.write_text(re.sub(veld + r"\|i:\d+;", f"{veld}|i:{int(time.time()) - hoelang};", bestand.read_text()))
        ok("009 beheersessie verloopt na " + ("een week" if veld == "sinds" else "een dag stilte"), "Welkom terug" in ik.get(B).text)
finally:
    os.killpg(server.pid, 15)
print(f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
