#!/usr/bin/env python3
"""Test voor de integriteitscontrole op versleutelde bestanden (SEC-019).
Gebruik: python3 integriteitstest.py /pad/naar/index.php [/pad/naar/oude/index.php]
Met een tweede, oudere index.php (zonder deze functie) wordt ook de overstap van oude bestanden getest.
Draait op een kopie in een tijdelijke map; er wordt nooit iets van je echte server aangeraakt. Nodig: php, python3, requests."""
import shutil
import io, json, os, pathlib, random, re, socket, subprocess, sys, tempfile, time, zipfile
import requests

nieuw_bron = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
oud_bron = pathlib.Path(sys.argv[2]).read_text(encoding="utf-8") if len(sys.argv) > 2 else None
map_ = pathlib.Path(tempfile.mkdtemp())
(map_ / "config.php").write_text("<?php return 'testwachtwoord';")
(map_ / "sessies").mkdir()
SLEUTEL = "ab12" * 16
fouten = 0
def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)

def start(bron):
    (map_ / "index.php").write_text(re.sub(r"const BASIS_URL  = '[^']*';", "const BASIS_URL  = '';", bron), encoding="utf-8")
    _s = pathlib.Path(sys.argv[1]).resolve().parent / "src"
    shutil.copytree(_s, map_ / "src", dirs_exist_ok=True) if _s.is_dir() else None
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0)); poort = sk.getsockname()[1]
    srv = subprocess.Popen(["php", "-d", "display_errors=1", "-d", "upload_max_filesize=64M", "-d", "post_max_size=64M", "-d", f"session.save_path={map_ / 'sessies'}",
                            "-S", f"127.0.0.1:{poort}", "-t", str(map_)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
                           env={**os.environ, "ANGSTDROP_SLEUTEL": SLEUTEL, "PHP_CLI_SERVER_WORKERS": "4"})
    time.sleep(1)
    return f"http://127.0.0.1:{poort}/", srv
def data(): return json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])
def token(R, s): return re.search(r'name="token" value="(\w+)"', s.get(R).text)[1]
def login(R):
    s = requests.Session(); s.t = token(R, s)
    s.post(R, data={"token": s.t, "actie": "login", "wachtwoord": "testwachtwoord"}); s.t = token(R, s)
    return s
def upload(R, s, naam, inhoud, **extra):
    s.post(R, data={"token": s.t, "actie": "upload", **extra}, files=[("bestanden[]", (naam, inhoud))], headers={"X-Ajax": "1"}); s.t = token(R, s)
    return [c for c, i in data()["links"].items() if i.get("naam") == naam][-1]
def schijf(code): return map_ / "bestanden" / data()["links"][code]["bestand"]
def lees(R, code, **kw):
    try:
        r = requests.get(R + "?" + code + "&raw", **kw)
        return r.status_code, r.content, r
    except requests.exceptions.RequestException:
        return "afgebroken", b"", None
def willekeurig(n, zaad): return random.Random(zaad).randbytes(n)

nieuw_R = None
try:
    if oud_bron:
        R, srv = start(oud_bron)
        try:
            s = login(R)
            oud_inhoud = willekeurig(150000, 7)
            c_oud = upload(R, s, "oud.dat", oud_inhoud)
            ok("(oude versie) bestand is versleuteld zonder controle", "iv" in data()["links"][c_oud] and "mac" not in data()["links"][c_oud])
        finally:
            srv.terminate()
    R, srv = start(nieuw_bron)
    s = login(R)
    if oud_bron:
        ok("Oud versleuteld bestand blijft leesbaar in de nieuwe versie", lees(R, c_oud)[1] == oud_inhoud)
        s.post(R, data={"token": s.t, "actie": "versleutel"}); s.t = token(R, s)
        it = data()["links"][c_oud]
        ok("'Versleutel bestaande bestanden' werkt het oude bestand bij naar de nieuwe indeling", it.get("mac") == 1 and it["plen"] == len(oud_inhoud))
        ok("…en de inhoud is identiek", lees(R, c_oud)[1] == oud_inhoud)

    # ---------- Heen en weer, in alle maten ----------
    codes = {}
    for n in (1, 15, 16, 17, 65535, 65536, 65537, 131072, 196608, 200001, 1000003):
        inh = willekeurig(n, n); c = upload(R, s, f"m{n}.dat", inh); codes[n] = (c, inh)
        it = data()["links"][c]
        goed = lees(R, c)[1] == inh and it["mac"] == 1 and it["plen"] == n and schijf(c).stat().st_size == n + -(-n // 65536) * 16
        if not goed: ok(f"Heen en weer met {n} bytes", False)
    ok("Heen en weer in alle maten (1 byte tot 1 MB, rond de blokgrenzen)", fouten == 0)
    ok("Inhoud staat niet leesbaar op schijf", codes[65537][1][:64] not in schijf(codes[65537][0]).read_bytes())
    leeg = upload(R, s, "leeg.txt", b"")
    ok("Leeg bestand: veilig opgeslagen en leest als leeg", data()["links"][leeg].get("plen") == 0 and schijf(leeg).stat().st_size == 0 and lees(R, leeg)[1] == b"")
except Exception as e:
    print("Opstellen mislukt:", repr(e)); fouten += 1; srv.terminate(); sys.exit(1)

try:
    # ---------- Bereiken (Range, voor video spoelen) ----------
    c, inh = codes[1000003]
    rnd = random.Random(1); goed = True
    for _ in range(60):
        a = rnd.randrange(0, len(inh)); b = min(len(inh) - 1, a + rnd.choice([0, 1, 15, 16, 65535, 65536, 70000, 500000]))
        r = requests.get(R + "?" + c + "&raw", headers={"Range": f"bytes={a}-{b}"})
        if r.status_code != 206 or r.content != inh[a:b + 1]: goed = False; print("   mis:", a, b, r.status_code)
    ok("60 willekeurige bereiken over blokgrenzen geven exact de juiste bytes", goed)
    r = requests.get(R + "?" + c + "&raw", headers={"Range": "bytes=-1000"})
    ok("Laatste 1000 bytes (suffixbereik)", r.status_code == 206 and r.content == inh[-1000:])
    r = requests.head(R + "?" + c + "&raw")
    ok("HEAD geeft de leesbare lengte", int(r.headers["Content-Length"]) == len(inh))
    ok("Bereik voorbij het einde wordt geweigerd", requests.get(R + "?" + c + "&raw", headers={"Range": f"bytes={len(inh)}-"}).status_code == 416)

    # ---------- Aanpassingen op schijf worden herkend ----------
    def tamper(naam, n, wijzig, verwacht_alles_fout=True):
        c, inh = codes[n]; pad = schijf(c); orig = pad.read_bytes()
        pad.write_bytes(wijzig(bytearray(orig)))
        try:
            st, body, _ = lees(R, c)
            goed = (st != 200 or body != inh) and (body == b"" or body != inh)
            geen_foute_inhoud = body == b"" or body == inh[:len(body)]   # nooit foute bytes: alleen niets of een afgebroken begin
            ok(f"{naam}: niet als geldig bestand uitgeleverd (status {st})", st != 200 or body != inh and geen_foute_inhoud)
        finally:
            pad.write_bytes(orig)
        ok(f"{naam}: na terugzetten werkt het weer", lees(R, c)[1] == inh)
    def flip(i): 
        def f(b): b[i] ^= 1; return bytes(b)
        return f
    tamper("Eén bit omgedraaid in het eerste blok", 200001, flip(10))
    tamper("Eén bit omgedraaid in een tag", 200001, flip(65536 + 3))
    def tweede_blok_fout(b): b[65552 + 100] ^= 0x80; return bytes(b)
    c, inh = codes[200001]; pad = schijf(c); orig = pad.read_bytes()
    pad.write_bytes(tweede_blok_fout(bytearray(orig)))
    r = requests.get(R + "?" + c + "&raw", headers={"Range": "bytes=0-1000"})
    ok("Aangepast tweede blok: een bereik in het ongeschonden eerste blok werkt nog", r.status_code == 206 and r.content == inh[:1001])
    r = requests.get(R + "?" + c + "&raw", headers={"Range": "bytes=70000-70100"})
    ok("…maar een bereik in het aangepaste blok wordt geweigerd", r.status_code == 500 and r.content[:20] != inh[70000:70020])
    st, body, _ = lees(R, c)
    ok("…en een volledige download levert nooit de foute bytes (afgebroken of fout)", st == "afgebroken" or st == 500 or (body == inh[:len(body)] and len(body) < len(inh)))
    pad.write_bytes(orig)
    tamper("Bestand met één blok ingekort", 200001, lambda b: bytes(b[:3 * (65536 + 16)]))
    tamper("Bestand ingekort met 1 byte", 200001, lambda b: bytes(b[:-1]))
    tamper("Bestand met extra bytes erachter", 200001, lambda b: bytes(b) + b"X")
    def verwissel(b):
        a, c2 = slice(0, 65552), slice(65552, 131104); x = bytes(b[a]); b[a] = b[c2]; b[c2] = x; return bytes(b)
    tamper("Twee blokken verwisseld", 200001, verwissel)
    tamper("Alles op nul gezet", 65537, lambda b: bytes(len(b)))

    # Kopie van een ander (geldig) bestand eroverheen: andere iv, dus ongeldig
    c1, i1 = codes[131072]; c2, i2 = codes[65537]
    orig = schijf(c2).read_bytes(); schijf(c2).write_bytes(schijf(c1).read_bytes())
    ok("Bestand van een ander item eroverheen gezet wordt geweigerd", lees(R, c2)[0] in (500, "afgebroken"))
    schijf(c2).write_bytes(orig)

    # Lengte in de gegevens aanpassen: de controle klopt dan niet meer
    d = data(); orig_d = json.dumps(d)
    d["links"][c2]["plen"] = 1000
    (map_ / "gegevens.php").write_text("<?php exit; ?>\n" + json.dumps(d))
    ok("Aangepaste lengte in gegevens.php wordt geweigerd", lees(R, c2)[0] == 500)
    d = data(); d["links"][c2]["plen"] = codes[65537][1].__len__(); d["links"][c2].pop("mac"); (map_ / "gegevens.php").write_text("<?php exit; ?>\n" + json.dumps(d))
    st, body, _ = lees(R, c2)
    ok("'mac' weghalen om de controle te ontlopen levert alleen onzin op, nooit de inhoud", body != codes[65537][1])
    (map_ / "gegevens.php").write_text("<?php exit; ?>\n" + orig_d)
    ok("Alles werkt weer na terugzetten", lees(R, c2)[1] == codes[65537][1])

    # ---------- Zip, code en album ----------
    a = s.post(R, data={"token": s.t, "actie": "upload", "album": "nieuw", "albumnaam": "Z"}, files=[("bestanden[]", ("z1.dat", willekeurig(150000, 11))), ("bestanden[]", ("z2.dat", willekeurig(90000, 12)))], headers={"X-Ajax": "1"}).json()["album"]; s.t = token(R, s)
    r = requests.get(R + "?" + a + "&zip")
    z = zipfile.ZipFile(io.BytesIO(r.content))
    ok("Zip van een versleuteld album bevat de juiste bestanden en lengtes", z.read("z1.dat") == willekeurig(150000, 11) and z.read("z2.dat") == willekeurig(90000, 12) and z.testzip() is None)
    z1 = [c for c, i in data()["links"].items() if i.get("naam") == "z1.dat"][0]
    orig = schijf(z1).read_bytes(); b = bytearray(orig); b[70000] ^= 1; schijf(z1).write_bytes(bytes(b))
    try:
        r = requests.get(R + "?" + a + "&zip"); bad = False
        try: zipfile.ZipFile(io.BytesIO(r.content)).testzip()
        except Exception: bad = True
        ok("Zip met een aangepast bestand wordt niet als geheel en geldig uitgeleverd", bad or r.status_code != 200)
    except requests.exceptions.RequestException:
        ok("Zip met een aangepast bestand wordt afgebroken", True)
    schijf(z1).write_bytes(orig)

    cc = s.post(R, data={"token": s.t, "actie": "code", "titel": "t.py", "inhoud": "print('hallo')\n" * 50}); s.t = token(R, s)
    kc = [c for c, i in data()["links"].items() if i.get("naam") == "t.py"]
    ok("Code-bestand versleuteld met controle", bool(kc) and data()["links"][kc[0]].get("mac") == 1 and "hallo" in s.post(R, data={"token": s.t, "actie": "haalcode", "code": kc[0]}).text)
    if kc:
        b = bytearray(schijf(kc[0]).read_bytes()); b[5] ^= 1; schijf(kc[0]).write_bytes(bytes(b))
        r = requests.get(R + "?" + kc[0])
        ok("Aangepaste code wordt niet getoond", r.status_code == 500 and "hallo" not in r.text)

    # ---------- Terug naar onversleuteld ----------
    s.t = token(R, s)
    s.post(R, data={"token": s.t, "actie": "ontsleutel"}); s.t = token(R, s)
    c, inh = codes[196608]
    ok("Alles ontsleutelen geeft dezelfde inhoud", "iv" not in data()["links"][c] and lees(R, c)[1] == inh)
finally:
    srv.terminate()
print("\nKlaar:", "alles goed" if not fouten else f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
