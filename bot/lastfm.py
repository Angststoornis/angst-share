"""Kleine client voor Last.fm: haalt je scrobbles op en rekent er een weekoverzicht van uit. Geen Discord-code hierin."""
from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime, timedelta, tzinfo

import aiohttp

BASIS = "https://ws.audioscrobbler.com/2.0/"
PER_PAGINA = 200
MAX_SCROBBLES = 2000   # Een week heeft er zelden meer; zo blijft het snel en netjes voor Last.fm


class LastFmFout(Exception):
    """Een fout van Last.fm of van de verbinding, met een tekst die je aan een gebruiker kunt tonen."""

    def __init__(self, tekst: str):
        super().__init__(tekst)
        self.tekst = tekst


FOUTEN = {
    6: "Last.fm kent deze gebruikersnaam niet. Controleer LASTFM_GEBRUIKER.",
    10: "Last.fm weigert de API-sleutel. Controleer LASTFM_KEY.",
    26: "Last.fm heeft deze API-sleutel geblokkeerd.",
    29: "Last.fm zegt dat er te veel verzoeken zijn. Probeer het straks opnieuw.",
    17: "Het Last.fm-profiel is privé. Zet bij Last.fm onder Privacy 'Verberg recente luisteractiviteit' uit.",
}


class LastFm:
    def __init__(self, sleutel: str, gebruiker: str, basis: str = BASIS, wachttijd: float = 20.0):
        self.sleutel = sleutel
        self.gebruiker = gebruiker
        self.basis = basis
        self._wachttijd = aiohttp.ClientTimeout(total=wachttijd)
        self._sessie: aiohttp.ClientSession | None = None

    async def sluit(self) -> None:
        if self._sessie and not self._sessie.closed:
            await self._sessie.close()

    async def _vraag(self, **params) -> dict:
        if self._sessie is None or self._sessie.closed:
            self._sessie = aiohttp.ClientSession(timeout=self._wachttijd, headers={"User-Agent": "AngstDrop-bot/1.0"})
        params = {"api_key": self.sleutel, "user": self.gebruiker, "format": "json", **params}
        laatste = "Geen verbinding met Last.fm."
        for poging in range(3):
            try:
                async with self._sessie.get(self.basis, params=params) as antwoord:
                    status = antwoord.status
                    try:
                        data = await antwoord.json(content_type=None)
                    except Exception:
                        data = None
            except (TimeoutError, aiohttp.ClientError):
                laatste = "Geen verbinding met Last.fm."
                data, status = None, 0
            if isinstance(data, dict) and "error" in data:
                code = int(data.get("error") or 0)
                # 8 en 11 zijn tijdelijke storingen bij Last.fm; de rest heeft geen zin om te herhalen
                if code in (8, 11, 16) and poging < 2:
                    await asyncio.sleep(1.5 * (poging + 1))
                    continue
                raise LastFmFout(FOUTEN.get(code) or f"Last.fm gaf een fout ({code}): {str(data.get('message', ''))[:120]}")
            if isinstance(data, dict) and status == 200:
                return data
            if status >= 500 or status == 0:
                laatste = f"Last.fm is nu niet bereikbaar (status {status})." if status else laatste
                if poging < 2:
                    await asyncio.sleep(1.5 * (poging + 1))
                    continue
            else:
                laatste = f"Onverwacht antwoord van Last.fm (status {status})."
                break
        raise LastFmFout(laatste)

    @staticmethod
    def _lijst(data: dict) -> tuple[list[dict], dict]:
        blok = data.get("recenttracks") or {}
        tracks = blok.get("track") or []
        if isinstance(tracks, dict):   # Last.fm geeft één nummer als los object in plaats van een lijst
            tracks = [tracks]
        return [t for t in tracks if isinstance(t, dict)], blok.get("@attr") or {}

    async def aantal(self, van: int, tot: int) -> int:
        """Hoeveel nummers je tussen twee tijdstippen (unix) hebt beluisterd."""
        _, attr = self._lijst(await self._vraag(method="user.getRecentTracks", limit=1, **{"from": van, "to": tot}))
        return int(attr.get("total") or 0)

    async def scrobbles(self, van: int, tot: int, maximum: int = MAX_SCROBBLES) -> tuple[list[dict], int]:
        """Alle scrobbles tussen twee tijdstippen, nieuwste eerst. Geeft (lijst, totaal volgens Last.fm); is de lijst korter dan het totaal, dan is hij afgekapt."""
        uit: list[dict] = []
        totaal = 0
        pagina = 1
        while True:
            data = await self._vraag(method="user.getRecentTracks", limit=PER_PAGINA, page=pagina, **{"from": van, "to": tot})
            tracks, attr = self._lijst(data)
            totaal = int(attr.get("total") or 0)
            paginas = int(attr.get("totalPages") or 1)
            for t in tracks:
                if (t.get("@attr") or {}).get("nowplaying") == "true":
                    continue
                uts = (t.get("date") or {}).get("uts")
                if not str(uts or "").isdigit():
                    continue
                artiest = t.get("artist")
                album = t.get("album")
                plaatjes = [i.get("#text") for i in (t.get("image") or []) if isinstance(i, dict) and i.get("#text")]
                uit.append({
                    "artiest": str((artiest.get("#text") if isinstance(artiest, dict) else artiest) or "").strip() or "Onbekend",
                    "nummer": str(t.get("name") or "").strip() or "Onbekend",
                    "album": str((album.get("#text") if isinstance(album, dict) else album) or "").strip(),
                    "uts": int(uts),
                    "cover": plaatjes[-1] if plaatjes else "",
                })
            if pagina >= paginas or len(uit) >= maximum or not tracks:
                break
            pagina += 1
        return uit[:maximum], totaal


def dagdeel(uur: int) -> str:
    return "nacht" if uur < 6 else "ochtend" if uur < 12 else "middag" if uur < 18 else "avond"


def luistercijfers(scrobbles: list[dict], van: int, tot: int, tz: tzinfo, totaal: int | None = None) -> dict:
    """Rekent het overzicht uit. 'totaal' is het aantal volgens Last.fm (kan hoger zijn dan de lijst als die was afgekapt)."""
    nummers = Counter((s["nummer"], s["artiest"]) for s in scrobbles)
    artiesten = Counter(s["artiest"] for s in scrobbles)
    albums = Counter((s["album"], s["artiest"]) for s in scrobbles if s["album"])
    lokaal = [datetime.fromtimestamp(s["uts"], tz) for s in scrobbles]
    dagen = Counter(d.date() for d in lokaal)
    uren = Counter(d.hour for d in lokaal)
    # Eén balk per dag in de periode, ook als er niets gespeeld is
    eerste = datetime.fromtimestamp(van, tz).date()
    laatste = datetime.fromtimestamp(tot, tz).date()
    per_dag = []
    dag = eerste
    while dag <= laatste:
        per_dag.append((dag, dagen.get(dag, 0)))
        dag += timedelta(days=1)
    top = nummers.most_common(1)
    cover = ""
    if top:
        # De hoes van het meest gedraaide nummer: de nieuwste scrobble ervan die er een heeft
        cover = next((s["cover"] for s in scrobbles if (s["nummer"], s["artiest"]) == top[0][0] and s["cover"]), "")
    nacht = sum(n for u, n in uren.items() if u < 6)
    delen = Counter(dagdeel(d.hour) for d in lokaal)
    drukste = max(per_dag, key=lambda x: x[1]) if per_dag and any(n for _, n in per_dag) else None
    return {
        "totaal": max(totaal or 0, len(scrobbles)), "geteld": len(scrobbles),
        "afgekapt": bool(totaal and totaal > len(scrobbles)),
        "uniek_nummers": len(nummers), "uniek_artiesten": len(artiesten),
        "top_nummers": [{"nummer": n, "artiest": a, "aantal": c} for (n, a), c in nummers.most_common(5)],
        "top_artiesten": [{"artiest": a, "aantal": c} for a, c in artiesten.most_common(5)],
        "top_albums": [{"album": al, "artiest": a, "aantal": c} for (al, a), c in albums.most_common(3)],
        "per_dag": per_dag, "drukste_dag": drukste,
        "drukste_dagdeel": delen.most_common(1)[0][0] if delen else None,
        "nacht_aandeel": nacht / len(scrobbles) if scrobbles else 0.0,
        "cover": cover,
    }
