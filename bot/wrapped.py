"""De wekelijkse 'wrapped': Last.fm-luistercijfers en AngstDrop-uploads op één kaart. Geen Discord-code hierin, zodat het los te testen is."""
from __future__ import annotations

import asyncio
import io
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, tzinfo
from pathlib import Path
from urllib.parse import urlsplit

import aiohttp
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

MAP = Path(__file__).resolve().parent
BREEDTE = 1080
RAND = 90

ACHTERGROND = (7, 8, 13)
VLAK = (16, 18, 28)
LIJN = (34, 38, 56)
TEKST = (243, 244, 250)
GEDEMPT = (132, 138, 160)
ACCENT = (102, 117, 255)
ACCENT_LICHT = (156, 168, 255)

DAGEN_KORT = ["ma", "di", "wo", "do", "vr", "za", "zo"]
MAANDEN_KORT = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]
WEKEN = {0: "ma", 1: "di", 2: "wo", 3: "do", 4: "vr", 5: "za", 6: "zo"}

# Hoe elke soort op de kaart heet (meervoud, kleine letters)
SOORT_NAMEN = {"afbeelding": "afbeeldingen", "video": "video's", "audio": "audio", "bestand": "bestanden", "code": "codebestanden",
               "link": "links", "album": "albums", "muziek": "muziekpagina's", "map": "mappen"}
SOORT_ENKEL = {"afbeelding": "afbeelding", "video": "video", "audio": "audiobestand", "bestand": "bestand", "code": "codebestand",
               "link": "link", "album": "album", "muziek": "muziekpagina", "map": "map"}


# ---------- Hulpfuncties voor tekst en getallen ----------

def getal(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def grootte(bytes_: int) -> str:
    waarde = float(bytes_)
    for eenheid in ("B", "KB", "MB", "GB", "TB"):
        if waarde < 1024 or eenheid == "TB":
            return f"{waarde:.0f} {eenheid}" if eenheid == "B" else f"{waarde:.1f}".replace(".", ",") + f" {eenheid}"
        waarde /= 1024
    return ""


def periode_woord(dagen: int) -> str:
    return "week" if dagen == 7 else "periode"


def verschil(nu: int, vorig: int | None, dagen: int) -> str | None:
    """'↑ 18% meer dan vorige week', of None als er niets zinnigs te vergelijken valt."""
    if vorig is None or (nu == 0 and vorig == 0):
        return None
    woord = periode_woord(dagen)
    if nu == vorig:
        return f"Net zoveel als vorige {woord}"
    meer = nu > vorig
    if vorig < 5:
        verschil_ = abs(nu - vorig)
        return f"{'↑' if meer else '↓'} {verschil_} {'meer' if meer else 'minder'} dan vorige {woord}"
    pct = round(abs(nu - vorig) / vorig * 100)
    return f"{'↑' if meer else '↓'} {pct}% {'meer' if meer else 'minder'} dan vorige {woord}"


def datumbereik(van: datetime, tot: datetime) -> str:
    a, b = van.date(), tot.date()
    if a == b:
        return f"{a.day} {MAANDEN_KORT[a.month - 1]}"
    if a.month == b.month:
        return f"{a.day} – {b.day} {MAANDEN_KORT[b.month - 1]}"
    return f"{a.day} {MAANDEN_KORT[a.month - 1]} – {b.day} {MAANDEN_KORT[b.month - 1]}"


# ---------- Lettertypen en tekenen ----------

_FONTS = {"r": "Inter-Regular.otf", "s": "Inter-SemiBold.otf", "x": "Inter-ExtraBold.otf"}
_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def lettertype(soort: str, grootte_: int):
    sleutel = (soort, grootte_)
    if sleutel not in _cache:
        pad = MAP / "fonts" / _FONTS[soort]
        try:
            _cache[sleutel] = ImageFont.truetype(str(pad), grootte_)
        except OSError:
            # Zonder de meegeleverde lettertypen toch iets leesbaars tekenen
            _cache[sleutel] = ImageFont.load_default(grootte_)
    return _cache[sleutel]


def lengte(d: ImageDraw.ImageDraw, tekst: str, f) -> float:
    return d.textlength(tekst, font=f)


def past(d, tekst: str, soort: str, maximaal: int, start: int, minimaal: int = 26):
    """Het grootste lettertype (tot 'start') waarmee de tekst op één regel in 'maximaal' pixels past."""
    for g in range(start, minimaal - 1, -2):
        f = lettertype(soort, g)
        if lengte(d, tekst, f) <= maximaal:
            return f
    return lettertype(soort, minimaal)


def inkorten(d, tekst: str, f, maximaal: int) -> str:
    if lengte(d, tekst, f) <= maximaal:
        return tekst
    while tekst and lengte(d, tekst + "…", f) > maximaal:
        tekst = tekst[:-1]
    return tekst.rstrip() + "…"


def wikkel(d, tekst: str, f, maximaal: int, regels: int) -> list[str]:
    woorden = tekst.split()
    uit: list[str] = []
    huidig = ""
    for w in woorden:
        proef = (huidig + " " + w).strip()
        if lengte(d, proef, f) <= maximaal:
            huidig = proef
            continue
        if huidig:
            uit.append(huidig)
        huidig = w
        # Eén heel lang woord: afkappen
        if lengte(d, huidig, f) > maximaal:
            huidig = inkorten(d, huidig, f, maximaal)
    if huidig:
        uit.append(huidig)
    if len(uit) > regels:
        uit = uit[:regels]
        uit[-1] = inkorten(d, uit[-1] + "…", f, maximaal) if not uit[-1].endswith("…") else uit[-1]
        if not uit[-1].endswith("…"):
            uit[-1] += "…"
    return uit or [""]


def label(d, x: int, y: int, tekst: str, f, vul, ruimte: int = 4, rechts: bool = False) -> None:
    """Tekst in hoofdletters met extra ruimte tussen de letters."""
    tekst = tekst.upper()
    breed = sum(lengte(d, t, f) + ruimte for t in tekst) - ruimte
    if rechts:
        x -= int(breed)
    for t in tekst:
        d.text((x, y), t, font=f, fill=vul)
        x += lengte(d, t, f) + ruimte


def vlak(laag: Image.Image, box: tuple[int, int, int, int], straal: int, vul=None, rand=None, randdikte: int = 2) -> None:
    """Een afgerond vlak met gladde randen (op 4x getekend en verkleind)."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    s = 4
    stuk = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    ImageDraw.Draw(stuk).rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=straal * s, fill=vul, outline=rand, width=randdikte * s if rand else 0)
    laag.alpha_composite(stuk.resize((w, h), Image.LANCZOS), (x0, y0))


def cirkelsporen(grootte_: int) -> Image.Image:
    """Een plaatje als er geen hoes is: een plaat met ringen in het accent."""
    s = 4
    n = grootte_ * s
    plaat = Image.new("RGBA", (n, n), VLAK + (255,))
    d = ImageDraw.Draw(plaat)
    midden = n // 2
    for i, r in enumerate(range(int(n * 0.46), int(n * 0.1), -int(n * 0.045))):
        kleur = tuple(int(a + (b - a) * (0.25 + 0.5 * (i % 2))) for a, b in zip(LIJN, ACCENT)) + (255,)
        d.ellipse((midden - r, midden - r, midden + r, midden + r), outline=kleur, width=s * 2)
    d.ellipse((midden - n * 0.07, midden - n * 0.07, midden + n * 0.07, midden + n * 0.07), fill=ACCENT + (255,))
    return plaat.resize((grootte_, grootte_), Image.LANCZOS)


def hoes(cover: bytes | None, grootte_: int, straal: int = 26) -> Image.Image:
    plaatje = None
    if cover:
        try:
            plaatje = ImageOps.fit(Image.open(io.BytesIO(cover)).convert("RGBA"), (grootte_, grootte_), Image.LANCZOS)
        except Exception:
            plaatje = None
    if plaatje is None:
        plaatje = cirkelsporen(grootte_)
    masker = Image.new("L", (grootte_ * 4, grootte_ * 4), 0)
    ImageDraw.Draw(masker).rounded_rectangle((0, 0, grootte_ * 4 - 1, grootte_ * 4 - 1), radius=straal * 4, fill=255)
    uit = Image.new("RGBA", (grootte_, grootte_), (0, 0, 0, 0))
    uit.paste(plaatje, (0, 0), masker.resize((grootte_, grootte_), Image.LANCZOS))
    return uit


# ---------- Titels en samenvatting ----------

TITELS_SOORT = {"afbeelding": "Fotograaf", "video": "Regisseur", "audio": "Geluidsman", "bestand": "Archivaris", "code": "Codeur",
                "link": "Linkjager", "album": "Albumbouwer", "muziek": "Muziekverzamelaar", "map": "Mappenmaker"}


def bepaal_titels(muziek: dict | None, server: dict | None) -> list[str]:
    """Een paar speelse titels, puur op basis van de cijfers (geen echte analyse van wie je bent)."""
    titels: list[str] = []
    if server and server["uploads"]["totaal"] >= 3:
        soort, aantal = max(server["uploads"]["per_soort"].items(), key=lambda x: x[1])
        if aantal >= 2:
            titels.append(TITELS_SOORT.get(soort, "Uploader"))
    if muziek and muziek["geteld"] >= 10:
        if muziek["top_artiesten"] and muziek["top_artiesten"][0]["aantal"] / muziek["geteld"] >= 0.3:
            titels.append("Trouwe fan")
        elif muziek["nacht_aandeel"] >= 0.35:
            titels.append("Nachtbraker")
        elif muziek["uniek_artiesten"] >= 30 and muziek["uniek_artiesten"] / muziek["geteld"] >= 0.5:
            titels.append("Ontdekker")
    return titels[:2]


def samenvatting(muziek: dict | None, server: dict | None, vorige_aantal: int | None, dagen: int) -> str:
    """Dezelfde cijfers als tekst, voor onder de afbeelding (en voor wie de afbeelding niet kan zien)."""
    regels: list[str] = []
    if muziek is not None:
        if muziek["totaal"]:
            r = f"🎧 **{getal(muziek['totaal'])}** nummers beluisterd"
            v = verschil(muziek["totaal"], vorige_aantal, dagen)
            if v:
                r += f" ({v})"
            regels.append(r)
            if muziek["top_nummers"]:
                t = muziek["top_nummers"][0]
                regels.append(f"Nummer van de {periode_woord(dagen)}: **{t['nummer']}** van {t['artiest']} ({t['aantal']}×)")
            if muziek["top_artiesten"]:
                regels.append("Top artiesten: " + ", ".join(f"{a['artiest']} ({a['aantal']}×)" for a in muziek["top_artiesten"][:3]))
        else:
            regels.append("🎧 Geen nummers beluisterd in deze periode.")
    if server is not None:
        up = server["uploads"]
        if up["totaal"]:
            delen = [f"{n} {SOORT_NAMEN[s] if n != 1 else SOORT_ENKEL[s]}" for s, n in sorted(up["per_soort"].items(), key=lambda x: -x[1]) if n]
            regels.append(f"📤 **{getal(up['totaal'])}** nieuw op AngstDrop: " + ", ".join(delen) + (f" ({grootte(up['grootte'])})" if up["grootte"] else ""))
        else:
            regels.append("📤 Niets nieuws geüpload in deze periode.")
        if not server.get("volledig"):
            sinds = (server.get("sinds") or "")[:10]
            regels.append(f"-# Uploads worden bijgehouden vanaf {sinds}; daarvoor is er geen aanmaaktijd bekend." if sinds else "-# Uploads worden pas sinds kort bijgehouden.")
    return "\n".join(regels)


# ---------- De kaart ----------

def _kop(van: datetime, tot: datetime, dagen: int, titels: list[str]) -> Image.Image:
    laag = Image.new("RGBA", (BREEDTE, 470), (0, 0, 0, 0))
    d = ImageDraw.Draw(laag)
    f = lettertype("s", 24)
    label(d, RAND, 100, "AngstDrop · wrapped", f, ACCENT_LICHT, 5)
    label(d, BREEDTE - RAND, 100, datumbereik(van, tot), f, GEDEMPT, 5, rechts=True)
    titel = "Jouw week." if dagen == 7 else f"Laatste {dagen} dagen."
    ft = past(d, titel, "x", BREEDTE - 2 * RAND, 190, 90)
    d.text((RAND - 6, 150), titel, font=ft, fill=TEKST)
    x = RAND
    for t in titels:
        fp = lettertype("s", 28)
        b = int(lengte(d, t.upper(), fp) + len(t) * 4 + 64)
        vlak(laag, (x, 380, x + b, 380 + 62), 31, vul=ACCENT + (40,), rand=ACCENT + (255,), randdikte=2)
        label(d, x + 32, 380 + 15, t, fp, TEKST, 4)
        x += b + 16
    return laag


def _sectiekop(d, y: int, nummer: str, naam: str, bron: str) -> None:
    f = lettertype("s", 24)
    label(d, RAND, y, f"{nummer} — {naam}", f, ACCENT_LICHT, 5)
    label(d, BREEDTE - RAND, y, bron, f, GEDEMPT, 5, rechts=True)
    d.line((RAND, y + 54, BREEDTE - RAND, y + 54), fill=LIJN, width=2)


def _groot_getal(d, x: int, y: int, tekst: str, maximaal: int, start: int = 230) -> tuple[int, int]:
    f = past(d, tekst, "x", maximaal, start, 90)
    d.text((x - 8, y), tekst, font=f, fill=TEKST)
    return int(lengte(d, tekst, f)), f.size


def _muziek(m: dict, vorige: int | None, dagen: int, cover: bytes | None) -> Image.Image:
    laag = Image.new("RGBA", (BREEDTE, 1400), (0, 0, 0, 0))
    d = ImageDraw.Draw(laag)
    _sectiekop(d, 0, "01", "Muziek", "Last.fm")
    if not m["totaal"]:
        d.text((RAND, 110), "Geen nummers beluisterd", font=lettertype("x", 54), fill=TEKST)
        d.text((RAND, 190), "Er is in deze periode niets gescrobbeld.", font=lettertype("r", 32), fill=GEDEMPT)
        return laag.crop((0, 0, BREEDTE, 290))
    # Aantal nummers naast de hoes
    br, gr = _groot_getal(d, RAND, 70, getal(m["totaal"]), 520, 220)
    y = 70 + int(gr * 1.02)
    d.text((RAND, y), "nummers beluisterd", font=lettertype("s", 40), fill=GEDEMPT)
    y += 66
    v = verschil(m["totaal"], vorige, dagen)
    if v:
        d.text((RAND, y), v, font=lettertype("s", 28), fill=ACCENT_LICHT)
        y += 44
    laag.alpha_composite(hoes(cover, 270), (BREEDTE - RAND - 270, 74))
    y = max(y, 74 + 270) + 60

    # Nummer van de week
    t = m["top_nummers"][0]
    label(d, RAND, y, f"Nummer van de {periode_woord(dagen)}", lettertype("s", 22), GEDEMPT, 5)
    ft = lettertype("x", 58)
    y += 46
    for r in wikkel(d, t["nummer"], ft, BREEDTE - 2 * RAND, 2):
        d.text((RAND, y), r, font=ft, fill=TEKST)
        y += 70
    fa = lettertype("s", 36)
    d.text((RAND, y + 4), inkorten(d, t["artiest"], fa, BREEDTE - 2 * RAND - 240), font=fa, fill=ACCENT_LICHT)
    d.text((BREEDTE - RAND, y + 10), f"{t['aantal']}× gedraaid", font=lettertype("s", 28), fill=GEDEMPT, anchor="ra")
    y += 100

    # Top artiesten met een balkje
    label(d, RAND, y, "Top artiesten", lettertype("s", 22), GEDEMPT, 5)
    hoogste = max(a["aantal"] for a in m["top_artiesten"])
    y += 46
    for i, a in enumerate(m["top_artiesten"][:3]):
        d.text((RAND, y), str(i + 1), font=lettertype("x", 40), fill=ACCENT_LICHT)
        fn = lettertype("s", 40)
        d.text((RAND + 62, y), inkorten(d, a["artiest"], fn, BREEDTE - 2 * RAND - 210), font=fn, fill=TEKST)
        d.text((BREEDTE - RAND, y + 6), f"{a['aantal']}×", font=lettertype("s", 32), fill=GEDEMPT, anchor="ra")
        bx0, bx1, by = RAND + 62, BREEDTE - RAND, y + 60
        vlak(laag, (bx0, by, bx1, by + 8), 4, vul=LIJN + (255,))
        vlak(laag, (bx0, by, bx0 + max(12, int((bx1 - bx0) * a["aantal"] / hoogste)), by + 8), 4, vul=ACCENT + (255,))
        y += 92
    y += 30

    # Per dag
    label(d, RAND, y, "Per dag", lettertype("s", 22), GEDEMPT, 5)
    y += 46
    top = max((n for _, n in m["per_dag"]), default=0) or 1
    lijst = m["per_dag"][-14:]
    n = len(lijst)
    kolom = (BREEDTE - 2 * RAND) / n
    maximaal = 90
    drukste = m["drukste_dag"][0] if m["drukste_dag"] else None
    for i, (dag, aantal) in enumerate(lijst):
        x0 = RAND + int(i * kolom) + int(kolom * 0.16)
        x1 = RAND + int((i + 1) * kolom) - int(kolom * 0.16)
        h = max(6, int(maximaal * aantal / top)) if aantal else 6
        vlak(laag, (x0, y + maximaal - h, x1, y + maximaal), 6, vul=(ACCENT if dag == drukste else LIJN) + (255,))
        if n <= 8:
            d.text(((x0 + x1) / 2, y + maximaal + 14), DAGEN_KORT[dag.weekday()], font=lettertype("s", 22), fill=TEKST if dag == drukste else GEDEMPT, anchor="ma")
    y += maximaal + 60
    return laag.crop((0, 0, BREEDTE, y))


def _uploads(s: dict, dagen: int) -> Image.Image:
    up = s["uploads"]
    laag = Image.new("RGBA", (BREEDTE, 1200), (0, 0, 0, 0))
    d = ImageDraw.Draw(laag)
    _sectiekop(d, 0, "02", "Uploads", "AngstDrop")
    if not up["totaal"]:
        d.text((RAND, 110), "Niets nieuws geüpload", font=lettertype("x", 54), fill=TEKST)
        d.text((RAND, 190), "Er is in deze periode niets bij gekomen.", font=lettertype("r", 32), fill=GEDEMPT)
        return laag.crop((0, 0, BREEDTE, 290))
    br, gr = _groot_getal(d, RAND, 70, getal(up["totaal"]), 520, 220)
    y = 70 + int(gr * 1.02)
    d.text((RAND, y), "nieuw op AngstDrop", font=lettertype("s", 40), fill=GEDEMPT)
    y += 66
    v = verschil(up["totaal"], s["vorige"]["totaal"], dagen) if s["vorige"].get("volledig") else None
    if v:
        d.text((RAND, y), v, font=lettertype("s", 28), fill=ACCENT_LICHT)
        y += 44
    y += 40
    # Tegels per soort
    soorten = [(k, n) for k, n in sorted(up["per_soort"].items(), key=lambda x: -x[1]) if n][:6]
    breed = (BREEDTE - 2 * RAND - 2 * 24) // 3
    for i, (soort, aantal) in enumerate(soorten):
        x = RAND + (i % 3) * (breed + 24)
        ty = y + (i // 3) * 150
        vlak(laag, (x, ty, x + breed, ty + 126), 24, vul=VLAK + (255,), rand=LIJN + (255,), randdikte=2)
        fg = past(d, getal(aantal), "x", breed - 48, 66, 36)
        d.text((x + 24, ty + 12), getal(aantal), font=fg, fill=TEKST)
        label(d, x + 24, ty + 92, SOORT_NAMEN[soort] if aantal != 1 else SOORT_ENKEL[soort], lettertype("s", 19), GEDEMPT, 3)
    y += ((len(soorten) + 2) // 3) * 150 + 16
    # Regels eronder
    info = []
    if up["grootte"]:
        info.append(f"{grootte(up['grootte'])} online gezet")
    info.append(f"{getal(s.get('kliks', {}).get('periode', 0))} kliks op je links")
    d.text((RAND, y), "  ·  ".join(info), font=lettertype("s", 30), fill=TEKST)
    y += 52
    p = s.get("populairste")
    if p:
        f = lettertype("r", 28)
        achter = f" · {p['kliks']} kliks"
        voor = "Populairste: "
        naam = inkorten(d, p["naam"], f, int(BREEDTE - 2 * RAND - lengte(d, voor + achter, f)))
        d.text((RAND, y), voor + naam + achter, font=f, fill=GEDEMPT)
        y += 44
    return laag.crop((0, 0, BREEDTE, y + 30))


def _voet(opmerkingen: list[str], gemaakt: datetime, adres: str = "") -> Image.Image:
    hoogte = 140 + 40 * len(opmerkingen)
    laag = Image.new("RGBA", (BREEDTE, hoogte), (0, 0, 0, 0))
    d = ImageDraw.Draw(laag)
    d.line((RAND, 10, BREEDTE - RAND, 10), fill=LIJN, width=2)
    y = 40
    for o in opmerkingen:
        d.text((RAND, y), inkorten(d, o, lettertype("r", 24), BREEDTE - 2 * RAND), font=lettertype("r", 24), fill=GEDEMPT)
        y += 40
    f = lettertype("s", 22)
    label(d, RAND, y + 14, "angstdrop · " + adres if 0 < len(adres) <= 32 else "angstdrop", f, GEDEMPT, 4)
    label(d, BREEDTE - RAND, y + 14, f"{gemaakt.day} {MAANDEN_KORT[gemaakt.month - 1]} {gemaakt.year}", f, GEDEMPT, 4, rechts=True)
    return laag


def teken_kaart(*, muziek: dict | None, vorige_aantal: int | None, server: dict | None, dagen: int, van: datetime, tot: datetime,
                cover: bytes | None = None, titels: list[str] | None = None, opmerkingen: list[str] | None = None,
                adres: str = "") -> bytes:
    """Tekent de kaart en geeft PNG-bytes terug. Minstens één van 'muziek' en 'server' is nodig."""
    if muziek is None and server is None:
        raise ValueError("Er zijn geen cijfers om te tekenen.")
    delen = [_kop(van, tot, dagen, titels if titels is not None else bepaal_titels(muziek, server))]
    if muziek is not None:
        delen.append(_muziek(muziek, vorige_aantal, dagen, cover))
    if server is not None:
        delen.append(_uploads(server, dagen))
    notities = list(opmerkingen or [])
    if server is not None and not server.get("volledig"):
        sinds = (server.get("sinds") or "")[:10]
        notities.append(f"Uploads tellen pas vanaf {sinds}; eerder is niet bekend." if sinds else "Uploads tellen pas sinds kort.")
    delen.append(_voet(notities, tot, adres))
    tussen = 64
    totaal = sum(x.height for x in delen) + tussen * max(0, len(delen) - 2) + 50 + 40
    kaart = Image.new("RGBA", (BREEDTE, totaal), ACHTERGROND + (255,))
    # Een zachte gloed in het accent, boven en onder
    gloed = Image.new("RGBA", (BREEDTE, totaal), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gloed)
    gd.ellipse((BREEDTE * 0.35, -380, BREEDTE * 1.35, 520), fill=ACCENT + (96,))
    gd.ellipse((-BREEDTE * 0.5, totaal - 520, BREEDTE * 0.7, totaal + 300), fill=(120, 80, 255, 70))
    kaart.alpha_composite(gloed.filter(ImageFilter.GaussianBlur(170)))
    y = 0
    for i, laag in enumerate(delen):
        kaart.alpha_composite(laag, (0, y))
        y += laag.height + (tussen if 0 < i < len(delen) - 1 else 0) + (50 if i == 0 else 0)
    uit = io.BytesIO()
    kaart.convert("RGB").save(uit, "PNG")
    return uit.getvalue()


# ---------- Wanneer wordt de wrapped verstuurd? ----------

WEEKDAGEN = {"ma": 0, "maandag": 0, "di": 1, "dinsdag": 1, "wo": 2, "woensdag": 2, "do": 3, "donderdag": 3,
             "vr": 4, "vrijdag": 4, "za": 5, "zaterdag": 5, "zo": 6, "zondag": 6}


def laatste_moment(nu: datetime, weekdag: int, uur: int) -> datetime:
    """Het laatste moment (op of voor 'nu') dat het die weekdag en dat uur was, in dezelfde tijdzone als 'nu'."""
    kandidaat = nu.replace(hour=uur, minute=0, second=0, microsecond=0)
    terug = (nu.weekday() - weekdag) % 7
    kandidaat = (kandidaat.replace(tzinfo=None) - timedelta(days=terug)).replace(tzinfo=nu.tzinfo)
    if kandidaat > nu:
        kandidaat = (kandidaat.replace(tzinfo=None) - timedelta(days=7)).replace(tzinfo=nu.tzinfo)
    return kandidaat


def moet_versturen(nu: datetime, laatst: datetime | None, weekdag: int, uur: int, speling_uren: int = 18) -> datetime | None:
    """Geeft het moment (de 'slot') waarvoor nu verstuurd moet worden, of None. Een gemist moment wordt tot 'speling_uren' later nog ingehaald."""
    slot = laatste_moment(nu, weekdag, uur)
    if nu - slot > timedelta(hours=speling_uren):
        return None
    if laatst is not None and laatst >= slot:
        return None
    return slot


# ---------- Alles bij elkaar zoeken ----------

log = logging.getLogger("angstdrop.wrapped")
COVER_HOSTS = ("lastfm.freetls.fastly.net", "last.fm", "audioscrobbler.com")   # Alleen hoezen van Last.fm zelf ophalen
MAX_COVER = 5 * 1024 * 1024


@dataclass
class Resultaat:
    tekst: str
    png: bytes
    opmerkingen: list[str] = field(default_factory=list)


async def haal_cover(url: str, hosts: tuple[str, ...] = COVER_HOSTS) -> bytes | None:
    """De hoes ophalen; alleen https en alleen van Last.fm, zodat een vreemd adres nooit door de bot wordt bezocht."""
    delen = urlsplit(url or "")
    host = (delen.hostname or "").lower()
    if delen.scheme != "https" or not any(host == h or host.endswith("." + h) for h in hosts):
        return None
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as sessie:
            async with sessie.get(url, allow_redirects=False) as antwoord:
                if antwoord.status != 200 or not antwoord.content_type.startswith("image/"):
                    return None
                inhoud = await antwoord.content.read(MAX_COVER + 1)
                return inhoud if len(inhoud) <= MAX_COVER else None
    except (TimeoutError, aiohttp.ClientError):
        return None


async def maak_wrapped(api, lastfm, dagen: int, tz: tzinfo, nu: datetime | None = None, cover_hosts: tuple[str, ...] = COVER_HOSTS) -> Resultaat:
    """Haalt de cijfers van AngstDrop en Last.fm op (voor wat is ingesteld) en maakt de kaart. Mislukt één bron, dan komt die als opmerking op de kaart;
    mislukken ze allebei, dan wordt de eerste fout opgegooid."""
    from angstdrop_api import AngstDropFout
    from lastfm import LastFmFout, luistercijfers
    nu = nu or datetime.now(tz)
    tot = int(nu.timestamp())
    van = tot - dagen * 86400
    opmerkingen: list[str] = []
    fouten: list[Exception] = []

    async def server_ophalen():
        return await api.wrapped(dagen)

    async def muziek_ophalen():
        lijst, totaal = await lastfm.scrobbles(van, tot)
        try:
            vorige = await lastfm.aantal(van - dagen * 86400, van)
        except LastFmFout:
            vorige = None
        return luistercijfers(lijst, van, tot, tz, totaal), vorige

    taken = [server_ophalen()] + ([muziek_ophalen()] if lastfm is not None else [])
    uitkomsten = await asyncio.gather(*taken, return_exceptions=True)
    server = muziek = vorige = None
    if isinstance(uitkomsten[0], Exception):
        fouten.append(uitkomsten[0])
        opmerkingen.append("AngstDrop: " + getattr(uitkomsten[0], "tekst", "de uploadcijfers konden niet worden opgehaald."))
    else:
        server = uitkomsten[0]
    if lastfm is not None:
        if isinstance(uitkomsten[1], Exception):
            fouten.append(uitkomsten[1])
            opmerkingen.append("Last.fm: " + getattr(uitkomsten[1], "tekst", "de luistercijfers konden niet worden opgehaald."))
        else:
            muziek, vorige = uitkomsten[1]
    if server is None and muziek is None:
        fout = fouten[0]
        if not isinstance(fout, (AngstDropFout, LastFmFout)):
            log.error("Onverwachte fout bij het ophalen van de wrapped", exc_info=fout)
        raise fout
    cover = await haal_cover(muziek["cover"], cover_hosts) if muziek and muziek["cover"] else None
    titels = bepaal_titels(muziek, server)
    png = teken_kaart(muziek=muziek, vorige_aantal=vorige, server=server, dagen=dagen, van=datetime.fromtimestamp(van, tz), tot=datetime.fromtimestamp(tot, tz),
                      cover=cover, titels=titels, opmerkingen=opmerkingen, adres=urlsplit(getattr(api, "basis", "")).hostname or "")
    tekst = samenvatting(muziek, server, vorige, dagen)
    if opmerkingen:
        tekst += "\n" + "\n".join("-# ⚠️ " + o for o in opmerkingen)
    return Resultaat(tekst=tekst, png=png, opmerkingen=opmerkingen)


# ---------- Elke week vanzelf versturen ----------

class Wekelijks:
    """Verstuurt de wrapped elke week op een vaste dag en tijd. Het laatst verstuurde moment staat in een klein bestand, zodat een herstart niets dubbel of niet doet."""

    def __init__(self, bouw, stuur, tz: tzinfo, weekdag: int, uur: int, staatpad: Path, dagen: int = 7):
        self.bouw = bouw            # async (dagen) -> Resultaat
        self.stuur = stuur          # async (Resultaat) -> None
        self.tz, self.weekdag, self.uur, self.staatpad, self.dagen = tz, weekdag, uur, staatpad, dagen
        self._pogingen: dict[str, tuple[int, datetime]] = {}
        self._klaar: set[str] = set()   # Ook als het bewaren van de staat mislukt, nooit twee keer hetzelfde moment versturen

    def laatst(self) -> datetime | None:
        try:
            return datetime.fromisoformat(self.staatpad.read_text(encoding="utf-8").strip()).astimezone(self.tz)
        except (OSError, ValueError):
            return None

    def _bewaar(self, slot: datetime) -> None:
        tijdelijk = self.staatpad.with_suffix(".tmp")
        tijdelijk.write_text(slot.isoformat(), encoding="utf-8")
        tijdelijk.replace(self.staatpad)

    async def controleer(self, nu: datetime | None = None) -> bool:
        """Verstuurt als het tijd is. Geeft True als er is verstuurd. Mislukt het, dan volgt na 10 minuten een nieuwe poging (hooguit 3 keer per week)."""
        nu = nu or datetime.now(self.tz)
        slot = moet_versturen(nu, self.laatst(), self.weekdag, self.uur)
        if slot is None:
            return False
        sleutel = slot.isoformat()
        if sleutel in self._klaar:
            return False
        aantal, volgende = self._pogingen.get(sleutel, (0, nu))
        if aantal >= 3 or nu < volgende:
            return False
        try:
            await self.stuur(await self.bouw(self.dagen))
        except Exception as fout:
            self._pogingen[sleutel] = (aantal + 1, nu + timedelta(minutes=10))
            log.warning("Wekelijkse wrapped mislukt (poging %d van 3): %s", aantal + 1, getattr(fout, "tekst", None) or fout)
            return False
        self._klaar.add(sleutel)
        self._pogingen.clear()
        try:
            self._bewaar(slot)
        except OSError:
            log.warning("Kan %s niet schrijven; na een herstart kan de wrapped nog een keer komen.", self.staatpad.name)
        return True

    async def lus(self, wacht) -> None:
        await wacht()
        while True:
            try:
                await self.controleer()
            except Exception:
                log.exception("Fout in de wekelijkse wrapped")
            await asyncio.sleep(60)
