# Ontwikkelen

[← Terug naar de README](../README.md)

## Indeling

```text
file-sharing/     De webapp: index.php is de ingang, src/ bevat de onderdelen
bot/              De Discord-bot
tests/webapp/     Tests voor de webapp
tests/bot/        Tests voor de bot
docs/             Documentatie en schermafbeeldingen
avatar/           Logo en avatar
```

De belangrijkste onderdelen in `file-sharing/src/`:

| Bestand | Taak |
| --- | --- |
| `aanvraag.php` | Verzoeken van bezoekers en ShareX |
| `api.php` | De bot-API |
| `beheer-acties.php`, `beheer-pagina.php` | Formulieren en de beheerpagina |
| `basis.php` | Gegevens veilig lezen en schrijven |
| `opslag.php`, `versleuteling.php` | Uploads, prullenbak en versleuteling |
| `herstel.php` | Back-ups terugzetten |

Komt er een onderdeel bij, zet het dan ook in de lijst in `index.php`.

## Testen

Je hebt PHP 8.1 of nieuwer en Python 3.11 of nieuwer nodig. De tests werken op een kopie in een tijdelijke map en sturen niets
naar Discord.

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r tests/requirements.txt && playwright install chromium
```

```bash
for t in tests/webapp/*.py; do python "$t" file-sharing/index.php || echo "MISLUKT: $t"; done
```

```bash
python tests/bot/configtest.py bot && python tests/bot/bottest.py file-sharing/index.php bot && python tests/bot/wrappedbottest.py file-sharing/index.php bot
```

GitHub draait alle tests bij elke pull request en bij elke wijziging op `main`.
