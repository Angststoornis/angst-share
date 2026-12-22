"""Kleine client voor de AngstDrop bot-API. Geen Discord-code hierin, zodat hij los te testen is."""
from __future__ import annotations

import aiohttp


class AngstDropFout(Exception):
    """Een fout van de API of van de verbinding, met een tekst die je aan een gebruiker kunt tonen."""

    def __init__(self, status: int, tekst: str):
        super().__init__(tekst)
        self.status = status
        self.tekst = tekst


class AngstDrop:
    def __init__(self, basis: str, sleutel: str, wachttijd: float = 120.0):
        self.basis = basis.rstrip("/")
        self._kop = {"Authorization": "Bearer " + sleutel}
        self._wachttijd = aiohttp.ClientTimeout(total=wachttijd)
        self._sessie: aiohttp.ClientSession | None = None

    async def sluit(self) -> None:
        if self._sessie and not self._sessie.closed:
            await self._sessie.close()

    async def _vraag(self, methode: str, actie: str, wachttijd: float | None = None, **kw) -> dict:
        if self._sessie is None or self._sessie.closed:
            self._sessie = aiohttp.ClientSession(headers=self._kop, timeout=self._wachttijd)
        extra = {"timeout": aiohttp.ClientTimeout(total=wachttijd)} if wachttijd else {}
        try:
            async with self._sessie.request(methode, f"{self.basis}/?_api={actie}", **extra, **kw) as antwoord:
                try:
                    data = await antwoord.json(content_type=None)
                except Exception:
                    raise AngstDropFout(antwoord.status, f"Onverwacht antwoord van de server (status {antwoord.status}).")
                status = antwoord.status
        except AngstDropFout:
            raise
        except TimeoutError:
            raise AngstDropFout(0, "De server antwoordde niet op tijd.")
        except aiohttp.ClientError:
            raise AngstDropFout(0, "Geen verbinding met AngstDrop.")
        if not isinstance(data, dict) or not data.get("ok"):
            tekst = data.get("fout") if isinstance(data, dict) else None
            raise AngstDropFout(status, tekst or f"Fout van de server (status {status}).")
        return data

    @staticmethod
    def _opties(**opties) -> dict[str, str]:
        return {naam: str(waarde) for naam, waarde in opties.items() if waarde not in (None, "", 0)}

    async def ik(self) -> dict:
        return await self._vraag("GET", "ik", wachttijd=10)

    async def upload(self, inhoud: bytes, bestandsnaam: str, mime: str | None = None, *, verloopt_dagen: int | None = None,
                     wachtwoord: str | None = None, max_opens: int | None = None, album: str | None = None) -> dict:
        formulier = aiohttp.FormData()
        for naam, waarde in self._opties(verloopt_dagen=verloopt_dagen, wachtwoord=wachtwoord, max_opens=max_opens, album=album).items():
            formulier.add_field(naam, waarde)
        formulier.add_field("file", inhoud, filename=bestandsnaam, content_type=mime or "application/octet-stream")
        return await self._vraag("POST", "upload", data=formulier)

    async def verkort(self, url: str, *, naam: str | None = None, verloopt_dagen: int | None = None,
                      wachtwoord: str | None = None, max_opens: int | None = None, album: str | None = None) -> dict:
        return await self._vraag("POST", "verkort", json=self._opties(url=url, naam=naam, verloopt_dagen=verloopt_dagen,
                                                                       wachtwoord=wachtwoord, max_opens=max_opens, album=album))

    async def album(self, naam: str, muziek: bool = False) -> dict:
        return await self._vraag("POST", "album", json={"naam": naam, **({"muziek": "1"} if muziek else {})})

    async def info(self, code: str) -> dict:
        return await self._vraag("GET", "info", params={"code": code})

    async def lijst(self, limiet: int = 10, soort: str | None = None, wachttijd: float | None = None) -> dict:
        return await self._vraag("GET", "lijst", params=self._opties(limiet=limiet, soort=soort), wachttijd=wachttijd)

    async def wrapped(self, dagen: int = 7) -> dict:
        """Weekcijfers van de server: uploads per soort, kliks, populairste item (vraagt het recht 'lezen')."""
        return await self._vraag("GET", "wrapped", params={"dagen": str(dagen)}, wachttijd=20)

    async def verwijder(self, code: str) -> dict:
        return await self._vraag("POST", "verwijder", json={"code": code})
