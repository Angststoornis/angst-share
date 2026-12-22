# AngstDrop (angst-share)

Zelf-gehoste tool om bestanden en foto's te delen, links te verkorten en albums te maken, met ShareX-ondersteuning,
een bot-API en een Discord-bot. De app is PHP zonder database; de bot is Python.

| Map of bestand | Inhoud |
| --- | --- |
| `file-sharing/` | De webapp: `index.php` en `src/` (altijd samen neerzetten) |
| `angstdrop-compose.yml` | Docker-stack met poort 8088 |
| `angstdrop-compose-zonder-poort.yml` | Docker-stack voor cloudflared in hetzelfde Docker-netwerk |
| `bot/` | Discord-bot |
| `avatar/` | Avatars voor de bot |
| `angstdrop-tests/`, `tests/` | Tests voor de webapp en de bot |

## Webapp installeren

```bash
git clone https://github.com/Angststoornis/angst-share.git /root/angst-share
```

```bash
mkdir -p /root/Docker/file-sharing && cp -r /root/angst-share/file-sharing/. /root/Docker/file-sharing/
```

```bash
cp -n /root/Docker/file-sharing/config.voorbeeld.php /root/Docker/file-sharing/config.php
```

1. Zet je eigen wachtwoord (minimaal 8 tekens) in `/root/Docker/file-sharing/config.php`.
2. Gebruik je een ander domein? Pas `BASIS_URL` bovenin `index.php` aan.
3. Maak een Docker-stack van `angstdrop-compose.yml`.

Bijwerken, versleuteling, back-ups en Cloudflare: zie [AngstDrop-LEESMIJ.txt](AngstDrop-LEESMIJ.txt).
De API staat in [AngstDrop-API.txt](AngstDrop-API.txt).

## Discord-bot starten

Kopieer `bot/config.voorbeeld.env` naar `bot/config.env`, vul je sleutels in en start:

```bash
sh bot/start.sh
```

Zie [LEESMIJ-BOT.txt](LEESMIJ-BOT.txt) voor alle stappen en commando's.

`config.php` en `config.env` staan in `.gitignore`. Zet je wachtwoord en sleutels nooit in de voorbeeldbestanden.

## Testen

Nodig: PHP 8.1 of nieuwer, Python 3.11 of nieuwer, `requests` en de pakketten uit `bot/requirements.txt`
(`csptest.py` heeft ook `playwright` met Chromium nodig). De tests draaien op een kopie in een tijdelijke map.
GitHub draait ze ook bij elke pull request en elke wijziging op `main` (`.github/workflows/tests.yml`).

```bash
for t in angstdrop-tests/*.py; do python3 "$t" file-sharing/index.php || echo "MISLUKT: $t"; done
```

```bash
python3 tests/configtest.py bot && python3 tests/bottest.py file-sharing/index.php bot && python3 tests/wrappedbottest.py file-sharing/index.php bot
```
