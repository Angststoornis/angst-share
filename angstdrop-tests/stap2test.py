#!/usr/bin/env python3
"""Tests voor geheimen (SEC-016): versleutelde opslag van ShareX-sleutel en webhook, back-up zonder installatiegeheimen, herstel dat ze behoudt.
Gebruik: python3 stap2test.py /pad/naar/index.php        (draait zowel zonder als met ANGSTDROP_SLEUTEL)
Draait op een kopie in een tijdelijke map; er wordt nooit iets van je echte server aangeraakt. Nodig: php, python3, requests."""
import shutil
import hashlib, io, json, os, pathlib, re, socket, subprocess, sys, tempfile, time, zipfile
import requests

bron = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
BEVEILIGING = "<?php exit; ?>\n"
WEBHOOK = "https://discord.com/api/webhooks/123456789/GeheimeWebhookToken_abc-DEF"
SLEUTEL = "ab12" * 16
totaal = 0

def draai(met_sleutel, sleutel=SLEUTEL, map_=None, hergebruik=False):
    """Start een server; geeft (map, R, stop). Met hergebruik=True op een bestaande map."""
    map_ = map_ or pathlib.Path(tempfile.mkdtemp())
    (map_ / "index.php").write_text(re.sub(r"const BASIS_URL  = '[^']*';", "const BASIS_URL  = '';", bron), encoding="utf-8")
    _s = pathlib.Path(sys.argv[1]).resolve().parent / "src"
    shutil.copytree(_s, map_ / "src", dirs_exist_ok=True) if _s.is_dir() else None
    (map_ / "config.php").write_text("<?php return 'testwachtwoord';") if not hergebruik else None
    (map_ / "sessies").mkdir(exist_ok=True)
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0)); poort = sk.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if k != "ANGSTDROP_SLEUTEL"}
    if met_sleutel: env["ANGSTDROP_SLEUTEL"] = sleutel
    env["PHP_CLI_SERVER_WORKERS"] = "4"
    srv = subprocess.Popen(["php", "-d", "display_errors=1", "-d", "upload_max_filesize=64M", "-d", "post_max_size=64M", "-d", f"session.save_path={map_ / 'sessies'}",
                            "-S", f"127.0.0.1:{poort}", "-t", str(map_)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env=env)
    time.sleep(1)
    return map_, f"http://127.0.0.1:{poort}/", srv

def ok(wat, klopt):
    global totaal
    totaal += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)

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


def data(m): return json.loads((m / "gegevens.php").read_text().split("\n", 1)[1])
def schrijf(m, d): (m / "gegevens.php").write_text(BEVEILIGING + json.dumps(d))
def token(R, s): return re.search(r'name="token" value="(\w+)"', s.get(R).text)[1]
def inloggen(R):
    s = requests.Session(); s.t = token(R, s)
    s.post(R, data={"token": s.t, "actie": "login", "wachtwoord": "testwachtwoord"}); s.t = token(R, s)
    return s
def sharex_sleutel(R, s):
    r = s.post(R, data={"token": s.t, "actie": "sharexupload"}); s.t = token(R, s)
    return json.loads(r.text)["Headers"]["X-Api-Key"]
def sharex_upload(R, sl):
    return requests.post(R, headers={"X-Api-Key": sl}, files={"file": ("sx.txt", b"x")}).status_code

def scenario(met_sleutel):
    naam = "met ANGSTDROP_SLEUTEL" if met_sleutel else "zonder ANGSTDROP_SLEUTEL"
    print(f"\n=== {naam} ===")
    m, R, srv = draai(met_sleutel)
    try:
        s = inloggen(R); d = data(m)
        sl = sharex_sleutel(R, s)
        ok("ShareX-sleutel uit het configbestand werkt voor uploaden", sharex_upload(R, sl) == 200)
        ok("Verkeerde ShareX-sleutel geeft 401", sharex_upload(R, "x" * 48) == 401)
        if met_sleutel:
            ok("ShareX-sleutel staat versleuteld in gegevens.php", d["sleutel"].startswith("enc1:") and sl not in (m / "gegevens.php").read_text())
        else:
            ok("Zonder sleutel blijft hij leesbaar (zoals voorheen)", d["sleutel"] == sl)
        r = s.post(R, data={"token": s.t, "actie": "webhook", "webhook": WEBHOOK}); s.t = token(R, s)
        d = data(m)
        ok("Webhook opgeslagen", d["webhook"] != "")
        if met_sleutel: ok("Webhook staat versleuteld", d["webhook"].startswith("enc1:") and "GeheimeWebhookToken" not in (m / "gegevens.php").read_text())
        ok("Beheer toont de webhook weer leesbaar", WEBHOOK in s.get(R).text)
        # nieuwe sleutel
        oud = sl
        s.post(R, data={"token": s.t, "actie": "nieuwesleutel"}); s.t = token(R, s)
        sl = sharex_sleutel(R, s)
        ok("Nieuwe sleutel werkt, de oude niet meer", sharex_upload(R, sl) == 200 and sharex_upload(R, oud) == 401)
        if met_sleutel: ok("Nieuwe sleutel staat ook versleuteld", data(m)["sleutel"].startswith("enc1:"))

        # 2FA-geheim en een link om te herstellen
        d = data(m); d["totp"] = {"geheim": "JBSWY3DPEHPK3PXP", "laatst": 0}; schrijf(m, d)
        s.post(R, data={"token": s.t, "actie": "maak", "doel": "https://example.com/blijft", "code": "blijft"}); s.t = token(R, s)

        # ---------- Back-up ----------
        z = zipfile.ZipFile(io.BytesIO(s.post(R, data={"token": s.t, "actie": "backup"}).content)); s.t = token(R, s)
        bg = json.loads(z.read("gegevens.php").split(b"\n", 1)[1])
        tekst = z.read("gegevens.php").decode()
        ok("Back-up bevat geen ShareX-sleutel, webhook of 2FA-geheim", not any(k in bg for k in ("sleutel", "webhook", "totp")))
        ok("…ook niet in leesbare vorm", sl not in tekst and "GeheimeWebhookToken" not in tekst and "JBSWY3DPEHPK3PXP" not in tekst)
        ok("De links staan er wel in", "blijft" in bg["links"])
        man = json.loads(z.read("angstdrop-backup.json"))
        ok("Controlelijst klopt met de gegevens in de zip", man["bestanden"]["gegevens.php"]["sha256"] == hashlib.sha256(z.read("gegevens.php")).hexdigest())

        # ---------- Herstel behoudt de geheimen van deze installatie ----------
        voor = {k: data(m)[k] for k in ("sleutel", "webhook", "totp")}
        s.post(R, data={"token": s.t, "actie": "verwijder", "code": "blijft"}); s.t = token(R, s)
        r = herstel_upload_s(R, s, open_zip_bytes(z))
        na = data(m)
        ok("Herstel gelukt: de link is terug", "blijft" in na["links"])
        ok("Sleutel, webhook en 2FA zijn ongewijzigd na herstel", {k: na[k] for k in ("sleutel", "webhook", "totp")} == voor)
        ok("Zelfde ShareX-sleutel werkt nog na herstel", sharex_upload(R, sl) == 200)
        s.t = token(R, s)
        # Een oude back-up met andere geheimen erin mag niets vervangen
        vreemd = json.loads((m / "gegevens.php").read_text().split("\n", 1)[1])
        vreemd.update({"sleutel": "vreemdesleutel", "webhook": "https://discord.com/api/webhooks/1/vreemd", "totp": {}})
        zip2 = maak_backup_zip({"gegevens.php": (BEVEILIGING + json.dumps(vreemd)).encode()})
        herstel_upload_s(R, s, zip2)
        na = data(m)
        ok("Geheimen uit een vreemde back-up worden genegeerd", {k: na[k] for k in ("sleutel", "webhook", "totp")} == voor)
        ok("2FA staat dus nog aan na een herstel", bool(na["totp"].get("geheim")))
        return m
    finally:
        srv.terminate()

def open_zip_bytes(z):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_STORED) as uit:
        for i in z.infolist(): uit.writestr(i.filename, z.read(i.filename))
    return b.getvalue()
def herstel_upload_s(R, s, zipbytes):
    r = s.post(R, data={"token": s.t, "actie": "herstelupload", "bevestig": "ja"}, files={"zip": ("b.zip", zipbytes)}); s.t = token(R, s)
    return r

scenario(False)
m = scenario(True)

# ---------- Sleutel later weg of anders ----------
print("\n=== sleutel verdwijnt of verandert ===")
d = data(m); print("  (opgeslagen sleutel begint met", d["sleutel"][:5] + ")")
map2, R2, srv2 = draai(False, map_=m, hergebruik=True)
try:
    ok("Versleutelde ShareX-sleutel zonder ANGSTDROP_SLEUTEL: niemand komt erin", sharex_upload(R2, d["sleutel"]) == 401 and sharex_upload(R2, "") == 401)
    ok("…ook niet met de versleutelde tekst als sleutel", sharex_upload(R2, d["sleutel"][5:]) == 401)
    dd = data(m); dd["totp"] = {}; schrijf(m, dd)   # 2FA uit, anders is inloggen zonder code niet mogelijk
    s = inloggen(R2)
    ok("Inloggen maakt dan een nieuwe leesbare sleutel", not data(m)["sleutel"].startswith("enc1:") and sharex_upload(R2, data(m)["sleutel"]) == 200)
finally:
    srv2.terminate()
map3, R3, srv3 = draai(True, sleutel="cd34" * 16, map_=m, hergebruik=True)
try:
    d = data(m); d["sleutel"] = "enc1:" + "QUJD" * 20; schrijf(m, d)
    ok("Beschadigde versleutelde sleutel geeft 401", sharex_upload(R3, "QUJD" * 20) == 401)
finally:
    srv3.terminate()

# ---------- Bestaande leesbare geheimen worden bij de eerstvolgende login versleuteld ----------
print("\n=== bestaande installatie, sleutel wordt nu pas ingesteld ===")
m4, R4, srv4 = draai(False)
try:
    inloggen(R4); d = data(m4); d["webhook"] = WEBHOOK; schrijf(m4, d); oud = d["sleutel"]
finally:
    srv4.terminate()
m4, R4, srv4 = draai(True, map_=m4, hergebruik=True)
try:
    inloggen(R4); d = data(m4)
    ok("Na de eerste login met ANGSTDROP_SLEUTEL zijn beide geheimen versleuteld", d["sleutel"].startswith("enc1:") and d["webhook"].startswith("enc1:"))
    ok("De oude ShareX-sleutel blijft gewoon werken", sharex_upload(R4, oud) == 200)
finally:
    srv4.terminate()

print("\nKlaar:", "alles goed" if not totaal else f"{totaal} fout(en)")
sys.exit(1 if totaal else 0)
