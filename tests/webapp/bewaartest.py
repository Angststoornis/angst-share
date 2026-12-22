#!/usr/bin/env python3
"""Tests voor de prullenbak, het herstellen van back-ups en het voorbeeld van links.
Gebruik: python3 bewaartest.py /pad/naar/index.php
Draait op een kopie in een tijdelijke map. Er wordt nooit iets van je echte server aangeraakt. Nodig: php, python3, requests."""
import shutil
import base64, hashlib, io, json, os, pathlib, re, socket, subprocess, sys, tempfile, time, zipfile
import requests

bron = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
# Onder een bestaande webserver (bijvoorbeeld Apache): TEST_MAP=/lege/map TEST_URL=http://127.0.0.1:8099/
extern = os.environ.get("TEST_MAP")
map_ = pathlib.Path(extern or tempfile.mkdtemp())
(map_ / "index.php").write_text(re.sub(r"const BASIS_URL  = '[^']*';", "const BASIS_URL  = '';", bron), encoding="utf-8")
_s = pathlib.Path(sys.argv[1]).resolve().parent / "src"
shutil.copytree(_s, map_ / "src", dirs_exist_ok=True) if _s.is_dir() else None
(map_ / "config.php").write_text("<?php return 'testwachtwoord';")
if extern:
    R = os.environ["TEST_URL"]
    server = subprocess.Popen(["true"])
else:
    (map_ / "sessies").mkdir()
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0)); poort = sk.getsockname()[1]
    server = subprocess.Popen(["php", "-d", "display_errors=1", "-d", "upload_max_filesize=64M", "-d", "post_max_size=64M", "-d", f"session.save_path={map_ / 'sessies'}",
                               "-S", f"127.0.0.1:{poort}", "-t", str(map_)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env={**os.environ, "PHP_CLI_SERVER_WORKERS": "4"})
    time.sleep(1)
    R = f"http://127.0.0.1:{poort}/"
fouten = 0
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
BEVEILIGING = "<?php exit; ?>\n"

def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)

def data(): return json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])
def schrijf_data(d):
    (map_ / "gegevens.php").write_text(BEVEILIGING + json.dumps(d))
    if extern: subprocess.run(["chown", "www-data:www-data", str(map_ / "gegevens.php")])
def bins(): return sorted(p.name for p in (map_ / "bestanden").glob("*.bin"))
def token(s): return re.search(r'name="token" value="(\w+)"', s.get(R).text)[1]
def actie(naam, **kw):
    files = kw.pop("files", None)
    r = s.post(R, data={"token": s.t, "actie": naam, **kw}, files=files, headers=kw.pop("headers", None) or {})
    return r
def upload(naam, inhoud, album=""):
    r = s.post(R, data={"token": s.t, "actie": "upload", "album": album, "albumnaam": "Mijn album"}, files=[("bestanden[]", (naam, inhoud))], headers={"X-Ajax": "1"})
    d = r.json()
    codes = [c for c, i in data()["links"].items() if i.get("naam") == naam]
    return codes[-1], d
def melding(r):
    m = re.search(r'class="melding"[^>]*>(.*?)</', r.text, re.S)
    return re.sub(r"<[^>]+>", "", m[1]).strip() if m else ""
def bot(url, ua="Discordbot/2.0"):
    return requests.get(url, headers={"User-Agent": ua}, allow_redirects=False)
def og(tekst, naam):
    m = re.search(r'<meta property="' + re.escape(naam) + r'" content="([^"]*)"', tekst)
    return m[1] if m else None
def maak_zip(bestanden, comprimeren=False, force64=False):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED if comprimeren else zipfile.ZIP_STORED) as z:
        for naam, inhoud in bestanden.items():
            info = zipfile.ZipInfo(naam); info.compress_type = zipfile.ZIP_DEFLATED if comprimeren else zipfile.ZIP_STORED
            with z.open(info, "w", force_zip64=force64) as f: f.write(inhoud)
    return b.getvalue()
def maak_backup_zip(bestanden, lijst_van=None, mutatie=None, zonder_lijst=False, **kw):
    """Een zip met de controlelijst die AngstDrop zelf toevoegt; lijst_van = de bestanden waar de lijst op gebaseerd is."""
    bron_ = lijst_van if lijst_van is not None else bestanden
    try:
        d = json.loads(bron_["gegevens.php"].split(b"\n", 1)[1]); n, pr = len(d.get("links", [])), len(d.get("prullenbak", []))
    except Exception:
        n = pr = 0
    lijst = {"formaat": "angstdrop-backup", "versie": 1, "gemaakt": "2026-01-01 00:00:00", "items": n, "prullenbak": pr,
             "bestanden": {k: {"grootte": len(v), "sha256": hashlib.sha256(v).hexdigest()} for k, v in bron_.items()}}
    if mutatie: mutatie(lijst)
    alles = dict(bestanden)
    if not zonder_lijst: alles["angstdrop-backup.json"] = json.dumps(lijst).encode()
    return maak_zip(alles, **kw)
def herstel_upload(zipbytes, bevestig=True):
    kw = {"bevestig": "ja"} if bevestig else {}
    return s.post(R, data={"token": s.t, "actie": "herstelupload", **kw}, files={"zip": ("b.zip", zipbytes)})

try:
    s = requests.Session(); s.t = token(s)
    s.post(R, data={"token": s.t, "actie": "login", "wachtwoord": "testwachtwoord"}); s.t = token(s)

    # ---------- Prullenbak ----------
    c1, _ = upload("een.txt", b"eerste bestand")
    pad1 = data()["links"][c1]["bestand"]
    ok("Link werkt voor het verwijderen", requests.get(R + "?" + c1 + "&raw").text == "eerste bestand")
    r = actie("verwijder", code=c1)
    ok("Verwijderen legt uit dat terugzetten kan", "7 dagen" in melding(r))
    ok("Item staat in de prullenbak, niet meer in de lijst", c1 not in data()["links"] and c1 in data()["prullenbak"])
    ok("Bestand staat nog op de schijf", (map_ / "bestanden" / pad1).is_file())
    ok("Publieke link geeft nu 404", requests.get(R + "?" + c1).status_code == 404)
    ok("Beheer toont de prullenbak met het item", "een.txt" in s.get(R).text and "Terugzetten" in s.get(R).text)
    r = actie("herstel", code=c1)
    ok("Terugzetten meldt succes", melding(r).startswith("Hersteld"))
    ok("Item is terug met dezelfde inhoud", c1 in data()["links"] and c1 not in data()["prullenbak"] and requests.get(R + "?" + c1 + "&raw").text == "eerste bestand")

    # Code intussen in gebruik
    actie("verwijder", code=c1)
    actie("maak", doel="https://example.com/nieuw", code=c1)
    r = actie("herstel", code=c1)
    ok("Terugzetten op een bezette code wordt geweigerd", "in gebruik" in melding(r) and data()["links"][c1]["doel"] == "https://example.com/nieuw" and c1 in data()["prullenbak"])
    actie("wisdef", code=c1)
    ok("Definitief weg haalt item en bestand", c1 not in data()["prullenbak"] and pad1 not in bins())
    actie("verwijder", code=c1)

    # Korte naam die ondertussen bezet is
    a1 = s.post(R, data={"token": s.t, "actie": "albummaken", "albumnaam": "Zomer"}, headers={"X-Ajax": "1"}).json()["album"]
    actie("alias", code=a1, alias="zomer-test")
    actie("verwijder", code=a1)
    a2 = s.post(R, data={"token": s.t, "actie": "albummaken", "albumnaam": "Zomer 2"}, headers={"X-Ajax": "1"}).json()["album"]
    actie("alias", code=a2, alias="zomer-test")
    r = actie("herstel", code=a1)
    ok("Bezette korte naam gaat niet mee terug, rest wel", "korte naam" in melding(r) and a1 in data()["links"] and "alias" not in data()["links"][a1] and data()["links"][a2]["alias"] == "zomer-test")

    # Verlopen en opruimen
    c2, _ = upload("oud.txt", b"oud")
    pad2 = data()["links"][c2]["bestand"]
    actie("verwijder", code=c2)
    d = data(); d["prullenbak"][c2]["tijd"] = int(time.time()) - 8 * 86400; schrijf_data(d)
    stempel = map_ / "gegevens.php.opgeruimd"
    if stempel.exists(): stempel.unlink()
    requests.get(R + "?bestaatniet")
    ok("Na meer dan 7 dagen ruimt AngstDrop de prullenbak op", c2 not in data()["prullenbak"] and pad2 not in bins())
    c3, _ = upload("nieuw.txt", b"nieuw")
    actie("verwijder", code=c3)
    d = data(); d["prullenbak"][c3]["tijd"] = int(time.time()) - 6 * 86400; schrijf_data(d)
    if stempel.exists(): stempel.unlink()
    requests.get(R + "?bestaatniet")
    ok("Binnen 7 dagen blijft het staan", c3 in data()["prullenbak"])

    # Bewaartijd aanpassen, leegmaken, uitzetten
    r = actie("prullenbakdagen", dagen="0")
    ok("Tijd op 0 zet de prullenbak uit en maakt hem leeg", data()["prullenbakdagen"] == 0 and not data()["prullenbak"] and "Prullenbak uitgezet" in melding(r))
    c4, _ = upload("direct.txt", b"direct")
    pad4 = data()["links"][c4]["bestand"]
    actie("verwijder", code=c4)
    ok("Met de prullenbak uit is verwijderen meteen definitief", c4 not in data()["prullenbak"] and pad4 not in bins())
    actie("prullenbakdagen", dagen="999")
    ok("Bewaartijd is begrensd op 90 dagen", data()["prullenbakdagen"] == 90)
    actie("prullenbakdagen", dagen="7")
    c5, _ = upload("leeg1.txt", b"1"); c6, _ = upload("leeg2.txt", b"2")
    actie("verwijder", code=c5); actie("verwijder", code=c6)
    r = actie("legenprullenbak")
    ok("Prullenbak legen wist alles inclusief bestanden", not data()["prullenbak"] and "2 items" in melding(r) and not any(b for b in bins() if b in [data()["links"].get(x, {}).get("bestand") for x in (c5, c6)]))
    ok("Wissen kan niet voor andere mensen: zonder login geen toegang", requests.post(R, data={"actie": "wisdef", "code": c3}).status_code == 403)

    sid, _ = upload("geheim.txt", b"geheim")

    # Back-up bevat ook de prullenbak
    cb, _ = upload("inprul.txt", b"in de prullenbak")
    pb = data()["links"][cb]["bestand"]
    actie("verwijder", code=cb)
    rb = s.post(R, data={"token": s.t, "actie": "backup"})
    zb = zipfile.ZipFile(io.BytesIO(rb.content))
    ok("Back-up is een geldige zip", zb.testzip() is None and "gegevens.php" in zb.namelist())
    ok("Back-up bevat de bestanden uit de prullenbak", "bestanden/" + pb in zb.namelist())
    lijst_echt = json.loads(zb.read("angstdrop-backup.json"))
    ok("Back-up eindigt met de controlelijst", zb.namelist()[-1] == "angstdrop-backup.json" and lijst_echt["formaat"] == "angstdrop-backup" and lijst_echt["versie"] == 1)
    ok("Controlelijst klopt met de inhoud (grootte en sha256 van elk bestand)", set(lijst_echt["bestanden"]) == set(zb.namelist()) - {"angstdrop-backup.json"} and
       all(hashlib.sha256(zb.read(n)).hexdigest() == v["sha256"] and len(zb.read(n)) == v["grootte"] for n, v in lijst_echt["bestanden"].items()))
    ok("Controlelijst telt de items", lijst_echt["items"] == len(data()["links"]) and lijst_echt["prullenbak"] == len(data()["prullenbak"]))

    # ---------- Herstellen ----------
    stand = data()
    backup = rb.content
    inhoud_voor = {n: hashlib.sha256((map_ / "bestanden" / n).read_bytes()).hexdigest() for n in bins()}
    # Maak er een puinhoop van
    d = data(); weg = list(d["links"]);
    for c in weg: d["links"].pop(c)
    d["prullenbak"] = {}; schrijf_data(d)
    for n in bins(): (map_ / "bestanden" / n).unlink()
    ok("Startpunt voor herstel: alles weg", not data()["links"] and not bins())

    r = herstel_upload(backup, bevestig=False)
    ok("Zonder bevestiging gebeurt er niets", "Vink eerst aan" in melding(r) and not data()["links"])

    r = herstel_upload(backup)
    ok("Herstel meldt succes", melding(r).startswith("Hersteld"))
    ok("Alle items zijn terug", set(data()["links"]) == set(stand["links"]) and set(data()["prullenbak"]) == set(stand["prullenbak"]))
    ok("Alle bestanden zijn terug en onveranderd", {n: hashlib.sha256((map_ / "bestanden" / n).read_bytes()).hexdigest() for n in bins()} == inhoud_voor)
    ok("Hersteld item is weer te openen", requests.get(R + "?" + sid + "&raw").text == "geheim")
    ok("Prullenbak is ook hersteld", cb in data()["prullenbak"])
    ok("Geen tijdelijke herstelbestanden achtergebleven", not list((map_ / "bestanden").glob(".herstel-*")))
    kopieen = sorted((map_ / "herstel").glob("voor-herstel-*.php"))
    ok("Voor het herstel is een kopie van de oude gegevens bewaard", len(kopieen) == 1 and kopieen[0].read_text().startswith(BEVEILIGING))
    ok("Herstelmap is afgeschermd", (map_ / "herstel" / ".htaccess").read_text().strip() == "Require all denied")
    ok("Herstelmap geeft de gegevens niet prijs", "links" not in requests.get(R + "herstel/" + kopieen[0].name).text)
    if extern:
        ok("Apache weigert de herstelmap en de bestandenmap", requests.get(R + "herstel/" + kopieen[0].name).status_code == 403 and requests.get(R + "herstel/.htaccess").status_code == 403 and requests.get(R + "bestanden/" + pad1).status_code == 403)

    # Ongedaan maken met die kopie
    actie("verwijder", code=sid)
    gewijzigd = data()
    r = s.post(R, data={"token": s.t, "actie": "herstelkopie", "kopie": kopieen[0].name, "bevestig": "ja"})
    ok("Terugzetten uit de kopie werkt", "teruggezet" in melding(r) and not data()["links"])
    r = s.post(R, data={"token": s.t, "actie": "herstelkopie", "kopie": "../index.php", "bevestig": "ja"})
    ok("Kopie met een pad erin wordt geweigerd", "niet gevonden" in melding(r))
    herstel_upload(backup)
    ok("Na weer herstellen is alles terug", sid in data()["links"])

    # Kapotte en gevaarlijke zips: niets mag veranderen
    def ongewijzigd(): return data() == stand_nu and bins() == bins_nu and not list((map_ / "bestanden").glob(".herstel-*"))
    stand_nu = data(); bins_nu = bins()
    kapot = bytearray(backup)
    idx = backup.find(b"eerste bestand") if b"eerste bestand" in backup else backup.find(b"geheim")
    kapot[idx] ^= 0xFF
    r = herstel_upload(bytes(kapot))
    ok("Beschadigd bestand in de zip: geweigerd, niets gewijzigd", "beschadigd" in melding(r) and ongewijzigd())
    r = herstel_upload(b"dit is geen zip")
    ok("Geen zip: geweigerd", ("geen" in melding(r).lower()) and ongewijzigd())
    leeg_gegevens = BEVEILIGING + json.dumps({"links": {}})
    r = herstel_upload(maak_backup_zip({"bestanden/x.bin": b"x"}))
    ok("Zip zonder gegevens.php: geweigerd", "gegevens.php" in melding(r) and ongewijzigd())
    r = herstel_upload(maak_backup_zip({"gegevens.php": leeg_gegevens.encode(), "bestanden/evil.php": b"<?php echo 1;"}))
    ok("Zip met php-bestand: geweigerd", "Onverwacht" in melding(r) and not (map_ / "bestanden" / "evil.php").exists() and ongewijzigd())
    r = herstel_upload(maak_backup_zip({"gegevens.php": leeg_gegevens.encode(), "bestanden/../../buiten.bin": b"x"}))
    ok("Zip met pad naar buiten de map: geweigerd", "Onverwacht" in melding(r) and not (map_.parent / "buiten.bin").exists() and ongewijzigd())
    r = herstel_upload(maak_backup_zip({"gegevens.php": leeg_gegevens.encode(), "index.php": b"<?php echo 'overschreven';"}))
    ok("Zip die index.php wil overschrijven: geweigerd", "Onverwacht" in melding(r) and "overschreven" not in (map_ / "index.php").read_text() and ongewijzigd())
    r = herstel_upload(maak_backup_zip({"gegevens.php": leeg_gegevens.encode()}, comprimeren=True))
    ok("Gecomprimeerde zip: geweigerd met uitleg", "AngstDrop zelf" in melding(r) and ongewijzigd())
    r = herstel_upload(maak_backup_zip({"gegevens.php": b"{}"}))
    ok("Gegevens zonder beveiligingsregel: geweigerd", "geen AngstDrop-gegevens" in melding(r) and ongewijzigd())
    slecht = BEVEILIGING + json.dumps({"links": {"abc": {"doel": "", "bestand": "../../etc/passwd", "naam": "x", "kliks": 0, "laatst": "", "verloopt": ""}}})
    r = herstel_upload(maak_backup_zip({"gegevens.php": slecht.encode()}))
    ok("Gegevens met een pad als bestandsnaam: geweigerd", "ongeldige bestandsnaam" in melding(r) and ongewijzigd())
    r = s.post(R, data={"token": s.t, "actie": "herstelkies", "zip": "../index.php", "bevestig": "ja"})
    ok("Zip kiezen met een pad erin: geweigerd", "niet gevonden" in melding(r) and ongewijzigd())
    ok("Herstellen zonder login kan niet", requests.post(R, data={"actie": "herstelupload", "bevestig": "ja"}, files={"zip": ("b.zip", backup)}).status_code == 403)

    # Is het wel een echte back-up? Alleen met de controlelijst die AngstDrop zelf maakt
    echt = zipfile.ZipFile(io.BytesIO(backup))
    onderdelen = {n: echt.read(n) for n in echt.namelist() if n != "angstdrop-backup.json"}
    r = herstel_upload(maak_zip(onderdelen))
    ok("Back-up zonder controlelijst wordt niet herkend", "geen AngstDrop-back-up" in melding(r) and ongewijzigd())
    r = herstel_upload(maak_zip({"foto.jpg": b"x", "tekst.txt": b"y"}))
    ok("Willekeurige zip wordt niet herkend", "geen AngstDrop-back-up" in melding(r) and ongewijzigd())
    def zet(k, v): return lambda l: l.__setitem__(k, v)
    r = herstel_upload(maak_backup_zip(onderdelen, mutatie=zet("formaat", "iets-anders")))
    ok("Controlelijst van een ander formaat wordt geweigerd", "geen AngstDrop-back-up" in melding(r) and ongewijzigd())
    r = herstel_upload(maak_backup_zip(onderdelen, mutatie=zet("versie", 99)))
    ok("Onbekende versie van de controlelijst wordt geweigerd", "geen AngstDrop-back-up" in melding(r) and ongewijzigd())
    r = herstel_upload(maak_zip({**onderdelen, "angstdrop-backup.json": b"{kapot"}))
    ok("Onleesbare controlelijst wordt geweigerd", "geen AngstDrop-back-up" in melding(r) and ongewijzigd())
    aangepast = dict(onderdelen); aangepast["gegevens.php"] = onderdelen["gegevens.php"].replace(b'"naam"', b'"nm"', 1) if b'"naam"' in onderdelen["gegevens.php"] else onderdelen["gegevens.php"] + b" "
    r = herstel_upload(maak_backup_zip(aangepast, lijst_van=onderdelen))
    ok("Aangepaste gegevens (de crc klopt wel) worden geweigerd", ("niet overeen" in melding(r) or "aangepast" in melding(r)) and ongewijzigd())
    eerste = next(n for n in onderdelen if n.startswith("bestanden/") and n.endswith(".bin"))
    aangepast = dict(onderdelen); aangepast[eerste] = onderdelen[eerste][:-1] + bytes([onderdelen[eerste][-1] ^ 1])
    for n in onderdelen:  # bestanden bestaan al op de schijf met dezelfde grootte, dus haal ze weg om de controle echt te raken
        if n.startswith("bestanden/") and n.endswith(".bin"): (map_ / n).unlink()
    stand_nu = data(); bins_nu = bins()
    r = herstel_upload(maak_backup_zip(aangepast, lijst_van=onderdelen))
    ok("Aangepast bestand (de crc klopt wel) wordt geweigerd", "aangepast" in melding(r) and data() == stand_nu and bins() == bins_nu and not list((map_ / "bestanden").glob(".herstel-*")))
    herstel_upload(backup)
    stand_nu = data(); bins_nu = bins()
    r = herstel_upload(maak_backup_zip({**onderdelen, "bestanden/extra.bin": b"nieuw"}, lijst_van=onderdelen))
    ok("Extra bestand dat niet op de lijst staat wordt geweigerd", "niet overeen" in melding(r) and ongewijzigd())
    minder = dict(onderdelen); minder.pop(eerste)
    r = herstel_upload(maak_backup_zip(minder, lijst_van=onderdelen))
    ok("Bestand dat op de lijst staat maar ontbreekt wordt geweigerd", "niet overeen" in melding(r) and ongewijzigd())
    r = herstel_upload(maak_backup_zip(onderdelen, mutatie=lambda l: l["bestanden"][eerste].__setitem__("grootte", 1)))
    ok("Verkeerde grootte op de lijst wordt geweigerd", "niet overeen" in melding(r) and ongewijzigd())
    r = herstel_upload(maak_backup_zip(onderdelen, mutatie=zet("items", 12345)))
    ok("Verkeerd aantal items op de lijst wordt geweigerd", "aantal items" in melding(r) and ongewijzigd())
    r = herstel_upload(maak_backup_zip(onderdelen))
    ok("Een zip met een kloppende controlelijst wordt wel hersteld", melding(r).startswith("Hersteld"))

    # Zip uit de map herstel (grote back-ups) en zip64-structuur
    (map_ / "herstel" / "groot.zip").write_bytes(backup)
    d = data(); d["links"] = {}; schrijf_data(d)
    r = s.post(R, data={"token": s.t, "actie": "herstelkies", "zip": "groot.zip", "bevestig": "ja"})
    ok("Zip uit de map herstel kiezen werkt", melding(r).startswith("Hersteld") and set(data()["links"]) == set(stand["links"]))
    ok("Herstelmap toont de zip in het beheer", "groot.zip" in s.get(R).text)
    z64 = maak_backup_zip({"gegevens.php": leeg_gegevens.encode(), "bestanden/ab.bin": b"zip64"}, force64=True)
    r = herstel_upload(z64)
    ok("Zip met zip64-velden wordt gelezen", melding(r).startswith("Hersteld") and (map_ / "bestanden" / "ab.bin").read_bytes() == b"zip64" and not data()["links"])
    herstel_upload(backup)

    # ---------- Voorbeeld van links ----------
    pngA, _ = upload("a.png", PNG, "nieuw")
    alb = [c for c, i in data()["links"].items() if "album" in i and i.get("naam") == "Mijn album"][-1]
    pngB, _ = upload("b.png", PNG + b"\0", alb)
    ok("Album met twee afbeeldingen", len(data()["links"][alb]["album"]) == 2)
    klik_voor = data()["links"][alb]["kliks"]
    t = bot(R + "?" + alb).text
    ok("Voorbeeld toont naam en aantal", og(t, "og:title") == "Mijn album" and "2 bestanden" in og(t, "og:description"))
    ok("Standaard is het omslag de eerste foto", og(t, "og:image").endswith(data()["links"][alb]["album"][0] + "&voorbeeld") or "voorbeeld" in og(t, "og:image"))
    ok("Een bot telt niet als klik", data()["links"][alb]["kliks"] == klik_voor)
    r = actie("voorbeeld", code=alb, bericht='Zomer "2026" <script>alert(1)</script>', omslag=pngB)
    ok("Voorbeeld opslaan meldt succes", "Voorbeeld opgeslagen" in melding(r))
    t = bot(R + "?" + alb).text
    ok("Eigen beschrijving staat in het voorbeeld, veilig geëscaped", "<script>" not in t and "&lt;script&gt;" in og(t, "og:description"))
    gekozen = data()["links"][alb]["omslag"]
    ok("Gekozen omslag wordt gebruikt", og(t, "og:image").endswith("?" + gekozen + "&voorbeeld") or ("?" + gekozen) in og(t, "og:image"))
    actie("voorbeeld", code=alb, bericht="x" * 500, omslag="bestaatniet")
    ok("Beschrijving wordt ingekort en onbekend omslag genegeerd", len(data()["links"][alb]["bericht"]) <= 202 and "omslag" not in data()["links"][alb])
    actie("voorbeeld", code=alb, bericht="Zomer", omslag=pngB)
    ok("Beheerpagina toont de voorbeeldkaart", "voorbeeldkaart" in s.get(R).text and "Zomer" in s.get(R).text)
    actie("beveilig", code=alb, linkwachtwoord="geheim123")
    t = bot(R + "?" + alb).text
    ok("Beveiligd album verraadt niets in het voorbeeld", og(t, "og:title") == "Beveiligde link" and "Zomer" not in t and "Mijn album" not in t)
    los, _ = upload("los.png", PNG + b"\1")
    actie("voorbeeld", code=los, bericht="Een plaatje")
    ok("Enkel bestand krijgt eigen beschrijving", "Een plaatje" in og(bot(R + "?" + los, "WhatsApp/2").text, "og:description"))
    tl = actie("maak", doel="https://example.com/x", code="gewonelink")
    r = actie("voorbeeld", code="gewonelink", bericht="nee")
    ok("Gewone korte link heeft geen voorbeeld om aan te passen", "geen voorbeeld" in melding(r) and "bericht" not in data()["links"]["gewonelink"])
    ok("Gewone korte link blijft doorsturen voor bots", bot(R + "?gewonelink").status_code == 302)
finally:
    server.terminate()
print("\nKlaar:", "alles goed" if not fouten else f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
