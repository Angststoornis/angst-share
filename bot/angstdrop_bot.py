"""AngstDrop: Discord-bot voor je eigen AngstDrop-server.

Commando's
  /upload     bestand uploaden (met verloop, wachtwoord, maximum, album)
  /verkort    korte link maken
  /album      nieuw album maken
  /muziek     het nummer dat je nu op Spotify luistert als muziekpagina (of in een muziekalbum)
  /info       gegevens van een link, bestand of album
  /lijst      laatste items bekijken
  /verwijder  een eigen upload van de bot verwijderen (met bevestiging)
  /wrapped    je week in cijfers: muziek van Last.fm en je uploads, als kaart (ook elke week vanzelf, zie config.env)
  /status     controleren of de verbinding en de rechten kloppen
  Rechtsklik op een bericht > Apps > "Naar AngstDrop" zet alle bijlagen erin.
  Reageer met 💾 op een bericht met bijlagen om ze op te slaan (REACTIE_OPSLAG=ja in config.env).

Instellingen staan in config.env naast dit bestand, zie LEESMIJ-BOT.txt.
Starten:  python3 angstdrop_bot.py
"""
from __future__ import annotations

import asyncio
import io
import logging
import os
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import discord
from discord import app_commands

from angstdrop_api import AngstDrop, AngstDropFout
from lastfm import LastFm, LastFmFout
from wrapped import WEEKDAGEN, Wekelijks, maak_wrapped

KLEUR = 0x6675FF
MAP = Path(__file__).resolve().parent
log = logging.getLogger("angstdrop")


def lees_config(pad: Path) -> dict[str, str]:
    """Leest NAAM=waarde-regels. Commentaar (#), lege regels, aanhalingstekens en 'export ' mogen."""
    uit: dict[str, str] = {}
    for regel in pad.read_text(encoding="utf-8-sig").splitlines():
        regel = regel.strip()
        if not regel or regel.startswith("#") or "=" not in regel:
            continue
        if regel.startswith("export "):
            regel = regel[7:]
        naam, waarde = regel.split("=", 1)
        waarde = waarde.strip()
        if len(waarde) >= 2 and waarde[0] == waarde[-1] and waarde[0] in "\"'":
            waarde = waarde[1:-1]
        else:
            waarde = waarde.split(" #", 1)[0].rstrip()
        uit[naam.strip()] = waarde
    return uit


def config_pad() -> Path:
    return Path(os.environ.get("ANGSTDROP_CONFIG") or MAP / "config.env")


def ja(waarde: str) -> bool:
    return waarde.strip().lower() in ("ja", "aan", "1", "true", "yes")


def zelfde_emoji(a: str, b: str) -> bool:
    """Vergelijkt emoji's zonder het onzichtbare variatieteken."""
    return a.replace("\ufe0f", "") == b.replace("\ufe0f", "")


def getal(waarde: str, standaard: int) -> int:
    waarde = waarde.strip()
    return int(waarde) if waarde.lstrip("-").isdigit() else standaard


def ids(waarde: str) -> set[int]:
    return {int(deel) for deel in waarde.replace(";", ",").split(",") if deel.strip().isdigit()}


class Instellingen:
    def __init__(self, omgeving: dict[str, str] | None = None):
        # Zonder omgeving: config.env naast het script, met de gewone omgevingsvariabelen als reserve
        if omgeving is None:
            omgeving = {**os.environ, **lees_config(config_pad())}
        self.token = omgeving.get("DISCORD_TOKEN", "")
        self.basis = omgeving.get("ANGSTDROP_URL", "").rstrip("/")
        self.sleutel = omgeving.get("ANGSTDROP_KEY", "")
        self.gebruikers = ids(omgeving.get("TOEGESTANE_GEBRUIKERS", ""))
        self.rollen = ids(omgeving.get("TOEGESTANE_ROLLEN", ""))
        self.max_mb = int(omgeving.get("MAX_UPLOAD_MB", "100") or 100)
        # Voor /muziek moet de bot je Discord-status zien; dat vraagt twee extra schakelaars in de Developer Portal
        self.spotify = ja(omgeving.get("SPOTIFY_STATUS", "nee"))
        # Opslaan met een emoji-reactie; vraagt de Message Content Intent
        self.reactie = ja(omgeving.get("REACTIE_OPSLAG", "nee"))
        self.emoji = omgeving.get("REACTIE_EMOJI", "").strip() or "💾"
        self.kanalen = ids(omgeving.get("REACTIE_KANALEN", ""))
        # Wrapped: luisterde nummers van Last.fm plus je uploads, elke week als kaart
        self.lastfm_sleutel = omgeving.get("LASTFM_KEY", "").strip()
        self.lastfm_gebruiker = omgeving.get("LASTFM_GEBRUIKER", "").strip()
        self.wrapped_kanaal = getal(omgeving.get("WRAPPED_KANAAL", ""), 0)
        self.wrapped_dag_naam = omgeving.get("WRAPPED_DAG", "zondag").strip().lower() or "zondag"
        self.wrapped_uur = getal(omgeving.get("WRAPPED_UUR", "20"), 20)
        self.tijdzone = omgeving.get("TIJDZONE", "Europe/Amsterdam").strip() or "Europe/Amsterdam"
        self.wrapped_staat = Path(omgeving.get("WRAPPED_STAAT", "").strip() or MAP / "wrapped-staat.txt")

    def controleer(self) -> None:
        ontbreekt = [naam for naam, waarde in (("DISCORD_TOKEN", self.token), ("ANGSTDROP_URL", self.basis), ("ANGSTDROP_KEY", self.sleutel)) if not waarde]
        if ontbreekt:
            raise SystemExit("Ontbrekende instelling(en) in config.env: " + ", ".join(ontbreekt))
        nog_leeg = [naam for naam, waarde in (("DISCORD_TOKEN", self.token), ("ANGSTDROP_KEY", self.sleutel)) if waarde.upper().startswith("PLAK_")]
        if nog_leeg:
            raise SystemExit("Vul eerst in config.env in: " + ", ".join(nog_leeg))
        if not self.basis.startswith(("http://", "https://")):
            raise SystemExit("ANGSTDROP_URL moet beginnen met https:// (of http://)")
        if not self.sleutel.startswith("adk_"):
            raise SystemExit("ANGSTDROP_KEY hoort met adk_ te beginnen. Maak er een bij Instellingen > API voor bots.")
        if bool(self.lastfm_sleutel) != bool(self.lastfm_gebruiker):
            raise SystemExit("Vul LASTFM_KEY en LASTFM_GEBRUIKER allebei in, of laat ze allebei leeg.")
        if self.lastfm_sleutel.upper().startswith("PLAK_") or self.lastfm_gebruiker.upper().startswith("PLAK_"):
            raise SystemExit("Vul LASTFM_KEY en LASTFM_GEBRUIKER in config.env in, of haal ze weg.")
        try:
            ZoneInfo(self.tijdzone)
        except (ZoneInfoNotFoundError, ValueError):
            raise SystemExit(f"TIJDZONE '{self.tijdzone}' is onbekend. Gebruik bijvoorbeeld Europe/Amsterdam. Op Windows: pip install tzdata.")
        if self.wrapped_kanaal:
            if self.wrapped_dag_naam not in WEEKDAGEN:
                raise SystemExit("WRAPPED_DAG moet een weekdag zijn, bijvoorbeeld zondag.")
            if not 0 <= self.wrapped_uur <= 23:
                raise SystemExit("WRAPPED_UUR moet een getal van 0 tot 23 zijn.")

    @property
    def lastfm_aan(self) -> bool:
        return bool(self.lastfm_sleutel and self.lastfm_gebruiker)

    @property
    def wrapped_dag(self) -> int:
        return WEEKDAGEN.get(self.wrapped_dag_naam, 6)


def grootte(bytes_: int) -> str:
    waarde = float(bytes_)
    for eenheid in ("B", "KB", "MB", "GB"):
        if waarde < 1024 or eenheid == "GB":
            return f"{waarde:.0f} {eenheid}" if eenheid == "B" else f"{waarde:.1f} {eenheid}"
        waarde /= 1024
    return ""


def kort(tekst: str, maximum: int) -> str:
    return tekst if len(tekst) <= maximum else tekst[: maximum - 1] + "…"


def item_embed(item: dict, titel: str | None = None) -> discord.Embed:
    embed = discord.Embed(title=kort(titel or item.get("naam") or item["code"], 250), url=item["url"], color=KLEUR)
    embed.add_field(name="Soort", value=item.get("soort", "?"))
    if item.get("grootte"):
        embed.add_field(name="Grootte", value=grootte(item["grootte"]))
    if "aantal" in item:
        embed.add_field(name="Bevat", value=str(item["aantal"]))
    embed.add_field(name="Kliks", value=str(item.get("kliks", 0)))
    embed.add_field(name="Verloopt", value=item.get("verloopt") or "nooit")
    if item.get("beveiligd"):
        embed.add_field(name="Beveiligd", value="ja")
    if item.get("doel"):
        embed.add_field(name="Doel", value=kort(item["doel"], 200), inline=False)
    embed.set_footer(text="AngstDrop · " + item["code"])
    return embed


def fout_embed(tekst: str) -> discord.Embed:
    return discord.Embed(title="Dat lukte niet", description=kort(tekst, 1500), color=0xFF7B86)


class Bevestig(discord.ui.View):
    """Knoppen Verwijderen en Annuleren; alleen de aanvrager kan klikken."""

    def __init__(self, aanvrager: int):
        super().__init__(timeout=30)
        self.aanvrager = aanvrager
        self.keuze: bool | None = None

    async def interaction_check(self, ia: discord.Interaction) -> bool:
        if ia.user.id != self.aanvrager:
            await ia.response.send_message("Dit is niet jouw vraag.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Verwijderen", style=discord.ButtonStyle.danger)
    async def ja(self, ia: discord.Interaction, knop: discord.ui.Button):
        self.keuze = True
        await ia.response.defer()
        self.stop()

    @discord.ui.button(label="Annuleren", style=discord.ButtonStyle.secondary)
    async def nee(self, ia: discord.Interaction, knop: discord.ui.Button):
        self.keuze = False
        await ia.response.defer()
        self.stop()


class Boom(app_commands.CommandTree):
    """Alleen toegestane gebruikers mogen de bot gebruiken; standaard is dat alleen de eigenaar."""

    async def interaction_check(self, ia: discord.Interaction) -> bool:
        if await self.client.mag(ia):
            return True
        await ia.response.send_message("Je mag deze bot niet gebruiken.", ephemeral=True)
        return False

    async def on_error(self, ia: discord.Interaction, fout: app_commands.AppCommandError) -> None:
        origineel = getattr(fout, "original", fout)
        log.exception("Fout in commando", exc_info=origineel)
        tekst = origineel.tekst if isinstance(origineel, (AngstDropFout, LastFmFout)) else "Er ging iets onverwachts mis."
        if ia.response.is_done():
            await ia.followup.send(embed=fout_embed(tekst), ephemeral=True)
        else:
            await ia.response.send_message(embed=fout_embed(tekst), ephemeral=True)


class Bot(discord.Client):
    def __init__(self, instellingen: Instellingen, api: AngstDrop):
        intents = discord.Intents.default()
        if instellingen.spotify:
            intents.presences = True
            intents.members = True
        if instellingen.reactie:
            intents.message_content = True
        super().__init__(intents=intents)
        self.verwerk_reactie = None
        self._gedaan: dict[int, float] = {}
        self.cfg = instellingen
        self.api = api
        self.tree = Boom(self)
        self._eigenaars: set[int] | None = None
        self._albums: tuple[float, list[dict]] = (0.0, [])
        self.lastfm = LastFm(instellingen.lastfm_sleutel, instellingen.lastfm_gebruiker) if instellingen.lastfm_aan else None
        self.tz = ZoneInfo(instellingen.tijdzone)
        self.wekelijks: Wekelijks | None = None
        self._taken: list[asyncio.Task] = []

    async def wrapped(self, dagen: int):
        return await maak_wrapped(self.api, self.lastfm, dagen, self.tz)

    async def eigenaars(self) -> set[int]:
        if self._eigenaars is None:
            info = await self.application_info()
            self._eigenaars = {m.id for m in info.team.members} if info.team else {info.owner.id}
        return self._eigenaars

    async def mag(self, ia: discord.Interaction) -> bool:
        return await self.mag_id(ia.user.id, getattr(ia.user, "roles", []))

    async def mag_id(self, gebruiker: int, rollen=()) -> bool:
        if gebruiker in self.cfg.gebruikers:
            return True
        if self.cfg.rollen and {r.id for r in rollen} & self.cfg.rollen:
            return True
        # Zonder lijsten mag alleen de eigenaar van de bot
        return not self.cfg.gebruikers and not self.cfg.rollen and gebruiker in await self.eigenaars()

    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent) -> None:
        if not self.cfg.reactie or self.verwerk_reactie is None or payload.user_id == getattr(self.user, "id", None):
            return
        if not zelfde_emoji(str(payload.emoji), self.cfg.emoji):
            return
        if self.cfg.kanalen and payload.channel_id not in self.cfg.kanalen:
            return
        if not await self.mag_id(payload.user_id, getattr(payload.member, "roles", [])):
            return
        try:
            await self.verwerk_reactie(payload)
        except Exception:
            log.exception("Fout bij opslaan via reactie")

    async def albums(self) -> list[dict]:
        """Albums voor de keuzelijst; een halve minuut onthouden om de API te sparen."""
        tijd, lijst = self._albums
        if time.time() - tijd > 30:
            lijst = (await self.api.lijst(100, "album", wachttijd=2.5))["items"]
            self._albums = (time.time(), lijst)
        return lijst

    async def setup_hook(self) -> None:
        await self.tree.sync()
        if self.cfg.wrapped_kanaal:
            self.wekelijks = Wekelijks(self.wrapped, self.stuur_wrapped, self.tz, self.cfg.wrapped_dag, self.cfg.wrapped_uur, self.cfg.wrapped_staat)
            self._taken.append(asyncio.create_task(self.wekelijks.lus(self.wait_until_ready)))

    async def stuur_wrapped(self, resultaat) -> None:
        kanaal = self.get_channel(self.cfg.wrapped_kanaal) or await self.fetch_channel(self.cfg.wrapped_kanaal)
        await kanaal.send(content=resultaat.tekst, file=discord.File(io.BytesIO(resultaat.png), "wrapped.png"))

    async def on_ready(self) -> None:
        log.info("AngstDrop draait als %s", self.user)

    async def close(self) -> None:
        await self.sluit()
        await super().close()

    async def sluit(self) -> None:
        for taak in self._taken:
            taak.cancel()
        await self.api.sluit()
        if self.lastfm:
            await self.lastfm.sluit()


def bouw(bot: Bot) -> None:
    api, boom, cfg = bot.api, bot.tree, bot.cfg
    maximum = cfg.max_mb * 1024 * 1024

    async def stuur_bijlage(bijlage: discord.Attachment, **opties) -> dict:
        if bijlage.size > maximum:
            raise AngstDropFout(413, f"{bijlage.filename} is groter dan {cfg.max_mb} MB.")
        return await api.upload(await bijlage.read(), bijlage.filename, bijlage.content_type, **opties)

    @boom.command(name="upload", description="Zet een bestand op AngstDrop")
    @app_commands.describe(bestand="Het bestand", dagen="Na hoeveel dagen verloopt de link? (leeg = nooit)", wachtwoord="Wachtwoord voor de link",
                           max_opens="Hoe vaak mag de link geopend worden?", album="Direct in een album zetten")
    async def upload(ia: discord.Interaction, bestand: discord.Attachment, dagen: app_commands.Range[int, 1, 3650] | None = None,
                     wachtwoord: str | None = None, max_opens: app_commands.Range[int, 1, 100000] | None = None, album: str | None = None):
        await ia.response.defer(thinking=True, ephemeral=bool(wachtwoord))
        item = await stuur_bijlage(bestand, verloopt_dagen=dagen, wachtwoord=wachtwoord, max_opens=max_opens, album=album)
        await ia.followup.send(content=item["url"], embed=item_embed(item))

    @upload.autocomplete("album")
    async def album_keuze(ia: discord.Interaction, huidig: str) -> list[app_commands.Choice[str]]:
        try:
            lijst = await bot.albums()
        except AngstDropFout:
            return []
        return [app_commands.Choice(name=kort(a["naam"], 90), value=a["code"]) for a in lijst if huidig.lower() in a["naam"].lower()][:25]

    @boom.command(name="verkort", description="Maak een korte link")
    @app_commands.describe(url="De lange link", naam="Eigen korte naam", dagen="Na hoeveel dagen verloopt de link?", wachtwoord="Wachtwoord voor de link",
                           max_opens="Hoe vaak mag de link geopend worden?")
    async def verkort(ia: discord.Interaction, url: str, naam: str | None = None, dagen: app_commands.Range[int, 1, 3650] | None = None,
                      wachtwoord: str | None = None, max_opens: app_commands.Range[int, 1, 100000] | None = None):
        await ia.response.defer(thinking=True, ephemeral=bool(wachtwoord))
        item = await api.verkort(url, naam=naam, verloopt_dagen=dagen, wachtwoord=wachtwoord, max_opens=max_opens)
        await ia.followup.send(content=item["url"], embed=item_embed(item))

    @boom.command(name="album", description="Maak een nieuw album")
    @app_commands.describe(naam="Naam van het album")
    async def album(ia: discord.Interaction, naam: str):
        await ia.response.defer(thinking=True)
        item = await api.album(naam)
        bot._albums = (0.0, [])
        await ia.followup.send(content=item["url"], embed=item_embed(item))

    @boom.command(name="muziek", description="Zet het nummer dat je nu op Spotify luistert op AngstDrop")
    @app_commands.describe(album="Zet het nummer in dit muziekalbum", nieuw_album="Maak een nieuw muziekalbum met deze naam")
    async def muziek(ia: discord.Interaction, album: str | None = None, nieuw_album: str | None = None):
        if not cfg.spotify:
            return await ia.response.send_message("Zet SPOTIFY_STATUS=ja in config.env en zet in de Developer Portal Presence Intent en Server Members Intent aan. Start de bot daarna opnieuw.", ephemeral=True)
        if album and nieuw_album:
            return await ia.response.send_message("Kies een bestaand album of geef een nieuwe naam, niet allebei.", ephemeral=True)
        lid = ia.guild.get_member(ia.user.id) if ia.guild else None
        if lid is None:
            return await ia.response.send_message("Gebruik dit commando in een server waar de bot in zit.", ephemeral=True)
        spel = spotify_van(lid)
        if spel is None:
            return await ia.response.send_message("Ik zie geen Spotify in je Discord-status. Koppel Spotify in Discord (Instellingen > Verbindingen), zet 'Toon huidige activiteit' aan, "
                                                  "zet je status niet op onzichtbaar en speel een nummer af.", ephemeral=True)
        if not (spel.track_id and len(spel.track_id) == 22 and spel.track_id.isalnum()):
            return await ia.response.send_message("Dit nummer heeft geen Spotify-link (lokaal bestand?).", ephemeral=True)
        await ia.response.defer(thinking=True)
        adres = f"https://open.spotify.com/track/{spel.track_id}"
        gemaakt = None
        try:
            if nieuw_album:
                gemaakt = await api.album(nieuw_album, muziek=True)
                bot._albums = (0.0, [])
                album = gemaakt["code"]
            item = await api.verkort(adres, album=album)
        except AngstDropFout:
            if gemaakt:
                # Een leeg album dat net door deze poging is gemaakt weer opruimen
                try:
                    await api.verwijder(gemaakt["code"])
                except AngstDropFout:
                    pass
            raise
        embed = item_embed(item, f"{spel.title} · {spel.artist}")
        if spel.album_cover_url:
            embed.set_thumbnail(url=spel.album_cover_url)
        if album:
            embed.add_field(name="Album", value=(gemaakt or await api.info(album))["url"], inline=False)
        await ia.followup.send(content=item["url"], embed=embed)

    @muziek.autocomplete("album")
    async def muziek_album_keuze(ia: discord.Interaction, huidig: str) -> list[app_commands.Choice[str]]:
        try:
            lijst = await bot.albums()
        except AngstDropFout:
            return []
        return [app_commands.Choice(name=kort(a["naam"], 90), value=a["code"]) for a in lijst if a.get("muziekalbum") and huidig.lower() in a["naam"].lower()][:25]

    @boom.command(name="info", description="Bekijk een link, bestand of album")
    @app_commands.describe(code="De code of korte naam, of de hele link")
    async def info(ia: discord.Interaction, code: str):
        await ia.response.defer(thinking=True)
        item = await api.info(haal_code(code))
        await ia.followup.send(embed=item_embed(item))

    @boom.command(name="lijst", description="Laatste items op AngstDrop")
    @app_commands.describe(soort="Alleen deze soort", aantal="Hoeveel? (standaard 10)")
    @app_commands.choices(soort=[app_commands.Choice(name=n, value=v) for n, v in
                                 (("Bestanden", "bestand"), ("Links", "link"), ("Albums", "album"), ("Mappen", "map"), ("Code", "code"), ("Muziek", "muziek"))])
    async def lijst(ia: discord.Interaction, soort: app_commands.Choice[str] | None = None, aantal: app_commands.Range[int, 1, 25] = 10):
        await ia.response.defer(thinking=True)
        data = await api.lijst(aantal, soort.value if soort else None)
        if not data["items"]:
            return await ia.followup.send("Nog niets gevonden.")
        regels = [f"**{kort(i['naam'], 60)}** · {i['soort']} · {i['kliks']} kliks\n{i['url']}" for i in data["items"]]
        embed = discord.Embed(title="Laatste items", description=kort("\n\n".join(regels), 4000), color=KLEUR)
        embed.set_footer(text=f"AngstDrop · {data['aantal']} getoond")
        await ia.followup.send(embed=embed)

    @boom.command(name="verwijder", description="Verwijder een upload die deze bot zelf heeft gemaakt")
    @app_commands.describe(code="De code of korte naam, of de hele link")
    async def verwijder(ia: discord.Interaction, code: str):
        code = haal_code(code)
        item = await api.info(code)
        weergave = Bevestig(ia.user.id)
        await ia.response.send_message(f"Weet je zeker dat je **{kort(item['naam'], 200)}** wilt verwijderen?", embed=item_embed(item), view=weergave, ephemeral=True)
        await weergave.wait()
        if not weergave.keuze:
            return await ia.edit_original_response(content="Niet verwijderd.", embed=None, view=None)
        try:
            antwoord = await api.verwijder(item["code"])
        except AngstDropFout as fout:
            return await ia.edit_original_response(content=None, embed=fout_embed(fout.tekst), view=None)
        bot._albums = (0.0, [])
        dagen = antwoord.get("prullenbak_dagen", 0)
        extra = f"\nHet staat nog {dagen} dagen in de prullenbak (Instellingen > Prullenbak op AngstDrop)." if dagen else ""
        await ia.edit_original_response(content=f"Verwijderd: **{kort(item['naam'], 200)}**{extra}", embed=None, view=None)

    @boom.command(name="wrapped", description="Je week in cijfers: muziek van Last.fm en je uploads")
    @app_commands.describe(dagen="Hoeveel dagen terug? (standaard 7)")
    async def wrapped_commando(ia: discord.Interaction, dagen: app_commands.Range[int, 1, 30] = 7):
        await ia.response.defer(thinking=True)
        resultaat = await bot.wrapped(dagen)
        await ia.followup.send(content=resultaat.tekst, file=discord.File(io.BytesIO(resultaat.png), "wrapped.png"))

    @boom.command(name="status", description="Controleer de verbinding met AngstDrop")
    async def status(ia: discord.Interaction):
        await ia.response.defer(thinking=True, ephemeral=True)
        start = time.perf_counter()
        ik = await api.ik()
        embed = discord.Embed(title="Verbonden met AngstDrop", color=KLEUR, url=ik["basis"])
        embed.add_field(name="Server", value=ik["basis"], inline=False)
        embed.add_field(name="Sleutel", value=ik["naam"])
        embed.add_field(name="Rechten", value=", ".join(ik["rechten"]) or "geen")
        embed.add_field(name="Reactietijd", value=f"{(time.perf_counter() - start) * 1000:.0f} ms")
        await ia.followup.send(embed=embed, ephemeral=True)

    async def bijlagen_opslaan(bericht: discord.Message) -> discord.Embed:
        gelukt, mislukt = [], []
        for bijlage in bericht.attachments[:10]:
            try:
                gelukt.append(await stuur_bijlage(bijlage))
            except AngstDropFout as fout:
                mislukt.append(f"{bijlage.filename}: {fout.tekst}")
        regels = [f"**{kort(i['naam'], 60)}**\n{i['url']}" for i in gelukt] + [f"Mislukt: {m}" for m in mislukt]
        embed = discord.Embed(title=f"{len(gelukt)} van {len(gelukt) + len(mislukt)} bijlagen geüpload", description=kort("\n\n".join(regels), 4000),
                              color=KLEUR if gelukt else 0xFF7B86)
        embed.set_footer(text="AngstDrop")
        return embed

    @boom.context_menu(name="Naar AngstDrop")
    async def naar_angstdrop(ia: discord.Interaction, bericht: discord.Message):
        if not bericht.attachments:
            return await ia.response.send_message("Dit bericht heeft geen bijlagen.", ephemeral=True)
        await ia.response.defer(thinking=True)
        await ia.followup.send(embed=await bijlagen_opslaan(bericht))

    async def reactie_opslaan(payload: discord.RawReactionActionEvent) -> None:
        # Een bericht wordt maar eens opgeslagen, ook al reageert iemand twee keer
        nu = time.time()
        bot._gedaan = {k: t for k, t in bot._gedaan.items() if nu - t < 3600}
        if payload.message_id in bot._gedaan:
            return
        kanaal = bot.get_channel(payload.channel_id) or await bot.fetch_channel(payload.channel_id)
        bericht = await kanaal.fetch_message(payload.message_id)
        if not bericht.attachments:
            return
        bot._gedaan[payload.message_id] = nu
        embed = await bijlagen_opslaan(bericht)
        try:
            await bericht.reply(embed=embed, mention_author=False)
        except discord.Forbidden:
            # Mag de bot hier niet schrijven, dan een vinkje als teken dat het gelukt is
            try:
                await bericht.add_reaction("✅" if embed.color.value == KLEUR else "❌")
            except discord.Forbidden:
                log.warning("Opgeslagen, maar de bot mag in kanaal %s geen antwoord of reactie plaatsen", payload.channel_id)

    bot.verwerk_reactie = reactie_opslaan


def spotify_van(lid: discord.Member) -> discord.Spotify | None:
    """De Spotify-activiteit van dit lid, als hij of zij nu luistert."""
    for activiteit in lid.activities:
        if isinstance(activiteit, discord.Spotify):
            return activiteit
    return None


def haal_code(invoer: str) -> str:
    """Accepteert een code, een korte naam of een hele AngstDrop-link."""
    invoer = invoer.strip()
    if "://" in invoer:
        rest = invoer.split("://", 1)[1]
        query = rest.split("?", 1)[1] if "?" in rest else ""
        eerste = query.split("&", 1)[0].split("=", 1)[0]
        return eerste or rest.split("/", 1)[-1].strip("/")
    return invoer.lstrip("?/")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    pad = config_pad()
    if not pad.is_file():
        raise SystemExit(f"Geen config.env gevonden op {pad}. Kopieer config.voorbeeld.env naar config.env en vul het in, zie LEESMIJ-BOT.txt.")
    if os.name == "posix" and pad.stat().st_mode & 0o077:
        log.warning("%s is leesbaar voor anderen. Beveilig het met: chmod 600 config.env", pad.name)
    cfg = Instellingen()
    cfg.controleer()
    bot = Bot(cfg, AngstDrop(cfg.basis, cfg.sleutel))
    bouw(bot)
    try:
        bot.run(cfg.token, log_handler=None)
    except discord.PrivilegedIntentsRequired:
        nodig = [naam for aan, naam in ((cfg.spotify, "Presence Intent en Server Members Intent (voor /muziek)"),
                                         (cfg.reactie, "Message Content Intent (voor opslaan met een reactie)")) if aan]
        raise SystemExit("Discord weigert de extra rechten. Zet in de Developer Portal (Bot > Privileged Gateway Intents) "
                         + " en ".join(nodig) + " aan en sla op, of zet de bijbehorende schakelaar in config.env op nee.")


if __name__ == "__main__":
    main()
