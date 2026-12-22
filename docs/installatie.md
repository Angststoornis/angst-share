# Installatie

[← Terug naar de README](../README.md)

Volg eerst [Snel starten](../README.md#snel-starten). Hieronder staat alles daarna.

## Instellingen van de stack

Zet deze variabelen in Portainer bij de stack, of in een bestand `.env` naast het compose-bestand.

| Variabele | Standaard | Betekenis |
| --- | --- | --- |
| `ANGSTDROP_MAP` | `/root/Docker/file-sharing` | Map met de app en je uploads |
| `ANGSTDROP_LUISTER` | `0.0.0.0` | Adres waarop poort 8088 luistert |
| `ANGSTDROP_SLEUTEL` | leeg | Sleutel voor [versleuteling](#versleuteling-aanzetten) |
| `ANGSTDROP_PROXY` | leeg | Alleen van dit adres of bereik het bezoekers-IP van Cloudflare geloven |

Gebruik je Portainer, plak dan de inhoud van [`angstdrop-compose.yml`](../angstdrop-compose.yml) in een nieuwe stack.
De container maakt de webserver eigenaar van de map in `ANGSTDROP_MAP`. Gebruik daarom een kopie en niet de git-map zelf.

## Je eigen domein

AngstDrop maakt links met het domein waarop je de pagina opent. Wil je één vast domein, vul dat dan in bij
**Instellingen > Domein**. Doe dit ook als je de app of de bot soms via een lokaal adres gebruikt. Download daarna je
ShareX-bestanden opnieuw.

### Cloudflare Tunnel

Draait `cloudflared` direct op de server, verwijs je domein dan naar `http://localhost:8088` en laat het pad leeg.
Zet ook `ANGSTDROP_LUISTER=127.0.0.1`, zodat de poort alleen lokaal bereikbaar is.

Draait `cloudflared` in een container, dan kan de poort helemaal dicht:

1. Maak eenmalig een netwerk.

   ```bash
   docker network create angstdrop
   ```

2. Zet de `cloudflared`-container ook in dat netwerk.
3. Start [`angstdrop-compose-zonder-poort.yml`](../angstdrop-compose-zonder-poort.yml) in plaats van `angstdrop-compose.yml`.
4. Verwijs je domein in Cloudflare Zero Trust naar `http://file-sharing:80`.
5. Controleer dat je domein werkt en dat `http://<ip-van-je-server>:8088` niet meer opent.

Doe stap 3 en 4 kort na elkaar, want ertussen is de site even onbereikbaar.

## Bijwerken

Maak eerst een back-up bij **Instellingen > Back-up**. Haal dan de nieuwe versie op:

```bash
git -C /root/angst-share pull
```

```bash
cp -r /root/angst-share/file-sharing/. /root/Docker/file-sharing/
```

```bash
docker compose -f /root/angst-share/angstdrop-compose.yml up -d --force-recreate
```

- `config.php`, je links en je uploads blijven staan.
- Kopieer altijd `index.php` en de hele map `src/` samen.
- Had je `BASIS_URL` in `index.php` aangepast, dan wordt die overschreven. Een domein bij **Instellingen > Domein** blijft wel staan.
- Gebruik je Portainer, plak dan ook de nieuwe inhoud van het compose-bestand in je stack en kies **Update the stack**.

## Versleuteling aanzetten

Maak een sleutel en zet hem als `ANGSTDROP_SLEUTEL` bij je stack:

```bash
openssl rand -hex 32
```

Nieuwe bestanden staan daarna versleuteld op de schijf. Bestaande bestanden zet je om bij **Instellingen > Versleuteling**.

> [!WARNING]
> Bewaar de sleutel ook buiten de server. Raak je hem kwijt of verander je hem, dan zijn je versleutelde bestanden niet
> meer te openen. De sleutel zit niet in de back-up.

## Problemen oplossen

| Probleem | Oplossing |
| --- | --- |
| "Stel eerst een eigen wachtwoord in" | Zet in `config.php` een wachtwoord van minimaal 8 tekens |
| Wachtwoord vergeten | Zet een nieuw leesbaar wachtwoord in `config.php`; na het inloggen wordt het weer gehasht |
| Telefoon met tweestapscodes kwijt | Maak een leeg bestand `2fa-uit` in de map van de app, log in en verwijder het bestand |
| "src/….php ontbreekt" | Kopieer de hele map `src/` opnieuw |
| Links wijzen naar een lokaal adres | Vul je domein in bij **Instellingen > Domein** |

Zonder Docker heb je PHP 8.1 of nieuwer nodig, met `mbstring`, `openssl` en `fileinfo`. Gebruik Apache met
`AllowOverride All`: de uploadmap wordt met een `.htaccess`-bestand afgeschermd. Op Nginx moet je `bestanden/`,
`herstel/` en `src/` zelf blokkeren.
