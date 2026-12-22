#!/usr/bin/env python3
"""Functietests voor 'Foto's zonder locatie' en 'Korte namen per album'.
Gebruik: python3 -I functietest.py /pad/naar/index.php
Draait op een kopie in een tijdelijke map. Nodig: php, python3, requests, Pillow."""
import shutil
import io, json, os, pathlib, re, socket, subprocess, sys, tempfile, time
import requests
from PIL import Image

bron = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
map_ = pathlib.Path(tempfile.mkdtemp())
(map_ / "index.php").write_text(re.sub(r"const BASIS_URL  = '[^']*';", "const BASIS_URL  = '';", bron), encoding="utf-8")
_s = pathlib.Path(sys.argv[1]).resolve().parent / "src"
shutil.copytree(_s, map_ / "src", dirs_exist_ok=True) if _s.is_dir() else None
(map_ / "config.php").write_text("<?php return 'testwachtwoord';")
(map_ / "sessies").mkdir()
with socket.socket() as s:
    s.bind(("127.0.0.1", 0)); poort = s.getsockname()[1]
server = subprocess.Popen(["php", "-d", "display_errors=1", "-d", f"session.save_path={map_ / 'sessies'}", "-S", f"127.0.0.1:{poort}", "-t", str(map_), str(map_ / "index.php")],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
                          env={**os.environ, "PHP_CLI_SERVER_WORKERS": "4", "ANGSTDROP_SCHONE_LINKS": "1", "ANGSTDROP_SLEUTEL": os.environ.get("TEST_SLEUTEL", "")})
time.sleep(1)
R = f"http://127.0.0.1:{poort}/"
fouten = 0

def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)

def data(): return json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])
def token(s): return re.search(r'name="token" value="(\w+)"', s.get(R).text)[1]
def doe(s, actie, files=None, **v): return s.post(R, data={"token": s.t, "actie": actie, **v}, files=files, headers={"X-Ajax": "1"}, allow_redirects=False)
def opgeslagen(code):
    if os.environ.get("TEST_SLEUTEL"):  # versleuteld: lees het bestand via de app terug
        return requests.get(R + "?" + code + "&voorbeeld").content
    return (map_ / "bestanden" / data()["links"][code]["bestand"]).read_bytes()
def upload(s, naam, inhoud):
    voor = set(data()["links"]); doe(s, "upload", [("bestanden[]", (naam, inhoud))])
    nieuw = [c for c in data()["links"] if c not in voor]
    return nieuw[0] if nieuw else None

try:
    s = requests.Session(); s.t = token(s)
    s.post(R, data={"token": s.t, "actie": "login", "wachtwoord": "testwachtwoord"}); s.t = token(s)

    # ---- testfoto's met locatie
    foto = Image.effect_noise((64, 48), 80).convert("RGB")
    ex = Image.Exif(); ex[0x010F] = "GEHEIMCAMERA"; ex[0x0112] = 6
    gps = ex.get_ifd(0x8825); gps[1] = "N"; gps[2] = (52.0, 22.0, 30.0); gps[3] = "E"; gps[4] = (6.0, 10.0, 5.0)
    ex[0x8825] = gps
    jp = io.BytesIO(); foto.save(jp, "JPEG", exif=ex, quality=90)
    jpeg = jp.getvalue()
    ok("testfoto bevat echt GPS en cameranaam", b"GEHEIMCAMERA" in jpeg and Image.open(io.BytesIO(jpeg)).getexif().get_ifd(0x8825))
    c = upload(s, "met-gps.jpg", jpeg); schoon = opgeslagen(c)
    ok("JPEG: cameranaam weg", b"GEHEIMCAMERA" not in schoon)
    e2 = Image.open(io.BytesIO(schoon)).getexif()
    ok("JPEG: geen GPS meer", not e2.get_ifd(0x8825) and 0x8825 not in e2)
    ok("JPEG: draaiing blijft kloppen", e2.get(0x0112) == 6)
    ok("JPEG: beeld is identiek (geen kwaliteitsverlies)", Image.open(io.BytesIO(schoon)).tobytes() == Image.open(io.BytesIO(jpeg)).tobytes())
    ok("JPEG: gemarkeerd als schoon, grootte klopt", data()["links"][c].get("schoon") is True and data()["links"][c]["grootte"] == len(schoon))
    # Handgemaakte JPEG met XMP en een tweede beeld erachter
    xmp = b"\xff\xe1" + (len(b"http://ns.adobe.com/xap/1.0/\0<x>GEHEIMXMP</x>") + 2).to_bytes(2, "big") + b"http://ns.adobe.com/xap/1.0/\0<x>GEHEIMXMP</x>"
    zonder = io.BytesIO(); foto.save(zonder, "JPEG"); z = zonder.getvalue()
    met = z[:2] + xmp + z[2:] + b"RESTGEHEIM"
    c = upload(s, "xmp.jpg", met); sch = opgeslagen(c)
    ok("JPEG: XMP en data achter het beeld weg", b"GEHEIMXMP" not in sch and b"RESTGEHEIM" not in sch and sch.endswith(b"\xff\xd9"))
    ok("JPEG: nog te openen", Image.open(io.BytesIO(sch)).size == (64, 48))

    pn = io.BytesIO(); pi = foto.copy()
    from PIL.PngImagePlugin import PngInfo
    info = PngInfo(); info.add_text("Comment", "GEHEIMTEKST"); pi.save(pn, "PNG", pnginfo=info, exif=ex)
    png = pn.getvalue()
    ok("testPNG bevat tekst en EXIF", b"GEHEIMTEKST" in png and b"eXIf" in png)
    c = upload(s, "x.png", png); sp = opgeslagen(c)
    ok("PNG: tekst en EXIF weg", b"GEHEIMTEKST" not in sp and b"eXIf" not in sp and b"GEHEIMCAMERA" not in sp)
    ok("PNG: beeld identiek", Image.open(io.BytesIO(sp)).tobytes() == Image.open(io.BytesIO(png)).tobytes())

    wp = io.BytesIO(); foto.save(wp, "WEBP", exif=ex, lossless=True)
    webp = wp.getvalue()
    ok("testWebP bevat EXIF", b"EXIF" in webp and b"GEHEIMCAMERA" in webp)
    c = upload(s, "x.webp", webp); sw = opgeslagen(c)
    ok("WebP: EXIF weg", b"EXIF" not in sw and b"GEHEIMCAMERA" not in sw)
    ok("WebP: beeld identiek en RIFF-grootte klopt", Image.open(io.BytesIO(sw)).tobytes() == Image.open(io.BytesIO(webp)).tobytes() and int.from_bytes(sw[4:8], "little") == len(sw) - 8)

    tekst = b"gewoon tekst, geen foto\n"
    c = upload(s, "n.txt", tekst)
    ok("Geen foto: onaangeroerd", (os.environ.get("TEST_SLEUTEL") or opgeslagen(c) == tekst) and "schoon" not in data()["links"][c])
    kapot = b"\xff\xd8\xff\xe1\x00\x10abc"
    ok("Kapotte JPEG: geweigerd, geen restant", upload(s, "k.jpg", kapot) is None and not [f for f in (map_ / "bestanden").iterdir() if f.suffix in (".tmp",)])
    grote = io.BytesIO(); Image.effect_noise((900, 900), 120).convert("RGB").save(grote, "JPEG", quality=95, exif=ex)
    c = upload(s, "groot.jpg", grote.getvalue())
    ok("Grote JPEG (meer dan 64 KB) blijft heel", c is not None and Image.open(io.BytesIO(opgeslagen(c))).tobytes() == Image.open(io.BytesIO(grote.getvalue())).tobytes())

    # ---- uitzetten en bestaande foto's opschonen
    doe(s, "exifmodus", exif="uit")
    c = upload(s, "oud.jpg", jpeg)
    ok("Uit: foto blijft ongewijzigd", opgeslagen(c) == jpeg and "schoon" not in data()["links"][c])
    r = doe(s, "exifschoon")
    ok("Bestaande foto opgeschoond", b"GEHEIMCAMERA" not in opgeslagen(c) and data()["links"][c].get("schoon") is True)
    ok("Geen losse restbestanden", not list((map_ / "bestanden").glob("*.tmp")))
    doe(s, "exifmodus", exif="altijd")
    ok("Instelling terug op altijd", data()["exif"] == "altijd")

    # ---- korte namen
    r = doe(s, "albummaken", albumnaam="Zomer"); album = r.json()["album"]
    doe(s, "alias", code=album, alias="Zomer-2026")
    ok("Alias opgeslagen (kleine letters)", data()["links"][album].get("alias") == "zomer-2026")
    ok("/zomer-2026 opent het album", "Zomer" in requests.get(R + "zomer-2026").text and requests.get(R + "zomer-2026").status_code == 200)
    ok("/?zomer-2026 werkt ook", requests.get(R + "?zomer-2026").status_code == 200)
    ok("Oude code werkt nog", requests.get(R + "?" + album).status_code == 200)
    ok("Onbekende naam geeft 404", requests.get(R + "bestaat-niet").status_code == 404)
    ok("Rare paden geven 404", requests.get(R + "robots.txt").status_code == 404)
    r = doe(s, "albummaken", albumnaam="Tweede"); album2 = r.json()["album"]
    doe(s, "alias", code=album2, alias="zomer-2026")
    ok("Dubbele naam geweigerd", "alias" not in data()["links"][album2])
    for slecht in ["ab", "Mét ruimte", "index", "bestanden", "a/b", "-x-"]:
        doe(s, "alias", code=album2, alias=slecht)
    ok("Ongeldige en gereserveerde namen geweigerd", "alias" not in data()["links"][album2])
    doe(s, "alias", code=album2, alias=album)
    ok("Naam gelijk aan bestaande code geweigerd", "alias" not in data()["links"][album2])
    # Korte naam tonen in de beheerpagina
    pagina = s.get(R).text
    ok("Beheerpagina toont korte link", "/zomer-2026" in pagina)
    # Wachtwoord op album blijft werken via de korte naam
    doe(s, "beveilig", code=album, linkwachtwoord="geheim123")
    pb = requests.get(R + "zomer-2026")
    ok("Beveiligd album vraagt wachtwoord via korte naam", pb.status_code in (200, 401) and "geheim" not in pb.text.lower().replace("wachtwoord", ""))
    doe(s, "alias", code=album, alias="")
    ok("Alias verwijderen", "alias" not in data()["links"][album] and requests.get(R + "zomer-2026").status_code == 404)

    # ---- gedeelde map met korte naam, uploaden via /naam
    voor = set(data()["links"]); doe(s, "inbox", naam="Inzendingen", aantal="5", dagen="1")
    nieuw = [c for c in data()["links"] if c not in voor and data()["links"][c].get("inbox")]
    if nieuw:
        mapcode = nieuw[0]; doe(s, "alias", code=mapcode, alias="inzenden")
        r = requests.post(R + "inzenden", files=[("inzending[]", ("t.jpg", jpeg))], headers={"X-Ajax": "1"})
        ok("Uploaden via /inzenden werkt en foto is opgeschoond", r.status_code == 200 and any(b"GEHEIMCAMERA" not in (map_ / "bestanden" / l["bestand"]).read_bytes() for l in data()["links"].values() if l.get("map") == mapcode))
        ok("Geen foutmelding in gegevens", "Fatal" not in requests.get(R + "inzenden").text)
finally:
    server.terminate()
print("\nKlaar:", "alles goed" if not fouten else f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
