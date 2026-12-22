<div align="center">

<img src="avatar/angstdrop-avatar-donker.png" width="112" alt="AngstDrop-logo">

# AngstDrop

**Deel bestanden, foto's, links en muziek vanaf je eigen server.**

[![Tests](https://github.com/Angststoornis/angst-share/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Angststoornis/angst-share/actions/workflows/tests.yml)

[Installeren](#snel-starten) · [Discord-bot](docs/bot.md) · [API](docs/api.md) · [Functies](docs/functies.md)

<img src="docs/afbeeldingen/uploaden.png" width="820" alt="De uploadpagina: sleep bestanden naar het vak of kies ze zelf">

</div>

## Wat kan het?

- **Bestanden delen:** slepen, plakken of uploaden met ShareX, tot 100 MB per bestand.
- **Albums:** foto's in één galerij, met alles downloaden als zip.
- **Gedeelde mappen:** een tijdelijke pagina waarop vrienden zelf bestanden zetten.
- **Korte links, code en Spotify:** met eigen naam en QR-code.
- **Bescherming per link:** wachtwoord, verloopdatum of een maximum aantal keer openen.
- **Privacy:** GPS-locatie en cameragegevens gaan uit je foto's, en bestanden kunnen versleuteld op de schijf staan.
- **Vangnet:** prullenbak, back-up en herstel, en tweestapsverificatie.
- **Discord-bot:** uploaden vanuit Discord en elke week een kaart met je cijfers.

Er is geen database nodig: alleen PHP en een map op je server.

## Zo ziet het eruit

| Album | Archief |
| --- | --- |
| <img src="docs/afbeeldingen/album.png" alt="Een fotoalbum met zes foto's"> | <img src="docs/afbeeldingen/archief.png" alt="Het archief met zoekveld, filters en uploads"> |

<details>
<summary><b>De wekelijkse kaart van de Discord-bot</b></summary>
<br>
<img src="docs/afbeeldingen/wrapped.png" width="380" alt="Wrapped-kaart met beluisterde nummers, topartiesten en uploads van de week">
</details>

<sub>De schermafbeeldingen gebruiken verzonnen voorbeelden.</sub>

## Snel starten

Je hebt een Linux-server met Docker en Git nodig. Voer de commando's uit als root.

1. Haal de code op.

   ```bash
   git clone https://github.com/Angststoornis/angst-share.git /root/angst-share
   ```

2. Kopieer de app naar de map waar ook je uploads komen.

   ```bash
   mkdir -p /root/Docker/file-sharing && cp -r /root/angst-share/file-sharing/. /root/Docker/file-sharing/
   ```

3. Maak je configuratie en zet er een eigen wachtwoord in van minimaal 8 tekens.

   ```bash
   cp -n /root/Docker/file-sharing/config.voorbeeld.php /root/Docker/file-sharing/config.php && nano /root/Docker/file-sharing/config.php
   ```

4. Start AngstDrop.

   ```bash
   docker compose -f /root/angst-share/angstdrop-compose.yml up -d
   ```

Open daarna `http://<ip-van-je-server>:8088` en log in. Zet AngstDrop alleen via HTTPS op internet, bijvoorbeeld met
een Cloudflare Tunnel. Hoe dat werkt, en hoe je bijwerkt of versleuteling aanzet, staat in de
[installatiegids](docs/installatie.md).

## Documentatie

| Gids | Inhoud |
| --- | --- |
| [Installatie](docs/installatie.md) | Docker, domein, Cloudflare, bijwerken en versleuteling |
| [Functies](docs/functies.md) | Albums, foto's, prullenbak, back-ups en beveiliging |
| [Discord-bot](docs/bot.md) | Bot aanmaken, commando's en de wekelijkse kaart |
| [API](docs/api.md) | Zelf een bot of script koppelen |
| [Ontwikkelen](docs/ontwikkelen.md) | Indeling van de code en de tests |

## Goed om te weten

AngstDrop is een hobbyproject voor één beheerder: iedereen met het wachtwoord kan alles beheren. Zet je wachtwoord en
sleutels alleen in `config.php` en `config.env`. Git negeert die bestanden, dus ze komen niet per ongeluk online.

## Licentie

Je mag AngstDrop vrij gebruiken, aanpassen en delen onder de [MIT-licentie](LICENSE). Het lettertype Inter in de bot heeft een
[eigen open licentie](bot/fonts/LICENTIE-Inter.txt).
