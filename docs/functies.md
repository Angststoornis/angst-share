# Functies

[← Terug naar de README](../README.md)

## Delen

- **Links:** kies een eigen naam, een verloopdatum, een wachtwoord (minimaal 8 tekens) of een maximum aantal keer openen.
- **Korte namen:** geef een album of gedeelde map een naam via **Archief > Beheren > Eigen korte naam**. Met de
  meegeleverde Docker-opzet werkt dan `deel.example.com/zomer-2026`; zonder die opzet wordt het `/?zomer-2026`.
- **Voorbeeld in apps:** pas via **Beheren** de beschrijving en de omslagfoto aan die Discord en WhatsApp tonen.
  Beveiligde links laten niets van de inhoud zien.
- **ShareX:** download de instellingenbestanden bij **Instellingen > ShareX**.
- **Gedeelde mappen:** bestanden uit een verlopen of verwijderde map zijn niet meer openbaar. Toch delen kan met
  **Archief > Beheren > Weer openbaar maken**.

## Foto's zonder locatie

Nieuwe JPEG-, PNG- en WebP-foto's verliezen hun GPS-locatie, cameragegevens en tijdstip, zonder kwaliteitsverlies.
Video's en HEIC blijven ongewijzigd. Bij **Instellingen > Foto's zonder locatie** zet je dit uit of schoon je bestaande
foto's eenmalig op. Dat opschonen kan niet ongedaan worden gemaakt.

## Prullenbak

Verwijderde items blijven 7 dagen bewaard en zijn met één klik terug te zetten. Je kunt 0 tot 90 dagen instellen;
bij 0 worden items meteen definitief verwijderd. Verlopen en opgebruikte links gaan altijd direct weg. De prullenbak telt
niet mee voor je opslaglimiet, maar gebruikt wel schijfruimte.

## Back-up en herstel

Bij **Instellingen > Back-up** download je alles als zip.

- **Bewaar de zip veilig.** Er staan wachtwoordhashes van beveiligde links in.
- **Niet in de back-up:** je wachtwoord, de ShareX-sleutel, de Discord-webhook, de tweestapsverificatie en `ANGSTDROP_SLEUTEL`.
- **Herstellen** kan alleen met een ongewijzigde back-up van AngstDrop, tot 4 GB per bestand. AngstDrop controleert
  eerst de hele zip en bewaart een kopie van je huidige gegevens, zodat je het herstel ongedaan kunt maken.
- **Grote back-up:** zet de zip in de map `herstel/` naast `index.php` en kies hem in de lijst.

## Beveiliging

- Je wachtwoord wordt bij de eerste keer inloggen gehasht in `config.php`.
- Tweestapsverificatie zet je aan bij **Instellingen > Tweestapsverificatie**.
- Te veel foute wachtwoorden of onbekende links worden tijdelijk geblokkeerd. Het beveiligingslogboek toont wat er gebeurde.
- Uploads krijgen op de schijf een willekeurige naam en worden nooit als script uitgevoerd.
- Publieke pagina's hebben een Content-Security-Policy; de beheerpagina nog niet.
- Met [versleuteling](installatie.md#versleuteling-aanzetten) gebruikt AngstDrop AES-256-CTR met een HMAC-SHA256-controle per
  blok van 64 KB. Een aangepast bestand wordt niet meer uitgeleverd. Bestandsnamen en groottes blijven leesbaar in `gegevens.php`.
- Het toegangslog in de Docker-opzet bevat geen sleutels of codes uit adressen.
