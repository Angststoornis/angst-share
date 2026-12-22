# Discord-bot

[← Terug naar de README](../README.md)

De bot brengt AngstDrop naar Discord. Hij heeft Python 3.11 of nieuwer nodig, en geen Docker.

## Commando's

| Commando | Wat doet het? |
| --- | --- |
| `/upload` | Bestand uploaden, met verloop, wachtwoord, maximum of album |
| `/verkort` | Korte link maken |
| `/album` | Nieuw album maken |
| `/info` | Gegevens van een link, bestand of album |
| `/lijst` | Laatste items, te filteren op soort |
| `/verwijder` | Een upload van de bot zelf verwijderen |
| `/wrapped` | Je week in cijfers als kaart |
| `/muziek` | Het Spotify-nummer dat je nu luistert delen ([aanzetten](#spotify-status)) |
| `/status` | Verbinding en rechten controleren |

Met een rechtsklik op een bericht en **Apps > Naar AngstDrop** sla je maximaal 10 bijlagen op. Uploads met een wachtwoord
zie alleen jij.

## Installeren

1. **Maak de bot in Discord.** Ga naar het [Developer Portal](https://discord.com/developers/applications) en kies **New Application**.
   - Klik bij **Bot** op **Reset Token** en bewaar het token. Zet **Public Bot** uit.
   - Kies bij **OAuth2 > URL Generator** de scopes `bot` en `applications.commands`. Open de link en voeg de bot toe aan je server.
   - Een avatar vind je in de map [`avatar/`](../avatar).
2. **Maak een sleutel in AngstDrop** bij **Instellingen > API voor bots**, met de rechten die je wilt gebruiken.
3. **Maak de configuratie** in de map `bot/`:

   ```bash
   cp config.voorbeeld.env config.env && chmod 600 config.env
   ```

4. **Vul `config.env` in.** Schrijf `NAAM=waarde`, zonder spaties rond het `=`-teken.

   | Instelling | Waarde |
   | --- | --- |
   | `DISCORD_TOKEN` | Het token uit stap 1 |
   | `ANGSTDROP_KEY` | De sleutel uit stap 2, begint met `adk_` |
   | `ANGSTDROP_URL` | Het adres van je AngstDrop, bijvoorbeeld `https://deel.example.com` |
   | `TOEGESTANE_GEBRUIKERS` | Discord-ID's van wie de bot mag gebruiken, met komma's ertussen |

   Je ID vind je door in Discord de ontwikkelaarsmodus aan te zetten en met rechts op jezelf te klikken.

5. **Start de bot.** Op Windows dubbelklik je op `start.bat`. Op Linux en Mac:

   ```bash
   sh start.sh
   ```

6. **Typ `/status` in Discord** om alles te controleren. Nieuwe commando's verschijnen soms pas na een paar minuten.

Wil je de bot op Linux automatisch laten starten, volg dan de stappen bovenin
[`angstdrop-bot.service`](../bot/angstdrop-bot.service).

## Wrapped: je week in cijfers

De kaart toont je muziek van Last.fm en je uploads op AngstDrop. Met `/wrapped dagen:14` kijk je verder terug, tot 30 dagen.

- **Uploads:** de sleutel heeft het recht `lezen` nodig.
- **Muziek:** maak een gratis [Last.fm-sleutel](https://www.last.fm/api/account/create) en vul `LASTFM_KEY` en
  `LASTFM_GEBRUIKER` in. Koppel Spotify aan Last.fm en zet daar "Verberg recente luisteractiviteit" uit.
- **Elke week vanzelf:** zet het kanaal-ID in `WRAPPED_KANAAL`. Standaard komt de kaart zondag om 20:00; dat wijzig je met
  `WRAPPED_DAG`, `WRAPPED_UUR` en `TIJDZONE`. De bot heeft in dat kanaal View Channel, Send Messages en Attach Files nodig.
  Een gemist moment wordt tot 18 uur later ingehaald.

De kaart telt nummers en geen minuten, want Last.fm geeft geen betrouwbare luistertijd. Japanse en Chinese tekens en emoji's
worden op de kaart een blokje, maar staan wel goed in de tekst eronder.

## Spotify-status

`/muziek` maakt een muziekpagina van het nummer dat je nu luistert. Met `album` of `nieuw_album` zet je het in een muziekalbum.

1. Zet in het Developer Portal bij **Bot > Privileged Gateway Intents** de opties **Presence Intent** en **Server Members Intent** aan.
2. Zet `SPOTIFY_STATUS=ja` in `config.env` en start de bot opnieuw.
3. Koppel Spotify in Discord en laat je activiteit als status zien. Je mag niet onzichtbaar zijn.

Dit werkt niet in privéberichten, en ook niet voor lokale bestanden en podcasts.

## Opslaan met een reactie

Reageer met 💾 op een bericht en de bot zet de bijlagen op AngstDrop. Alleen toegestane gebruikers kunnen dit.

1. Zet in het Developer Portal **Message Content Intent** aan.
2. Geef de bot in die kanalen View Channel, Read Message History en Send Messages.
3. Zet `REACTIE_OPSLAG=ja` in `config.env` en start de bot opnieuw. Met `REACTIE_EMOJI` en `REACTIE_KANALEN` pas je het aan.

## Beveiliging

- Deel `config.env` met niemand en zet het niet in git.
- Laat je `TOEGESTANE_GEBRUIKERS` en `TOEGESTANE_ROLLEN` leeg, dan mag alleen de eigenaar de bot gebruiken.
- Is een sleutel gelekt, trek hem dan in bij **Instellingen > API voor bots**. Het Discord-token reset je in het Developer Portal.
- Bijlagen groter dan `MAX_UPLOAD_MB` (standaard 100) worden geweigerd.
- Een ander configuratiebestand gebruik je met de omgevingsvariabele `ANGSTDROP_CONFIG`.
