#!/usr/bin/env python3
"""Tests voor de weekcijfers (?_api=wrapped) en de aanmaaktijd van items. Gebruik: python3 -I wrappedtest.py /pad/naar/index.php
Draait op een kopie in een tijdelijke map. Nodig: php, python3, requests."""
import shutil
import io, json, os, pathlib, re, socket, subprocess, sys, tempfile, time
import requests

os.environ["TZ"] = "Europe/Amsterdam"   # AngstDrop rekent altijd in deze tijdzone, wat de computer ook gebruikt
if hasattr(time, "tzset"): time.tzset()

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
KOP = "<?php exit; ?>\n"
fouten = 0

def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)

def data(): return json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])
def zet(d): (map_ / "gegevens.php").write_text(KOP + json.dumps(d))
def token(s): return re.search(r'name="token" value="(\w+)"', s.get(R).text)[1]
def limieten_wissen(): (map_ / "limieten.php").write_text("<?php exit; ?>\n[]")
def api(sleutel, actie, methode="GET", **kw):
    h = {"Authorization": f"Bearer {sleutel}"} if sleutel else {}
    return requests.request(methode, R + "?_api=" + actie, headers=h, **kw)
def wrapped(sl, dagen=7):
    limieten_wissen()
    return api(sl, f"wrapped&dagen={dagen}").json()

try:
    s = requests.Session(); s.t = token(s)
    s.post(R, data={"token": s.t, "actie": "login", "wachtwoord": "testwachtwoord"}); s.t = token(s)

    def maak_sleutel(naam, rechten):
        r = s.post(R, data={"token": s.t, "actie": "apinieuw", "botnaam": naam, "rechten[]": rechten})
        m = re.search(r"Sleutel voor [^:]+: (adk_[0-9a-f]{48})", r.text)
        s.t = token(s)
        return m[1] if m else None

    sl = maak_sleutel("Wrappedbot", ["uploaden", "lezen", "verwijderen"])
    sl_alleen_uploaden = maak_sleutel("Alleenuploaden", ["uploaden"])
    limieten_wissen()

    # ---------- Rechten ----------
    ok("Zonder sleutel: 401", api(None, "wrapped").status_code == 401)
    ok("Zonder leesrecht: 403", api(sl_alleen_uploaden, "wrapped").status_code == 403)

    # ---------- Leeg begin ----------
    w = wrapped(sl)
    ok("Lege installatie: antwoord ok met nullen", w["ok"] and w["uploads"]["totaal"] == 0 and w["uploads"]["grootte"] == 0 and w["populairste"] is None and w["drukste_dag"] is None)
    ok("Alle soorten staan erin", set(w["uploads"]["per_soort"]) == {"afbeelding", "video", "audio", "bestand", "code", "link", "album", "muziek", "map"})
    ok("Periode klopt: 7 dagen, van vóór tot", w["dagen"] == 7 and w["van"] < w["tot"])
    ok("Meteen na installatie is de week nog niet volledig", w["volledig"] is False and w["sinds"] is not None)

    # ---------- Uploads krijgen een aanmaaktijd ----------
    from PIL import Image
    def maak_png(grootte):
        uit = io.BytesIO(); Image.effect_noise((grootte, grootte), 80).convert("RGB").save(uit, "PNG"); return uit.getvalue()
    png, png2 = maak_png(16), maak_png(32)
    def bot_upload(naam, inhoud, mime):
        limieten_wissen()
        r = api(sl, "upload", "POST", files={"file": (naam, io.BytesIO(inhoud), mime)})
        return r.json()
    a = bot_upload("een.png", png, "image/png")
    b = bot_upload("twee.png", png2, "image/png")
    c = bot_upload("film.mp4", b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\0" * 64, "video/mp4")
    d = bot_upload("lied.mp3", b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\0" * 200, "audio/mpeg")
    e = bot_upload("tekst.txt", b"hallo", "text/plain")
    pdf = bot_upload("boek.pdf", b"%PDF-1.4\n" + b"\0" * 40, "application/pdf")
    limieten_wissen()
    lk = api(sl, "verkort", "POST", json={"url": "https://example.com/x"}).json()
    ok("Uploads gelukt", all(x.get("ok") for x in (a, b, c, d, e, pdf, lk)))
    gd = data()["links"]
    ok("Elk nieuw item heeft een aanmaaktijd van nu", all(abs(gd[x["code"]]["gemaakt"] - time.time()) < 30 for x in (a, b, c, d, e, pdf, lk)))
    ok("API toont gemaakt als tekst", api(sl, "info&code=" + a["code"]).json()["gemaakt"] == time.strftime("%Y-%m-%d %H:%M", time.localtime(gd[a["code"]]["gemaakt"])))

    w = wrapped(sl)
    ps = w["uploads"]["per_soort"]
    ok("Totaal klopt (6 bestanden + 1 link)", w["uploads"]["totaal"] == 7)
    ok("Soorten kloppen: 2 afbeeldingen, video, audio, tekst als code, pdf als bestand, link",
       ps["afbeelding"] == 2 and ps["video"] == 1 and ps["audio"] == 1 and ps["code"] == 1 and ps["bestand"] == 1 and ps["link"] == 1)
    ok("Grootte klopt (som van de bestanden)", w["uploads"]["grootte"] == sum(gd[x["code"]]["grootte"] for x in (a, b, c, d, e, pdf)))
    ok("Via bot geteld", w["uploads"]["via_bot"] == 7)
    ok("Drukste dag is vandaag met 7", w["drukste_dag"] == {"datum": time.strftime("%Y-%m-%d"), "uploads": 7})
    ok("Nog niets geopend: geen populairste", w["populairste"] is None)

    # ---------- Kliks en populairste ----------
    for _ in range(3): requests.get(R + "?" + b["code"] + "&raw")
    requests.get(R + "?" + a["code"] + "&raw")
    w = wrapped(sl)
    ok("Populairste is het vaakst geopende nieuwe item", w["populairste"] and w["populairste"]["code"] == b["code"] and w["populairste"]["kliks"] == 3 and w["populairste"]["soort"] == "afbeelding")
    ok("Klik per dag wordt geteld in de periode", w["kliks"]["periode"] >= 4)

    # ---------- Oudere items verplaatsen in de tijd ----------
    nu = time.time(); dag = 86400
    g = data()
    g["links"][a["code"]]["gemaakt"] = int(nu - 3 * dag)      # deze week, eerder
    g["links"][b["code"]]["gemaakt"] = int(nu - 10 * dag)     # vorige periode
    g["links"][c["code"]]["gemaakt"] = int(nu - 20 * dag)     # te oud
    g["links"][d["code"]]["gemaakt"] = 0                       # onbekend
    del g["links"][e["code"]]["gemaakt"]                       # ontbreekt (oud item)
    g["statistieken_sinds"] = int(nu - 40 * dag)
    zet(g)
    w = wrapped(sl)
    ok("Deze week: alleen wat binnen 7 dagen is gemaakt (a, pdf, link)", w["uploads"]["totaal"] == 3 and w["uploads"]["per_soort"]["afbeelding"] == 1)
    ok("Vorige week: alleen b", w["vorige"]["totaal"] == 1 and w["vorige"]["per_soort"]["afbeelding"] == 1)
    ok("Te oude, onbekende en ontbrekende aanmaaktijden tellen nergens mee", w["uploads"]["per_soort"]["video"] == 0 and w["uploads"]["per_soort"]["audio"] == 0 and w["uploads"]["per_soort"]["code"] == 0)
    ok("Periode is volledig als de bijhouding ouder is dan de periode", w["volledig"] is True and w["vorige"]["volledig"] is True)
    ok("Drukste dag volgt de aanmaaktijd", w["drukste_dag"]["uploads"] == 2 and w["drukste_dag"]["datum"] == time.strftime("%Y-%m-%d"))
    w14 = wrapped(sl, 14)
    ok("Met 14 dagen telt b wel mee in deze periode", w14["uploads"]["totaal"] == 4 and w14["dagen"] == 14)
    ok("Dagen buiten 1-30 worden begrensd", wrapped(sl, 0)["dagen"] == 1 and wrapped(sl, 99)["dagen"] == 30)
    g = data(); g["statistieken_sinds"] = int(nu - 5 * dag); zet(g)
    ok("Bijhouding korter dan de periode: niet volledig", wrapped(sl)["volledig"] is False)
    g = data(); g["statistieken_sinds"] = int(nu - 40 * dag); zet(g)

    # ---------- Een bestaand item krijgt niet ineens een nieuwe tijd ----------
    requests.get(R + "?" + e["code"] + "&raw")   # een klik is een schrijfactie
    s.post(R, data={"token": s.t, "actie": "login", "wachtwoord": "testwachtwoord"}); s.t = token(s)
    gd = data()["links"]
    ok("Oud item zonder tijd blijft zonder tijd na andere schrijfacties", "gemaakt" not in gd[e["code"]])
    ok("Item met 0 blijft 0", gd[d["code"]]["gemaakt"] == 0)

    # ---------- Kliks per dag ----------
    g = data()
    g["dagen"] = {time.strftime("%Y-%m-%d", time.localtime(nu - i * dag)): n for i, n in {0: 5, 1: 2, 6: 1, 7: 4, 13: 3, 20: 9}.items()}
    zet(g)
    w = wrapped(sl)
    ok("Kliks deze 7 dagen: 5+2+1", w["kliks"]["periode"] == 8)
    ok("Kliks de 7 dagen daarvoor: 4+3", w["kliks"]["vorige"] == 7)
    ok("Bij meer dan 15 dagen is de vorige periode onbekend (null)", wrapped(sl, 20)["kliks"]["vorige"] is None)

    # ---------- Prullenbak ----------
    limieten_wissen()
    voor = data()["links"][a["code"]]["gemaakt"]
    r = s.post(R, data={"token": s.t, "actie": "verwijder", "code": a["code"]}); s.t = token(s)
    ok("Item staat in de prullenbak", a["code"] in data()["prullenbak"])
    ok("Verwijderd item telt nog mee zolang het in de prullenbak staat", wrapped(sl)["uploads"]["per_soort"]["afbeelding"] == 1)
    r = s.post(R, data={"token": s.t, "actie": "herstel", "code": a["code"]}); s.t = token(s)
    ok("Teruggezet item is terug", a["code"] in data()["links"])
    ok("Teruggezet item houdt zijn oude aanmaaktijd", data()["links"][a["code"]]["gemaakt"] == voor)
    # Een oud item zonder tijd dat door de prullenbak gaat, krijgt geen tijd van nu
    r = s.post(R, data={"token": s.t, "actie": "verwijder", "code": e["code"]}); s.t = token(s)
    r = s.post(R, data={"token": s.t, "actie": "herstel", "code": e["code"]}); s.t = token(s)
    ok("Oud item zonder tijd krijgt na terugzetten geen tijd van nu", e["code"] in data()["links"] and "gemaakt" not in data()["links"][e["code"]])

    # ---------- Back-up en herstel ----------
    zipbytes = s.post(R, data={"token": s.t, "actie": "backup"}).content; s.t = token(s)
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(zipbytes))
    gz = json.loads(z.read("gegevens.php").split(b"\n", 1)[1])
    ok("Back-up bevat de aanmaaktijden", gz["links"][b["code"]]["gemaakt"] == data()["links"][b["code"]]["gemaakt"])
    sinds = data()["statistieken_sinds"]
    # Een oudere back-up zonder aanmaaktijden en zonder bijhouding
    def zonder_tijden(raw):
        gg = json.loads(raw.split(b"\n", 1)[1])
        for it in gg["links"].values(): it.pop("gemaakt", None)
        gg.pop("statistieken_sinds", None)
        return KOP.encode() + json.dumps(gg).encode()
    nieuwe = {n: z.read(n) for n in z.namelist() if n != "angstdrop-backup.json"}
    nieuwe["gegevens.php"] = zonder_tijden(nieuwe["gegevens.php"])
    import hashlib
    lijst = json.loads(z.read("angstdrop-backup.json"))
    lijst["bestanden"]["gegevens.php"] = {"grootte": len(nieuwe["gegevens.php"]), "sha256": hashlib.sha256(nieuwe["gegevens.php"]).hexdigest()}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as zo:
        for n, inh in nieuwe.items(): zo.writestr(n, inh)
        zo.writestr("angstdrop-backup.json", json.dumps(lijst))
    r = s.post(R, data={"token": s.t, "actie": "herstelupload", "bevestig": "ja"}, files={"zip": ("b.zip", out.getvalue())}); s.t = token(s)
    na = data()
    ok("Herstel van een oude back-up gelukt", len(na["links"]) == len(gz["links"]))
    ok("Items uit een oude back-up tellen niet als nieuw (tijd 0)", all(it.get("gemaakt") == 0 for it in na["links"].values()))
    ok("De bijhouding van deze installatie blijft staan na herstel", na.get("statistieken_sinds") == sinds)
    w = wrapped(sl)
    ok("Na zo'n herstel telt niets mee als deze week geüpload", w["uploads"]["totaal"] == 0)
    # En nieuwe uploads daarna wel
    n1 = bot_upload("nieuw.png", png, "image/png")
    ok("Nieuwe upload na het herstel telt wel mee", wrapped(sl)["uploads"]["per_soort"]["afbeelding"] == 1 and data()["links"][n1["code"]]["gemaakt"] > 0)

    # ---------- Bestaande API-onderdelen ----------
    ok("Foutmelding noemt wrapped bij een onbekende actie", "wrapped" in api(sl, "bestaatniet").json()["fout"])
finally:
    server.terminate()
    shutil.rmtree(map_, ignore_errors=True)
print("\nAlles goed" if not fouten else f"\n{fouten} FOUTEN")
sys.exit(1 if fouten else 0)
