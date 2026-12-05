# Rooster ICS – Google Play Store Indieningsgids

## Vaste instellingen (kun je later NIET meer wijzigen)

| Veld | Waarde |
|---|---|
| Pakket-ID | `nl.werdens.roosterics` |
| Standaardtaal | English (United States) |
| App-type | App |
| Gratis/betaald | Gratis |

---

## Stap 1 — Google Play Console

1. Ga naar https://play.google.com/console
2. Klik **Nieuwe app maken**
3. Vul in:
   - Naam: `Rooster ICS – Schedule to Cal`
   - Standaardtaal: **English (United States)**
   - App of game: **App**
   - Gratis of betaald: **Gratis**
4. Accepteer de Play-overeenkomsten → **App maken**

---

## Stap 2 — App-bundel uploaden

1. Ga naar **Productie** → **Nieuwe release maken**
2. Upload: `app-winkel-release.aab`
3. Release-naam: `1.0.0 · First release`
4. Release-opmerkingen (kopieer exact):

```
<en-US>
Welcome to Rooster ICS!

Upload your work schedule PDF and instantly see your shifts in a built-in calendar. Subscribe to your schedule in Google Calendar, Outlook, Klender or any other calendar app — and get automatic updates every time you upload a new PDF.

✅ Monthly calendar view with day and night shifts
✅ One-tap calendar subscription
✅ Overnight shift detection
✅ Works with all calendar apps
</en-US>
<nl-NL>
Welkom bij Rooster ICS!

Upload je werkrooster-PDF en zie je diensten direct in een ingebouwde kalender. Abonneer je op je rooster in Google Calendar, Outlook, Klender of elke andere agenda-app — en ontvang automatische updates elke keer dat je een nieuwe PDF uploadt.

✅ Maandkalender met dag- en nachtdiensten
✅ Agenda-abonnement met één tik
✅ Automatische herkenning van nachtdiensten
✅ Werkt met alle agenda-apps
</nl-NL>
```

---

## Stap 3 — Winkelvermelding (Engels)

Ga naar **Winkelvermelding** → **Engels (standaard)**

| Veld | Waarde |
|---|---|
| App-naam | `Rooster ICS – Schedule to Cal` |
| Korte beschrijving | `Turn your work schedule PDF into a calendar subscription in seconds.` |
| Volledige beschrijving | *(zie store/en.md)* |
| App-icoon | `store/icon-512.png` (512×512) |
| Feature graphic | `store/feature-graphic.png` (1024×500) |
| Schermafbeeldingen | `store/screenshots/phone-*.png` (1080×1920, minimaal 2) |

**Nederlandse vertaling toevoegen:**
Klik op **Vertaling toevoegen** → Nederlands → vul in met inhoud uit `store/nl.md`

---

## Stap 4 — Privacyverklaring

URL: `https://theberas04.github.io/rooster-ics/store/privacy.html`

*(GitHub Pages is actief op de repo — zie stap hieronder als de pagina nog niet bereikbaar is)*

---

## Stap 5 — Gegevensveiligheid (Data safety)

Beantwoord de vragen als volgt:

| Vraag | Antwoord |
|---|---|
| Verzamelt je app gegevens van gebruikers? | **Nee** |
| Deelt je app gegevens met derden? | **Nee** |
| Is alle datatransmissie versleuteld? | **Ja** (HTTPS/TLS) |
| Kunnen gebruikers een verzoek indienen voor het verwijderen van gegevens? | **Nee** (er worden geen gegevens verzameld) |

---

## Stap 6 — Inhoudsclassificatie

Start de vragenlijst in Play Console onder **Inhoudsclassificatie**:

| Categorie | Antwoord |
|---|---|
| Geweld | Nee |
| Seks | Nee |
| Taal | Nee |
| Producten/diensten | Nee |
| Drugs | Nee |
| Doelgroep | Iedereen (18+) |
| Reclame | Nee |

Verwacht classificatie: **PEGI 3 / Everyone**

---

## Stap 7 — App-toegang

Onder **App-toegang**: kies **Alle functies werken zonder speciale toegang**

---

## Stap 8 — Gesloten test (VEREIST door Google)

Google vereist een gesloten test met minimaal 12 testers gedurende 14 aaneengesloten dagen voordat je naar productie mag.

1. Ga naar **Testen** → **Gesloten test** → **Testers beheren**
2. Voeg minimaal 12 Google-accounts toe als tester
3. Wacht 14 dagen
4. Daarna is de **Productie**-knop beschikbaar

---

## Wat alleen jij kunt doen

- Ontwikkelaarsaccount aanmaken + betaalprofiel instellen (eenmalig $25)
- De AAB uploaden en de vragenlijsten accepteren
- De gesloten test starten en testers uitnodigen
- De definitieve publicatie goedkeuren

---

## Keystore-backup

**BEWAAR DIT BESTAND GOED — ZONDER KEYSTORE KUN JE GEEN UPDATES UITBRENGEN**

- Bestand: `android/roosterics.p12` (staat lokaal, niet in git)
- Wachtwoord: `roosterics2026`
- Alias: `roosterics`
- Type: PKCS12

Maak een kopie op een veilige plek (bijv. externe schijf of wachtwoordmanager).
