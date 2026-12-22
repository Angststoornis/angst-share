# API

[← Terug naar de README](../README.md)

Maak een sleutel bij **Instellingen > API voor bots**. Je ziet hem één keer en kunt hem altijd intrekken.

| Recht | Wat mag de sleutel? |
| --- | --- |
| `uploaden` | Bestanden uploaden, links verkorten en albums maken |
| `lezen` | Lijst, info en weekcijfers bekijken |
| `verwijderen` | Alleen verwijderen wat deze sleutel zelf heeft gemaakt |

## Verzoeken

- **Adres:** `https://deel.example.com/?_api=<actie>`
- **Header:** `Authorization: Bearer adk_...` of `X-Bot-Key: adk_...`
- **Antwoord:** `{"ok": true, ...}` of `{"ok": false, "fout": "..."}`
- **Limiet:** 60 verzoeken per minuut per sleutel, en 20 foute sleutels per 15 minuten per adres

| Methode | Actie | Velden |
| --- | --- | --- |
| `GET` | `ik` | Geen; toont de naam en rechten van de sleutel |
| `POST` | `upload` | `file` (verplicht), `verloopt_dagen`, `album`, `wachtwoord`, `max_opens` |
| `POST` | `verkort` | `url` (verplicht), `naam`, `verloopt_dagen`, `wachtwoord`, `max_opens`, `album` |
| `POST` | `album` | `naam`, `muziek` (`1` voor een muziekalbum) |
| `GET` | `info` | `code`: de code of korte naam |
| `GET` | `lijst` | `limiet` (maximaal 100), `soort` (`bestand`, `link`, `album`, `map`, `code` of `muziek`) |
| `GET` | `wrapped` | `dagen` (1 tot 30, standaard 7) |
| `POST` | `verwijder` | `code`; het item gaat naar de prullenbak |

- `upload` verwacht `multipart/form-data`. Andere `POST`-acties accepteren een formulier of JSON.
- `wachtwoord` heeft minimaal 8 tekens.
- `album` bij `verkort` werkt alleen voor Spotify-links in een muziekalbum.

## Voorbeelden

Een bestand uploaden dat na 7 dagen verloopt:

```bash
curl -H "Authorization: Bearer adk_..." -F file=@foto.png -F verloopt_dagen=7 "https://deel.example.com/?_api=upload"
```

Een link verkorten:

```bash
curl -H "Authorization: Bearer adk_..." -H "Content-Type: application/json" -d '{"url":"https://example.com","naam":"voorbeeld"}' "https://deel.example.com/?_api=verkort"
```

Antwoord op een upload:

```json
{
  "ok": true,
  "code": "...",
  "soort": "bestand",
  "naam": "foto.png",
  "url": "https://deel.example.com/?...",
  "kliks": 0,
  "gemaakt": "2026-12-13 20:00",
  "laatst_geopend": "",
  "verloopt": "2026-12-20",
  "beveiligd": false,
  "mime": "image/png",
  "grootte": 12345,
  "verwijder_url": "https://deel.example.com/index.php?wis=...&sleutel=..."
}
```

<details>
<summary>Antwoord van <code>wrapped</code></summary>

```json
{
  "ok": true,
  "dagen": 7,
  "van": "...",
  "tot": "...",
  "sinds": "...",
  "volledig": true,
  "uploads": {
    "totaal": 23,
    "per_soort": {"afbeelding": 14, "video": 2, "audio": 0, "bestand": 3, "code": 1, "link": 2, "album": 1, "muziek": 0, "map": 0},
    "grootte": 157286400,
    "via_bot": 5
  },
  "vorige": {"totaal": 15, "volledig": true},
  "kliks": {"periode": 148, "vorige": 120},
  "drukste_dag": {"datum": "2026-12-11", "uploads": 9},
  "populairste": {"naam": "...", "kliks": 37, "code": "...", "url": "..."}
}
```

`vorige` bevat dezelfde velden als `uploads`, plus `volledig`. `kliks.vorige` is `null` bij meer dan 15 dagen. Items zonder
aanmaaktijd, zoals uit een oude back-up, tellen niet mee. `volledig` is `false` als de periode begint vóór `sinds`.

</details>

## Statuscodes

| Code | Betekenis |
| --- | --- |
| 400 | Ongeldig verzoek |
| 401 | Sleutel onbekend of ingetrokken |
| 403 | Recht ontbreekt |
| 404 | Niet gevonden |
| 405 | Verkeerde methode |
| 429 | Te veel verzoeken |

## Tips

- Download een Discord-bijlage in je bot en stuur de inhoud mee als `file`. AngstDrop haalt zelf geen bestanden van een opgegeven adres op.
- Geef een bot die alleen uploadt niet het recht `verwijderen`.
- Een complete bot staat in de map [`bot/`](bot.md).
