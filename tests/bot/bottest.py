#!/usr/bin/env python3
"""Tests voor de AngstDrop Discord-bot, tegen een echte AngstDrop-server (een kopie in een tijdelijke map).
Gebruik: python3 -I bottest.py /pad/naar/index.php /pad/naar/bot-map
Nodig: php, python3, requests, discord.py. Er wordt niets naar Discord gestuurd."""
import asyncio, io, json, os, pathlib, re, shutil, socket, subprocess, sys, tempfile, time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
import requests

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
def data(): return json.loads((map_ / "gegevens.php").read_text().split("\n", 1)[1])

adm = requests.Session()
tok = lambda: re.search(r'name="token" value="(\w+)"', adm.get(R).text)[1]
t = tok(); adm.post(R, data={"token": t, "actie": "login", "wachtwoord": "testwachtwoord"}); t = tok()
def sleutel(naam, rechten):
    global t
    r = adm.post(R, data={"token": t, "actie": "apinieuw", "botnaam": naam, "rechten[]": rechten}); t = tok()
    return re.search(r"(adk_[0-9a-f]{48})", r.text)[1]
volle = sleutel("AngstDrop bot", ["uploaden", "lezen", "verwijderen"])

import discord
from angstdrop_api import AngstDrop, AngstDropFout
import angstdrop_bot as b

def ia(user_id=1):
    x = SimpleNamespace(user=SimpleNamespace(id=user_id, roles=[]), response=SimpleNamespace(), followup=SimpleNamespace())
    x.response.defer = AsyncMock(); x.response.send_message = AsyncMock(); x.response.is_done = MagicMock(return_value=False)
    x.followup.send = AsyncMock(); x.edit_original_response = AsyncMock()
    return x
def bijlage(naam, inhoud, mime="text/plain"):
    return SimpleNamespace(filename=naam, size=len(inhoud), content_type=mime, read=AsyncMock(return_value=inhoud))
def cmd(bot, naam): return bot.tree.get_command(naam).callback

async def test():
    cfg = b.Instellingen({"DISCORD_TOKEN": "x", "ANGSTDROP_URL": R, "ANGSTDROP_KEY": volle, "TOEGESTANE_GEBRUIKERS": "1, 2", "MAX_UPLOAD_MB": "1"})
    bot = b.Bot(cfg, AngstDrop(R, volle)); b.bouw(bot)
    namen = {c.name for c in bot.tree.get_commands()}
    ok("Alle commando's geregistreerd", namen >= {"upload", "verkort", "album", "info", "lijst", "verwijder", "status"})
    ok("Contextmenu 'Naar AngstDrop' geregistreerd", any(c.name == "Naar AngstDrop" for c in bot.tree.get_commands(type=discord.AppCommandType.message)))
    ok("Instellingen: ids en limiet", cfg.gebruikers == {1, 2} and cfg.max_mb == 1)
    try: b.Instellingen({}).controleer(); ok("Ontbrekende instellingen stoppen de bot", False)
    except SystemExit as e: ok("Ontbrekende instellingen stoppen de bot", "DISCORD_TOKEN" in str(e))

    # /status
    x = ia(); await cmd(bot, "status")(x)
    e = x.followup.send.call_args.kwargs["embed"]
    ok("/status toont naam en rechten", e.title.startswith("Verbonden") and any("uploaden" in f.value for f in e.fields))

    # /album en /upload
    x = ia(); await cmd(bot, "album")(x, "Botalbum")
    alb = x.followup.send.call_args.kwargs["content"]
    albcode = [c for c, i in data()["links"].items() if i.get("naam") == "Botalbum"][0]
    ok("/album maakt een album", alb.startswith(R) and "album" in [f.value for f in x.followup.send.call_args.kwargs["embed"].fields])

    x = ia(); await cmd(bot, "upload")(x, bijlage("hallo.txt", b"hallo wereld"), 7, None, None, albcode)
    k = x.followup.send.call_args.kwargs
    code = k["content"].split("?")[-1]
    ok("/upload geeft een link en embed", k["content"].startswith(R) and k["embed"].title == "hallo.txt")
    ok("Bestand staat in de opslag, in het album, met verloop", code in data()["links"] and code in data()["links"][albcode]["album"] and data()["links"][code]["verloopt"] != "")
    ok("Bestand is te downloaden", requests.get(R + "?" + code + "&raw").text == "hallo wereld")
    x = ia(); await cmd(bot, "upload")(x, bijlage("geheim.txt", b"x"), None, "wachtwoord1", 3, None)
    c2 = x.followup.send.call_args.kwargs["content"].split("?")[-1]
    ok("/upload met wachtwoord en maximum is beveiligd en privé", data()["links"][c2].get("wachtwoord") and data()["links"][c2]["max"] == 3
       and x.response.defer.call_args.kwargs["ephemeral"] is True)
    x = ia()
    try: await cmd(bot, "upload")(x, bijlage("groot.bin", b"0" * (1024 * 1024 + 1)), None, None, None, None); ok("Te grote bijlage geweigerd", False)
    except AngstDropFout as e: ok("Te grote bijlage geweigerd", e.status == 413 and "1 MB" in e.tekst)
    x = ia()
    try: await cmd(bot, "upload")(x, bijlage("z.txt", b"z"), None, None, None, "bestaatniet"); ok("Onbekend album geeft nette fout", False)
    except AngstDropFout as e: ok("Onbekend album geeft nette fout", e.status == 404)

    # autocomplete
    keuzes = await bot.tree.get_command("upload")._params["album"].autocomplete(ia(), "botal")
    ok("Album-keuzelijst vindt het album", [(c.name, c.value) for c in keuzes] == [("Botalbum", albcode)])
    ok("Album-keuzelijst filtert", await bot.tree.get_command("upload")._params["album"].autocomplete(ia(), "xyz") == [])

    # /verkort
    x = ia(); await cmd(bot, "verkort")(x, "https://example.com/lang", "bot-kort", 5, None, None)
    ok("/verkort met eigen naam", x.followup.send.call_args.kwargs["content"] == R + "?bot-kort" and data()["links"]["bot-kort"]["doel"] == "https://example.com/lang")
    x = ia()
    try: await cmd(bot, "verkort")(x, "geen-url", None, None, None, None); ok("Ongeldige link geeft nette fout", False)
    except AngstDropFout as e: ok("Ongeldige link geeft nette fout", e.status == 400)

    # /info, /lijst
    x = ia(); await cmd(bot, "info")(x, f"{R}?{code}")
    ok("/info werkt met een hele link", x.followup.send.call_args.kwargs["embed"].title == "hallo.txt")
    x = ia(); await cmd(bot, "info")(x, code)
    ok("/info werkt met een code", x.followup.send.call_args.kwargs["embed"].footer.text.endswith(code))
    ok("haal_code: korte naam, ?code en pad", b.haal_code("?abc") == "abc" and b.haal_code("https://x.nl/zomer") == "zomer" and b.haal_code("https://x.nl/?abc&raw") == "abc")
    x = ia(); await cmd(bot, "lijst")(x, None, 3)
    ok("/lijst toont items", "hallo" in x.followup.send.call_args.kwargs["embed"].description or "bot-kort" in x.followup.send.call_args.kwargs["embed"].description)
    x = ia(); await cmd(bot, "lijst")(x, SimpleNamespace(value="album"), 5)
    d = x.followup.send.call_args.kwargs["embed"].description
    ok("/lijst filtert op soort", "Botalbum" in d and "hallo.txt" not in d)

    # /verwijder
    x = ia()
    def klik(keuze):
        async def zend(*a, **kw):
            v = kw["view"]; asyncio.get_running_loop().call_soon(lambda: (setattr(v, "keuze", keuze), v.stop()))
        return zend
    x.response.send_message = AsyncMock(side_effect=klik(False))
    await cmd(bot, "verwijder")(x, code)
    ok("Annuleren laat alles staan", code in data()["links"] and x.edit_original_response.call_args.kwargs["content"] == "Niet verwijderd.")
    x = ia(); x.response.send_message = AsyncMock(side_effect=klik(True))
    await cmd(bot, "verwijder")(x, code)
    ok("Bevestigen verwijdert", code not in data()["links"] and "Verwijderd" in x.edit_original_response.call_args.kwargs["content"])
    ok("Verwijderen meldt de prullenbak", "7 dagen in de prullenbak" in x.edit_original_response.call_args.kwargs["content"] and code in data()["prullenbak"])
    vreemd = None
    adm.post(R, data={"token": t, "actie": "upload"}, files=[("bestanden[]", ("admin.txt", b"a"))], headers={"X-Ajax": "1"})
    vreemd = [c for c, i in data()["links"].items() if i.get("naam") == "admin.txt"][0]
    x = ia(); x.response.send_message = AsyncMock(side_effect=klik(True))
    await cmd(bot, "verwijder")(x, vreemd)
    ok("Andermans upload blijft staan, nette fout", vreemd in data()["links"] and x.edit_original_response.call_args.kwargs["embed"].title == "Dat lukte niet")

    # contextmenu
    menu = bot.tree.get_command("Naar AngstDrop", type=discord.AppCommandType.message).callback
    x = ia(); await menu(x, SimpleNamespace(attachments=[bijlage("een.txt", b"1"), bijlage("twee.txt", b"2"), bijlage("groot.bin", b"0" * (1024 * 1024 + 5))]))
    e = x.followup.send.call_args.kwargs["embed"]
    ok("Contextmenu uploadt alle bijlagen en meldt wat mislukte", e.title.startswith("2 van 3") and "Mislukt: groot.bin" in e.description)
    x = ia(); await menu(x, SimpleNamespace(attachments=[]))
    ok("Contextmenu zonder bijlagen", "geen bijlagen" in x.response.send_message.call_args.args[0])

    # /muziek
    def spel(track="4cOdK2wGLETKBW3PvgPWqT", titel="Never Gonna Give You Up", artiest="Rick Astley"):
        return discord.Spotify(state=artiest, details=titel, timestamps={"start": 1, "end": 2}, assets={"large_image": "spotify:abc", "large_text": "Whenever"},
                               party={"id": "spotify:1"}, sync_id=track, session_id=None, created_at=1)
    def met_status(*activiteiten, lid_aanwezig=True):
        x = ia()
        lid = SimpleNamespace(id=1, activities=activiteiten)
        x.guild = SimpleNamespace(get_member=lambda i: lid if lid_aanwezig else None)
        return x
    x = met_status(); await cmd(bot, "muziek")(x)
    ok("/muziek staat standaard uit en legt uit hoe aan te zetten", "SPOTIFY_STATUS" in x.response.send_message.call_args.args[0] and x.response.defer.call_count == 0)
    ok("Intents blijven standaard zonder presences/members", not bot.intents.presences and not bot.intents.members)
    mcfg = b.Instellingen({"DISCORD_TOKEN": "x", "ANGSTDROP_URL": R, "ANGSTDROP_KEY": volle, "TOEGESTANE_GEBRUIKERS": "1", "SPOTIFY_STATUS": "ja"})
    mbot = b.Bot(mcfg, AngstDrop(R, volle)); b.bouw(mbot)
    ok("SPOTIFY_STATUS=ja zet presences en members aan", mbot.intents.presences and mbot.intents.members)
    x = met_status(discord.Game("Minecraft")); await cmd(mbot, "muziek")(x)
    ok("Zonder Spotify een duidelijke melding", "Spotify" in x.response.send_message.call_args.args[0] and x.response.defer.call_count == 0)
    x = met_status(lid_aanwezig=False); await cmd(mbot, "muziek")(x)
    ok("Zonder serverlid een duidelijke melding", "server" in x.response.send_message.call_args.args[0])
    x = ia(); x.guild = None; await cmd(mbot, "muziek")(x)
    ok("In een DM een duidelijke melding", "server" in x.response.send_message.call_args.args[0])
    x = met_status(spel()); await cmd(mbot, "muziek")(x, "a", "b")
    ok("Album en nieuw album tegelijk wordt geweigerd", "niet allebei" in x.response.send_message.call_args.args[0])
    x = met_status(spel()); await cmd(mbot, "muziek")(x)
    link = x.followup.send.call_args.kwargs["content"]; mc = link.split("?")[-1]
    emb = x.followup.send.call_args.kwargs["embed"]
    ok("/muziek maakt een muziekpagina van het huidige nummer", "muziek" in data()["links"][mc] and data()["links"][mc]["doel"] == "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT")
    ok("Antwoord toont titel en artiest", emb.title == "Never Gonna Give You Up · Rick Astley")
    x = met_status(spel()); await cmd(mbot, "muziek")(x, None, "Mijn nummers")
    nieuw = [c for c, i in data()["links"].items() if i.get("naam") == "Mijn nummers"]
    ok("Nieuw album is een muziekalbum met het nummer erin", len(nieuw) == 1 and data()["links"][nieuw[0]].get("soort") == "muziek" and len(data()["links"][nieuw[0]]["album"]) == 1)
    ok("Antwoord noemt het album", any(f.name == "Album" for f in x.followup.send.call_args.kwargs["embed"].fields))
    keuzes = await mbot.tree.get_command("muziek")._params["album"].autocomplete(ia(), "mijn")
    ok("Albumkeuzelijst van /muziek toont alleen muziekalbums", [(c.name, c.value) for c in keuzes] == [("Mijn nummers", nieuw[0])])
    ok("Gewone albums staan niet in die lijst", all(c.value != albcode for c in await mbot.tree.get_command("muziek")._params["album"].autocomplete(ia(), "")))
    x = met_status(spel("0VjIjW4GlUZAMYd2vXMi3b", "Blinding Lights", "The Weeknd")); await cmd(mbot, "muziek")(x, nieuw[0])
    ok("Tweede nummer gaat in het bestaande album", len(data()["links"][nieuw[0]]["album"]) == 2)
    x = met_status(spel()); 
    try: await cmd(mbot, "muziek")(x, albcode); ok("Gewoon album geweigerd voor een nummer", False)
    except AngstDropFout as e: ok("Gewoon album geweigerd voor een nummer", e.status == 400 and "muziekalbum" in e.tekst)
    x = met_status(spel())
    try: await cmd(mbot, "muziek")(x, "bestaatniet"); ok("Onbekend album geeft nette fout", False)
    except AngstDropFout as e: ok("Onbekend album geeft nette fout", e.status == 404)
    voor = len(data()["links"])
    x = met_status(spel(track="local"))
    await cmd(mbot, "muziek")(x)
    ok("Lokaal nummer zonder Spotify-id wordt netjes geweigerd", "geen Spotify-link" in x.response.send_message.call_args.args[0] and len(data()["links"]) == voor)
    only = AngstDrop(R, sleutel("Zonder uploaden", ["lezen"])); mbot2 = b.Bot(mcfg, only); b.bouw(mbot2)
    x = met_status(spel())
    try: await cmd(mbot2, "muziek")(x, None, "Mag niet"); ok("Zonder recht geen album achtergelaten", False)
    except AngstDropFout as e: ok("Zonder recht geen album achtergelaten", e.status == 403 and not [1 for i in data()["links"].values() if i.get("naam") == "Mag niet"])
    await only.sluit(); await mbot.api.sluit()
    r = requests.post(R + "?_api=verkort", headers={"Authorization": "Bearer " + volle}, json={"url": "https://example.com/x", "album": nieuw[0]})
    ok("API weigert gewone link in muziekalbum", r.status_code == 400)
    r = requests.post(R + "?_api=album", headers={"Authorization": "Bearer " + volle}, json={"naam": "Gewoon", "muziek": "0"}).json()
    ok("API-album zonder muziek=1 blijft een gewoon album", "muziekalbum" not in r)

    # opslaan met een reactie
    rcfg = lambda **extra: b.Instellingen({"DISCORD_TOKEN": "x", "ANGSTDROP_URL": R, "ANGSTDROP_KEY": volle, "TOEGESTANE_GEBRUIKERS": "1", "MAX_UPLOAD_MB": "1", **extra})
    uit = b.Bot(rcfg(), AngstDrop(R, volle)); b.bouw(uit)
    ok("Reactie-opslag staat standaard uit, zonder Message Content Intent", not uit.cfg.reactie and not uit.intents.message_content)
    rbot = b.Bot(rcfg(REACTIE_OPSLAG="ja", REACTIE_KANALEN="50, 51"), AngstDrop(R, volle)); b.bouw(rbot)
    ok("Aan zet de Message Content Intent aan", rbot.intents.message_content and rbot.cfg.emoji == "💾" and rbot.cfg.kanalen == {50, 51})
    ok("Emoji-vergelijking negeert het variatieteken", b.zelfde_emoji("💾\ufe0f", "💾") and not b.zelfde_emoji("👍", "💾"))
    rbot._connection.user = SimpleNamespace(id=999)
    def bericht(*bijl, mid=1):
        m = SimpleNamespace(id=mid, attachments=list(bijl), reply=AsyncMock(), add_reaction=AsyncMock())
        kanaal = SimpleNamespace(fetch_message=AsyncMock(return_value=m))
        rbot.get_channel = lambda i, k=kanaal: k
        return m, kanaal
    def reactie(emoji="💾", gebruiker=1, kanaal=50, mid=1):
        return SimpleNamespace(user_id=gebruiker, emoji=emoji, channel_id=kanaal, message_id=mid, member=SimpleNamespace(roles=[]))
    voor = len(data()["links"])
    m, k = bericht(bijlage("r1.txt", b"1"), bijlage("r2.txt", b"2"), bijlage("groot.bin", b"0" * (1024 * 1024 + 5)))
    await rbot.on_raw_reaction_add(reactie("👍"))
    ok("Andere emoji doet niets", k.fetch_message.call_count == 0)
    await rbot.on_raw_reaction_add(reactie(gebruiker=5))
    ok("Niet-toegestane gebruiker doet niets", k.fetch_message.call_count == 0 and len(data()["links"]) == voor)
    await rbot.on_raw_reaction_add(reactie(gebruiker=999))
    ok("Reactie van de bot zelf doet niets", k.fetch_message.call_count == 0)
    await rbot.on_raw_reaction_add(reactie(kanaal=77))
    ok("Kanaal buiten de lijst doet niets", k.fetch_message.call_count == 0)
    await rbot.on_raw_reaction_add(reactie())
    e = m.reply.call_args.kwargs["embed"]
    ok("Reactie slaat bijlagen op en antwoordt onder het bericht", e.title.startswith("2 van 3") and "Mislukt: groot.bin" in e.description and len(data()["links"]) == voor + 2)
    ok("Antwoord pingt niemand", m.reply.call_args.kwargs["mention_author"] is False)
    await rbot.on_raw_reaction_add(reactie(gebruiker=1))
    ok("Tweede reactie op hetzelfde bericht slaat niet opnieuw op", len(data()["links"]) == voor + 2 and m.reply.call_count == 1)
    m, k = bericht(mid=2)
    await rbot.on_raw_reaction_add(reactie(mid=2))
    ok("Bericht zonder bijlagen doet niets", m.reply.call_count == 0 and len(data()["links"]) == voor + 2)
    m, k = bericht(bijlage("r3.txt", b"3"), mid=3)
    m.reply = AsyncMock(side_effect=discord.Forbidden(SimpleNamespace(status=403, reason="x"), "nee"))
    await rbot.on_raw_reaction_add(reactie(mid=3))
    ok("Mag de bot niet antwoorden, dan een vinkje", m.add_reaction.call_args.args == ("✅",) and len(data()["links"]) == voor + 3)
    m, k = bericht(bijlage("groot2.bin", b"0" * (1024 * 1024 + 5)), mid=4)
    m.reply = AsyncMock(side_effect=discord.Forbidden(SimpleNamespace(status=403, reason="x"), "nee"))
    await rbot.on_raw_reaction_add(reactie(mid=4))
    ok("Mislukte upload zonder antwoordrecht geeft een kruisje", m.add_reaction.call_args.args == ("❌",))
    m, k = bericht(bijlage("r5.txt", b"5"), mid=5)
    m.reply = AsyncMock(side_effect=discord.Forbidden(SimpleNamespace(status=403, reason="x"), "nee"))
    m.add_reaction = AsyncMock(side_effect=discord.Forbidden(SimpleNamespace(status=403, reason="x"), "nee"))
    await rbot.on_raw_reaction_add(reactie(mid=5))
    ok("Zonder enig schrijfrecht crasht de bot niet", len(data()["links"]) == voor + 4)
    m, k = bericht(bijlage("x.txt", b"x"), mid=6)
    k.fetch_message = AsyncMock(side_effect=RuntimeError("kapot"))
    await rbot.on_raw_reaction_add(reactie(mid=6))
    ok("Onverwachte fout wordt gelogd en stopt de bot niet", True)
    uit.verwerk_reactie = AsyncMock()
    await uit.on_raw_reaction_add(reactie())
    ok("Uitgeschakeld negeert elke reactie", uit.verwerk_reactie.call_count == 0)
    await rbot.api.sluit(); await uit.api.sluit()

    # toegang
    class Info: owner = SimpleNamespace(id=99); team = None
    bot.application_info = AsyncMock(return_value=Info())
    ok("Toegestane gebruiker mag", await bot.mag(ia(1)))
    ok("Andere gebruiker mag niet", not await bot.mag(ia(5)))
    leeg = b.Bot(b.Instellingen({"DISCORD_TOKEN": "x", "ANGSTDROP_URL": R, "ANGSTDROP_KEY": volle}), AngstDrop(R, volle)); leeg.application_info = AsyncMock(return_value=Info())
    ok("Zonder lijsten mag alleen de eigenaar", await leeg.mag(ia(99)) and not await leeg.mag(ia(1)))
    rol = b.Bot(b.Instellingen({"DISCORD_TOKEN": "x", "ANGSTDROP_URL": R, "ANGSTDROP_KEY": volle, "TOEGESTANE_ROLLEN": "7"}), AngstDrop(R, volle))
    lid = ia(5); lid.user.roles = [SimpleNamespace(id=7)]
    ok("Toegestane rol mag", await rol.mag(lid))
    x = ia(5)
    ok("Boom weigert onbekende gebruiker met melding", await bot.tree.interaction_check(x) is False and x.response.send_message.call_args.kwargs["ephemeral"])

    # foutafhandeling
    slecht = AngstDrop(R, "adk_" + "0" * 48)
    try: await slecht.lijst(); ok("Ongeldige sleutel geeft AngstDropFout", False)
    except AngstDropFout as e: ok("Ongeldige sleutel geeft AngstDropFout", e.status == 401)
    weg = AngstDrop("http://127.0.0.1:1", volle)
    try: await weg.ik(); ok("Server onbereikbaar geeft nette fout", False)
    except AngstDropFout as e: ok("Server onbereikbaar geeft nette fout", e.status == 0 and "verbinding" in e.tekst)
    lees = AngstDrop(R, sleutel("Lezer", ["lezen"]))
    try: await lees.upload(b"x", "x.txt"); ok("Ontbrekend recht geeft nette fout", False)
    except AngstDropFout as e: ok("Ontbrekend recht geeft nette fout", e.status == 403 and "uploaden" in e.tekst)
    for a in (slecht, weg, lees, bot.api): await a.sluit()

try:
    asyncio.run(test())
finally:
    server.terminate()
print("\nKlaar:", "alles goed" if not fouten else f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
