#!/usr/bin/env python3
"""Tests voor de wrapped van de AngstDrop-bot: Last.fm-client, cijfers, kaart, planning en het commando /wrapped.
Gebruik: python3 -I wrappedbottest.py /pad/naar/index.php /pad/naar/bot-map
Nodig: php, python3, requests, discord.py, aiohttp, pillow. Er wordt niets naar Discord of Last.fm gestuurd."""
import asyncio, io, json, os, pathlib, re, shutil, socket, subprocess, sys, tempfile, time
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo
import requests
from aiohttp import web
from PIL import Image

bron = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
sys.path.insert(0, sys.argv[2])
map_ = pathlib.Path(tempfile.mkdtemp())
(map_ / "index.php").write_text(re.sub(r"const BASIS_URL  = '[^']*';", "const BASIS_URL  = '';", bron), encoding="utf-8")
_s = pathlib.Path(sys.argv[1]).resolve().parent / "src"
shutil.copytree(_s, map_ / "src", dirs_exist_ok=True) if _s.is_dir() else None
(map_ / "config.php").write_text("<?php return 'testwachtwoord';")
(map_ / "sessies").mkdir()
with socket.socket() as s:
    s.bind(("127.0.0.1", 0)); poort = s.getsockname()[1]
server = subprocess.Popen(["php", "-d", f"session.save_path={map_ / 'sessies'}", "-S", f"127.0.0.1:{poort}", "-t", str(map_)],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env={**os.environ, "PHP_CLI_SERVER_WORKERS": "4"})
time.sleep(1)
R = f"http://127.0.0.1:{poort}/"
fouten = 0
def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)

adm = requests.Session()
tok = lambda: re.search(r'name="token" value="(\w+)"', adm.get(R).text)[1]
t = tok(); adm.post(R, data={"token": t, "actie": "login", "wachtwoord": "testwachtwoord"}); t = tok()
def sleutel(naam, rechten):
    global t
    r = adm.post(R, data={"token": t, "actie": "apinieuw", "botnaam": naam, "rechten[]": rechten}); t = tok()
    return re.search(r"(adk_[0-9a-f]{48})", r.text)[1]
volle = sleutel("Wrapped-bot", ["uploaden", "lezen", "verwijderen"])
alleen_uploaden = sleutel("Alleen uploaden", ["uploaden"])
def limieten_wissen(): (map_ / "limieten.php").write_text("<?php exit; ?>\n[]")

import discord
from angstdrop_api import AngstDrop, AngstDropFout
import angstdrop_bot as b
import lastfm as lf
import wrapped as w

TZ = ZoneInfo("Europe/Amsterdam")
NU = datetime(2026, 12, 13, 20, 0, tzinfo=TZ)
TOT, VAN = int(NU.timestamp()), int((NU - timedelta(days=7)).timestamp())
GELUKT_TEKEN = b"\x89PNG\r\n\x1a\n"

# ---------- Een nagemaakte Last.fm ----------
class FakeLastFm:
    def __init__(self):
        self.scrobbles = []          # nieuwste eerst: dicts met artiest, nummer, album, uts, cover
        self.modus = "normaal"       # normaal | fout6 | fout10 | fout29 | fout8_eenmaal | http500 | kapot | enkel
        self.verzoeken = []
        self.nowplaying = False
    async def handler(self, aanvraag):
        q = dict(aanvraag.query)
        self.verzoeken.append(q)
        if self.modus == "fout6": return web.json_response({"error": 6, "message": "User not found"})
        if self.modus == "fout10": return web.json_response({"error": 10, "message": "Invalid API key"})
        if self.modus == "fout29": return web.json_response({"error": 29, "message": "Rate limit exceeded"})
        if self.modus == "fout8_eenmaal":
            self.modus = "normaal"
            return web.json_response({"error": 8, "message": "Operation failed"})
        if self.modus == "http500": return web.Response(status=500, text="kapot")
        if self.modus == "kapot": return web.Response(text="geen json{{", content_type="text/plain")
        lijst = [s for s in self.scrobbles if int(q["from"]) <= s["uts"] <= int(q["to"])]
        per = int(q.get("limit", 50)); pagina = int(q.get("page", 1))
        stuk = lijst[(pagina - 1) * per: pagina * per]
        tracks = [{"artist": {"mbid": "", "#text": s["artiest"]}, "name": s["nummer"], "album": {"mbid": "", "#text": s["album"]},
                   "image": [{"size": "small", "#text": ""}, {"size": "extralarge", "#text": s["cover"]}] if s["cover"] else [],
                   "date": {"uts": str(s["uts"]), "#text": "x"}} for s in stuk]
        if self.nowplaying and pagina == 1:
            tracks.insert(0, {"artist": {"#text": "Nu bezig"}, "name": "Speelt nu", "@attr": {"nowplaying": "true"}, "album": {"#text": ""}, "image": []})
        if self.modus == "enkel" and len(tracks) >= 1:
            tracks = tracks[0]
        return web.json_response({"recenttracks": {"track": tracks, "@attr": {"user": "x", "page": str(pagina), "perPage": str(per),
                                                                           "totalPages": str(max(1, -(-len(lijst) // per))), "total": str(len(lijst))}}})

def maak_scrobbles(n, seed=1, lo=None, hi=None):
    import random
    r = random.Random(seed)
    kunst = [("Kendrick Lamar", ["Not Like Us", "luther", "squabble up"]), ("Daft Punk", ["Instant Crush", "Get Lucky"]), ("Joost", ["Europapa"]),
             ("Bon Iver", ["Holocene"]), ("The Weeknd", ["Blinding Lights"])]
    uit = []
    for _ in range(n):
        a, ts = r.choices(kunst, weights=[6, 3, 1, 1, 2])[0]
        uit.append({"artiest": a, "nummer": r.choice(ts), "album": "Album " + a.split()[0], "uts": r.randint(lo or VAN + 1, hi or TOT - 1), "cover": ""})
    return sorted(uit, key=lambda x: -x["uts"])

async def start_fake(fake):
    app = web.Application(); app.router.add_get("/", fake.handler)
    runner = web.AppRunner(app); await runner.setup()
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0)); p = sk.getsockname()[1]
    site = web.TCPSite(runner, "127.0.0.1", p); await site.start()
    return runner, f"http://127.0.0.1:{p}/"

def ia(user_id=1):
    x = SimpleNamespace(user=SimpleNamespace(id=user_id, roles=[]), response=SimpleNamespace(), followup=SimpleNamespace())
    x.response.defer = AsyncMock(); x.response.send_message = AsyncMock(); x.response.is_done = MagicMock(return_value=False)
    x.followup.send = AsyncMock()
    return x

async def test():
    fake = FakeLastFm(); runner, basis = await start_fake(fake)
    GEHEIME_SLEUTEL = "lfmsleutel1234567890abcdef12345678"
    client = lf.LastFm(GEHEIME_SLEUTEL, "marco", basis=basis)

    # ---------- Last.fm-client ----------
    fake.scrobbles = maak_scrobbles(450)
    fake.nowplaying = True
    lijst, totaal = await client.scrobbles(VAN, TOT)
    ok("Alle 450 scrobbles over 3 pagina's opgehaald", len(lijst) == 450 and totaal == 450)
    ok("Nummer dat nu speelt wordt overgeslagen", all(x["nummer"] != "Speelt nu" for x in lijst))
    ok("Aanvraag bevat sleutel, gebruiker, json, van en tot", all(k in fake.verzoeken[0] for k in ("api_key", "user", "format", "from", "to", "method")) and fake.verzoeken[0]["format"] == "json")
    ok("Er zijn 3 aanvragen gedaan (200 per pagina)", len(fake.verzoeken) == 3 and fake.verzoeken[0]["limit"] == "200")
    fake.verzoeken.clear()
    lijst, totaal = await client.scrobbles(VAN, TOT, maximum=250)
    ok("Maximum kapt af maar het totaal blijft bekend", len(lijst) == 250 and totaal == 450)
    ok("Afkappen stopt met ophalen (2 pagina's)", len(fake.verzoeken) == 2)
    c = lf.luistercijfers(lijst, VAN, TOT, TZ, totaal)
    ok("Cijfers weten dat de lijst is afgekapt", c["afgekapt"] is True and c["totaal"] == 450 and c["geteld"] == 250)
    fake.nowplaying = False
    fake.verzoeken.clear()
    ok("aantal() geeft het totaal met één aanvraag (limit=1)", await client.aantal(VAN, TOT) == 450 and fake.verzoeken[0]["limit"] == "1")
    ok("Leeg tijdvak: 0", await client.aantal(TOT + 100, TOT + 200) == 0)
    fake.scrobbles = maak_scrobbles(1)
    fake.modus = "enkel"
    lijst, totaal = await client.scrobbles(VAN, TOT)
    ok("Eén nummer als los object (geen lijst) werkt", len(lijst) == 1 and totaal == 1)
    fake.modus = "normaal"
    for modus, deel in (("fout6", "gebruikersnaam"), ("fout10", "API-sleutel"), ("fout29", "te veel verzoeken")):
        fake.modus = modus
        try: await client.scrobbles(VAN, TOT); ok(f"Fout {modus} geeft LastFmFout", False)
        except lf.LastFmFout as e: ok(f"Fout {modus} geeft een Nederlandse melding", deel.lower() in e.tekst.lower() and GEHEIME_SLEUTEL not in e.tekst)
    fake.modus = "kapot"
    try: await client.scrobbles(VAN, TOT); ok("Kapot antwoord geeft LastFmFout", False)
    except lf.LastFmFout as e: ok("Kapot antwoord geeft LastFmFout", GEHEIME_SLEUTEL not in e.tekst)
    fake.modus = "http500"; fake.verzoeken.clear()
    try: await client.scrobbles(VAN, TOT); ok("Serverfout geeft LastFmFout", False)
    except lf.LastFmFout as e: ok("Serverfout wordt 3 keer geprobeerd en geeft LastFmFout", len(fake.verzoeken) == 3 and "niet bereikbaar" in e.tekst)
    fake.modus = "fout8_eenmaal"; fake.scrobbles = maak_scrobbles(5)
    lijst, _ = await client.scrobbles(VAN, TOT)
    ok("Tijdelijke fout 8 wordt opnieuw geprobeerd en lukt dan", len(lijst) == 5)
    dood = lf.LastFm("x", "y", basis="http://127.0.0.1:9/")
    try: await dood.aantal(VAN, TOT); ok("Geen verbinding geeft LastFmFout", False)
    except lf.LastFmFout as e: ok("Geen verbinding geeft LastFmFout", "verbinding" in e.tekst.lower())
    await dood.sluit()

    # ---------- Cijfers ----------
    fake.modus = "normaal"
    sc = maak_scrobbles(300, seed=7)
    c = lf.luistercijfers(sc, VAN, TOT, TZ, 300)
    from collections import Counter
    top = Counter((s["nummer"], s["artiest"]) for s in sc).most_common(1)[0]
    ok("Top-nummer klopt met nateld", (c["top_nummers"][0]["nummer"], c["top_nummers"][0]["artiest"], c["top_nummers"][0]["aantal"]) == (top[0][0], top[0][1], top[1]))
    ok("Top-artiest klopt met nateld", c["top_artiesten"][0]["artiest"] == Counter(s["artiest"] for s in sc).most_common(1)[0][0])
    ok("Totaal en unieke aantallen kloppen", c["totaal"] == 300 and c["uniek_artiesten"] == len({s["artiest"] for s in sc}) and c["uniek_nummers"] == len({(s["nummer"], s["artiest"]) for s in sc}))
    ok("Per dag: som is het totaal en elke dag in de periode staat erin", sum(n for _, n in c["per_dag"]) == 300 and len(c["per_dag"]) == 8)
    grens = datetime(2026, 12, 13, 23, 30, tzinfo=TZ)
    c2 = lf.luistercijfers([{"artiest": "A", "nummer": "n", "album": "", "uts": int(grens.timestamp()), "cover": ""}], int((grens - timedelta(days=1)).timestamp()), int(grens.timestamp()) + 60, TZ)
    ok("Dag wordt in jouw tijdzone bepaald (23:30 blijft 13 dec)", dict(c2["per_dag"])[grens.date()] == 1 and c2["drukste_dagdeel"] == "avond")
    nacht = [{"artiest": "A", "nummer": "n", "album": "", "uts": int(datetime(2026, 12, 12, 2, 0, tzinfo=TZ).timestamp()) + i, "cover": ""} for i in range(10)]
    ok("Nachtaandeel en dagdeel kloppen", lf.luistercijfers(nacht, VAN, TOT, TZ)["nacht_aandeel"] == 1.0 and lf.luistercijfers(nacht, VAN, TOT, TZ)["drukste_dagdeel"] == "nacht")
    leeg = lf.luistercijfers([], VAN, TOT, TZ, 0)
    ok("Lege periode geeft nullen zonder fouten", leeg["totaal"] == 0 and leeg["top_nummers"] == [] and leeg["drukste_dag"] is None and leeg["cover"] == "")
    metcover = [{"artiest": "A", "nummer": "n", "album": "x", "uts": 5, "cover": ""}, {"artiest": "A", "nummer": "n", "album": "x", "uts": 4, "cover": "https://lastfm.freetls.fastly.net/i/u/300x300/abc.jpg"}]
    ok("Hoes komt van een scrobble van het top-nummer die er een heeft", lf.luistercijfers(metcover, 0, 10, TZ)["cover"].endswith("abc.jpg"))

    # ---------- Kleine hulpfuncties ----------
    ok("verschil: meer, procent", w.verschil(312, 260, 7) == "↑ 20% meer dan vorige week")
    ok("verschil: minder, procent", w.verschil(100, 200, 7) == "↓ 50% minder dan vorige week")
    ok("verschil: kleine aantallen in absolute getallen", w.verschil(7, 4, 7) == "↑ 3 meer dan vorige week")
    ok("verschil: gelijk", w.verschil(10, 10, 7).startswith("Net zoveel"))
    ok("verschil: niets te vergelijken", w.verschil(0, 0, 7) is None and w.verschil(5, None, 7) is None)
    ok("verschil noemt 'periode' bij andere lengtes", "vorige periode" in w.verschil(30, 20, 14))
    ok("Getallen met punt als duizendtal", w.getal(1234567) == "1.234.567")
    ok("Grootte met komma", w.grootte(1536 * 1024) == "1,5 MB" and w.grootte(10) == "10 B")
    ok("Datumbereik binnen en over maanden", w.datumbereik(datetime(2026, 12, 7), datetime(2026, 12, 13)) == "7 – 13 dec" and w.datumbereik(datetime(2026, 11, 28), datetime(2026, 12, 5)) == "28 nov – 5 dec")
    ok("Cover alleen van https en van Last.fm", await w.haal_cover("http://lastfm.freetls.fastly.net/a.jpg") is None and await w.haal_cover("https://evil.example/a.jpg") is None
       and await w.haal_cover("https://lastfm.freetls.fastly.net.evil.example/a.jpg") is None and await w.haal_cover("") is None and await w.haal_cover("file:///etc/passwd") is None)
    ok("Onbereikbare hoes geeft None, geen fout", await w.haal_cover("https://localhost:9/a.jpg", hosts=("localhost",)) is None)

    # ---------- Kaarten tekenen ----------
    def server_cijfers(**kw):
        up = {"totaal": 23, "per_soort": {"afbeelding": 14, "video": 2, "audio": 0, "bestand": 3, "code": 1, "link": 2, "album": 1, "muziek": 0, "map": 0}, "grootte": 157286400, "via_bot": 5}
        d = {"dagen": 7, "uploads": up, "vorige": {"totaal": 15, "volledig": True, "per_soort": {}, "grootte": 0}, "kliks": {"periode": 148, "vorige": 120},
             "populairste": {"naam": "schermafbeelding.png", "kliks": 37, "code": "x", "soort": "afbeelding", "url": ""}, "drukste_dag": {"datum": "2026-12-11", "uploads": 9},
             "volledig": True, "sinds": "2026-12-01T10:00:00+01:00"}
        d.update(kw); return d
    def teken(**kw):
        a = dict(muziek=lf.luistercijfers(sc, VAN, TOT, TZ, 300), vorige_aantal=260, server=server_cijfers(), dagen=7, van=NU - timedelta(days=7), tot=NU)
        a.update(kw); png = w.teken_kaart(**a); im = Image.open(io.BytesIO(png)); im.load(); return png, im
    png, im = teken()
    ok("Adres onderaan de kaart is instelbaar en een te lang adres breekt niets", teken(adres="deel.example.com")[0] != png and teken(adres="x" * 80)[0] == png)
    ok("Kaart met alles: geldige PNG van 1080 breed", png.startswith(GELUKT_TEKEN) and im.size[0] == 1080 and 1500 < im.size[1] < 3600)
    _, im2 = teken(server=None); _, im3 = teken(muziek=None, vorige_aantal=None)
    ok("Kaart met alleen muziek en alleen uploads zijn korter", im2.size[1] < im.size[1] and im3.size[1] < im.size[1])
    try: w.teken_kaart(muziek=None, vorige_aantal=None, server=None, dagen=7, van=NU, tot=NU); ok("Zonder cijfers geen kaart", False)
    except ValueError: ok("Zonder cijfers geen kaart", True)
    lang = "Een heel erg lange titel van een nummer die nooit op één regel past en daarom moet worden afgebroken " * 3
    gek = [{"artiest": "Ünïcødé 日本語 🎵 " * 8, "nummer": lang, "album": "x", "uts": VAN + 100 + i, "cover": ""} for i in range(40)]
    _, im4 = teken(muziek=lf.luistercijfers(gek, VAN, TOT, TZ, 40))
    ok("Extreem lange en vreemde namen geven een kaart zonder fout", im4.size[0] == 1080)
    _, im5 = teken(muziek=lf.luistercijfers([], VAN, TOT, TZ, 0), server=server_cijfers(uploads={"totaal": 0, "per_soort": {k: 0 for k in w.SOORT_NAMEN}, "grootte": 0, "via_bot": 0}, populairste=None))
    ok("Een lege week geeft een kaart", im5.size[0] == 1080)
    groot = server_cijfers(); groot["uploads"] = {"totaal": 1234567, "per_soort": {k: 123456 for k in w.SOORT_NAMEN}, "grootte": 5 * 1024 ** 4, "via_bot": 1}
    _, im6 = teken(server=groot, muziek=lf.luistercijfers(sc, VAN, TOT, TZ, 1234567))
    ok("Enorme getallen passen op de kaart", im6.size[0] == 1080)
    _, im7 = teken(dagen=30, van=NU - timedelta(days=30))
    ok("Kaart voor 30 dagen werkt (titel en dagbalken)", im7.size[0] == 1080)
    onvolledig = server_cijfers(volledig=False, sinds="2026-12-10T08:00:00+01:00")
    _, im8 = teken(server=onvolledig); _, im9 = teken(server=server_cijfers())
    ok("Onvolledige uploadcijfers krijgen een opmerking onderaan (kaart is hoger)", im8.size[1] > im9.size[1])
    # Hoes echt gebruiken
    plaatje = io.BytesIO(); Image.effect_noise((300, 300), 60).convert("RGB").save(plaatje, "JPEG")
    _, im10 = teken(cover=plaatje.getvalue()); _, im11 = teken(cover=b"geen plaatje")
    ok("Echte hoes en kapotte hoes geven allebei een kaart", im10.size == im11.size)
    ok("Titels: fotograaf en trouwe fan bij deze cijfers", w.bepaal_titels(lf.luistercijfers(sc, VAN, TOT, TZ, 300), server_cijfers()) == ["Fotograaf", "Trouwe fan"])
    ok("Titels: niets bij bijna geen activiteit", w.bepaal_titels(lf.luistercijfers([], VAN, TOT, TZ, 0), server_cijfers(uploads={"totaal": 1, "per_soort": {"afbeelding": 1}, "grootte": 0, "via_bot": 0})) == [])
    ok("Samenvatting noemt aantallen en uploads", all(x in w.samenvatting(lf.luistercijfers(sc, VAN, TOT, TZ, 300), server_cijfers(), 260, 7) for x in ("**300**", "14 afbeeldingen", "**23**")))
    ok("Samenvatting zonder bron laat die weg", "🎧" not in w.samenvatting(None, server_cijfers(), None, 7) and "📤" not in w.samenvatting(lf.luistercijfers(sc, VAN, TOT, TZ, 300), None, 260, 7))

    # ---------- Planning ----------
    def dt(*a): return datetime(*a, tzinfo=TZ)
    zo20 = lambda nu: w.laatste_moment(nu, 6, 20)
    ok("Laatste zondag 20:00 vanaf maandag", zo20(dt(2026, 12, 14, 9, 0)) == dt(2026, 12, 13, 20, 0))
    ok("Op zondag 19:59 is het nog vorige week", zo20(dt(2026, 12, 13, 19, 59)) == dt(2026, 12, 6, 20, 0))
    ok("Op zondag 20:00 precies is het deze week", zo20(dt(2026, 12, 13, 20, 0)) == dt(2026, 12, 13, 20, 0))
    ok("Tijd blijft 20:00 lokaal over de zomertijd heen", zo20(dt(2026, 3, 30, 10, 0)) == dt(2026, 3, 29, 20, 0) and zo20(dt(2026, 10, 26, 10, 0)) == dt(2026, 10, 25, 20, 0))
    ok("Te vroeg: niets versturen", w.moet_versturen(dt(2026, 12, 13, 19, 59), None, 6, 20) is None)
    ok("Op tijd: versturen", w.moet_versturen(dt(2026, 12, 13, 20, 0), None, 6, 20) == dt(2026, 12, 13, 20, 0))
    ok("Gemist maar binnen de speling: inhalen", w.moet_versturen(dt(2026, 12, 14, 2, 0), None, 6, 20) == dt(2026, 12, 13, 20, 0))
    ok("Veel te laat (na de speling): niet meer versturen", w.moet_versturen(dt(2026, 12, 14, 15, 0), None, 6, 20) is None)
    ok("Al verstuurd voor dit moment: niets", w.moet_versturen(dt(2026, 12, 13, 21, 0), dt(2026, 12, 13, 20, 0), 6, 20) is None)
    ok("Vorige week verstuurd: nu weer", w.moet_versturen(dt(2026, 12, 13, 21, 0), dt(2026, 12, 6, 20, 0), 6, 20) == dt(2026, 12, 13, 20, 0))
    ok("Weekdagnamen", w.WEEKDAGEN["zondag"] == 6 and w.WEEKDAGEN["ma"] == 0 and w.WEEKDAGEN["vrijdag"] == 4)

    staat = map_ / "staat.txt"
    verstuurd = []
    async def bouw(dagen): verstuurd.append(("gebouwd", dagen)); return w.Resultaat("tekst", b"png")
    async def stuur(r): verstuurd.append(("verstuurd", r.tekst))
    wk = w.Wekelijks(bouw, stuur, TZ, 6, 20, staat)
    ok("Voor het tijdstip gebeurt er niets", await wk.controleer(dt(2026, 12, 13, 19, 0)) is False and verstuurd == [])
    ok("Op het tijdstip wordt verstuurd", await wk.controleer(dt(2026, 12, 13, 20, 0)) is True and verstuurd == [("gebouwd", 7), ("verstuurd", "tekst")])
    ok("Een minuut later niet nog eens", await wk.controleer(dt(2026, 12, 13, 20, 1)) is False and len(verstuurd) == 2)
    ok("Staat is opgeslagen", staat.is_file() and w.Wekelijks(bouw, stuur, TZ, 6, 20, staat).laatst() == dt(2026, 12, 13, 20, 0))
    wk2 = w.Wekelijks(bouw, stuur, TZ, 6, 20, staat)
    ok("Na een herstart van de bot niet dubbel", await wk2.controleer(dt(2026, 12, 13, 20, 30)) is False and len(verstuurd) == 2)
    ok("Volgende week weer", await wk2.controleer(dt(2026, 12, 20, 20, 0)) is True and len(verstuurd) == 4)
    staat.write_text("rommel")
    wk3 = w.Wekelijks(bouw, stuur, TZ, 6, 20, staat)
    ok("Kapotte staat telt als nooit verstuurd", wk3.laatst() is None)
    staat.unlink()
    pogingen = {"n": 0}
    async def bouw_kapot(dagen):
        pogingen["n"] += 1
        if pogingen["n"] < 3: raise lf.LastFmFout("storing")
        return w.Resultaat("t", b"p")
    wk4 = w.Wekelijks(bouw_kapot, stuur, TZ, 6, 20, staat)
    ok("Mislukte poging: nog niet verstuurd", await wk4.controleer(dt(2026, 12, 13, 20, 0)) is False and not staat.exists())
    ok("Binnen 10 minuten geen nieuwe poging", await wk4.controleer(dt(2026, 12, 13, 20, 5)) is False and pogingen["n"] == 1)
    ok("Na 10 minuten tweede poging", await wk4.controleer(dt(2026, 12, 13, 20, 11)) is False and pogingen["n"] == 2)
    ok("Derde poging lukt en slaat op", await wk4.controleer(dt(2026, 12, 13, 20, 22)) is True and staat.is_file())
    pogingen["n"] = -100
    staat.unlink()
    wk5 = w.Wekelijks(bouw_kapot, stuur, TZ, 6, 20, staat)
    for minuut in (0, 11, 22, 33, 44):
        await wk5.controleer(dt(2026, 12, 13, 20, minuut))
    ok("Na 3 mislukte pogingen wordt het opgegeven voor deze week", pogingen["n"] == -97)
    async def stuur_kapot(r): raise discord.Forbidden(SimpleNamespace(status=403, reason="x"), "geen rechten")
    wk6 = w.Wekelijks(bouw, stuur_kapot, TZ, 6, 20, map_ / "andere.txt")
    ok("Als versturen mislukt (geen rechten) wordt de week niet als verstuurd bewaard", await wk6.controleer(dt(2026, 12, 13, 20, 0)) is False and not (map_ / "andere.txt").exists())
    wk7 = w.Wekelijks(bouw, stuur, TZ, 6, 20, map_ / "map-bestaat-niet" / "staat.txt")
    ok("Staat die niet bewaard kan worden leidt niet tot dubbel versturen", await wk7.controleer(dt(2026, 12, 13, 20, 0)) is True and await wk7.controleer(dt(2026, 12, 13, 20, 1)) is False)

    # ---------- Instellingen ----------
    basis_cfg = {"DISCORD_TOKEN": "x", "ANGSTDROP_URL": R, "ANGSTDROP_KEY": volle}
    c0 = b.Instellingen(dict(basis_cfg)); c0.controleer()
    ok("Standaard: geen Last.fm, geen wekelijkse post, Amsterdam, zondag 20:00", not c0.lastfm_aan and c0.wrapped_kanaal == 0 and c0.tijdzone == "Europe/Amsterdam" and c0.wrapped_dag == 6 and c0.wrapped_uur == 20)
    def moet_stoppen(extra, deel):
        try: b.Instellingen({**basis_cfg, **extra}).controleer(); return False
        except SystemExit as e: return deel in str(e)
    ok("Alleen LASTFM_KEY zonder gebruiker stopt", moet_stoppen({"LASTFM_KEY": "abc"}, "allebei"))
    ok("Placeholder voor Last.fm stopt", moet_stoppen({"LASTFM_KEY": "PLAK_HIER", "LASTFM_GEBRUIKER": "marco"}, "LASTFM"))
    ok("Onbekende tijdzone stopt", moet_stoppen({"TIJDZONE": "Mars/Olympus"}, "TIJDZONE"))
    ok("Onbekende weekdag stopt (als er een kanaal is)", moet_stoppen({"WRAPPED_KANAAL": "123", "WRAPPED_DAG": "someday"}, "WRAPPED_DAG"))
    ok("Uur buiten 0-23 stopt (als er een kanaal is)", moet_stoppen({"WRAPPED_KANAAL": "123", "WRAPPED_UUR": "24"}, "WRAPPED_UUR"))
    ok("Rare weekdag zonder kanaal is geen probleem", not moet_stoppen({"WRAPPED_DAG": "someday"}, "x"))
    c1 = b.Instellingen({**basis_cfg, "LASTFM_KEY": "k", "LASTFM_GEBRUIKER": "m", "WRAPPED_KANAAL": "99", "WRAPPED_DAG": "vrijdag", "WRAPPED_UUR": "9"}); c1.controleer()
    ok("Volledige wrapped-instellingen worden gelezen", c1.lastfm_aan and c1.wrapped_kanaal == 99 and c1.wrapped_dag == 4 and c1.wrapped_uur == 9)
    ok("Onzin in WRAPPED_KANAAL wordt 0 in plaats van een crash", b.Instellingen({**basis_cfg, "WRAPPED_KANAAL": "abc"}).wrapped_kanaal == 0)

    # ---------- Het commando /wrapped met een echte AngstDrop-server ----------
    cfg = b.Instellingen({**basis_cfg, "TOEGESTANE_GEBRUIKERS": "1", "LASTFM_KEY": GEHEIME_SLEUTEL, "LASTFM_GEBRUIKER": "marco"})
    bot = b.Bot(cfg, AngstDrop(R, volle)); b.bouw(bot)
    bot.lastfm = lf.LastFm(GEHEIME_SLEUTEL, "marco", basis=basis)
    ok("/wrapped is geregistreerd", "wrapped" in {c.name for c in bot.tree.get_commands()})
    nu_echt = int(time.time())   # /wrapped kijkt vanaf het echte 'nu'
    fake.scrobbles = maak_scrobbles(120, seed=3, lo=nu_echt - 6 * 86400, hi=nu_echt - 120); fake.modus = "normaal"
    for naam, inhoud, mime in (("een.txt", b"hallo", "text/plain"), ("twee.txt", b"wereld", "text/plain")):
        limieten_wissen()
        await bot.api.upload(inhoud, naam, mime)
    limieten_wissen()
    x = ia(); await bot.tree.get_command("wrapped").callback(x, 7)
    k = x.followup.send.call_args.kwargs
    ok("/wrapped stuurt tekst en een PNG", "**120**" in k["content"] and "**2**" in k["content"] and k["file"].filename == "wrapped.png")
    k["file"].fp.seek(0); kaart = Image.open(k["file"].fp); kaart.load()
    ok("De bijlage is een geldige kaart", kaart.size[0] == 1080)
    ok("Nieuw geïnstalleerd: uploads worden als onvolledig gemeld", "bijgehouden vanaf" in k["content"])
    # Last.fm stuk, AngstDrop goed
    fake.modus = "fout10"; limieten_wissen()
    x = ia(); await bot.tree.get_command("wrapped").callback(x, 7)
    k = x.followup.send.call_args.kwargs
    ok("Last.fm kapot: wel de uploads, met melding", "Last.fm" in k["content"] and "**2**" in k["content"] and "🎧" not in k["content"] and GEHEIME_SLEUTEL not in k["content"])
    # AngstDrop stuk (sleutel zonder leesrecht), Last.fm goed
    fake.modus = "normaal"; limieten_wissen()
    zonder_lezen = b.Bot(cfg, AngstDrop(R, alleen_uploaden)); zonder_lezen.lastfm = lf.LastFm(GEHEIME_SLEUTEL, "marco", basis=basis)
    r = await zonder_lezen.wrapped(7)
    ok("AngstDrop kapot (geen leesrecht): wel de muziek, met melding", "🎧" in r.tekst and "AngstDrop" in r.tekst and r.opmerkingen and r.png.startswith(GELUKT_TEKEN))
    # Allebei stuk
    fake.modus = "fout6"; limieten_wissen()
    try: await zonder_lezen.wrapped(7); ok("Allebei stuk geeft een fout", False)
    except (AngstDropFout, lf.LastFmFout) as e: ok("Allebei stuk geeft een fout met uitleg", bool(e.tekst))
    # De fouthandler toont een LastFmFout netjes
    x = ia(); await bot.tree.on_error(x, discord.app_commands.CommandInvokeError(bot.tree.get_command("wrapped"), lf.LastFmFout("Last.fm kent deze gebruikersnaam niet.")))
    verstuurd_bericht = (x.response.send_message.call_args or x.followup.send.call_args).kwargs["embed"]
    ok("Fouthandler laat de Last.fm-melding zien", "gebruikersnaam" in verstuurd_bericht.description)
    # Zonder Last.fm alleen uploads
    zonder = b.Bot(b.Instellingen(dict(basis_cfg)), AngstDrop(R, volle))
    limieten_wissen(); r = await zonder.wrapped(7)
    ok("Zonder Last.fm-instellingen: kaart met alleen uploads, zonder foutmelding", "🎧" not in r.tekst and "📤" in r.tekst and not r.opmerkingen)
    # Rechten: een niet-toegestane gebruiker
    x = ia(user_id=5)
    ok("Alleen toegestane gebruikers mogen /wrapped", await bot.tree.interaction_check(x) is False)

    # ---------- Wekelijks via de bot ----------
    gestuurd = []
    kanaal = SimpleNamespace(send=AsyncMock(side_effect=lambda **kw: gestuurd.append(kw)))
    bot.get_channel = lambda i: kanaal if i == 4242 else None
    bot.cfg.wrapped_kanaal = 4242
    fake.modus = "normaal"; limieten_wissen()
    resultaat = await bot.wrapped(7)
    await bot.stuur_wrapped(resultaat)
    ok("stuur_wrapped zet tekst en kaart in het kanaal", gestuurd and gestuurd[0]["file"].filename == "wrapped.png" and gestuurd[0]["content"] == resultaat.tekst)

    await runner.cleanup(); await client.sluit(); await bot.sluit(); await zonder_lezen.sluit(); await zonder.sluit()

try:
    asyncio.run(test())
finally:
    server.terminate()
    shutil.rmtree(map_, ignore_errors=True)
print("\nAlles goed" if not fouten else f"\n{fouten} FOUTEN")
sys.exit(1 if fouten else 0)
