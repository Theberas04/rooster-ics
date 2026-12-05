# Rooster → Agenda

Upload je rooster-PDF en zet je diensten direct in Google Calendar, Outlook, Apple Calendar of een ander agendaprogramma.

## Werking

1. Upload de PDF via de webpagina
2. De app parst datums, tijden, projectnamen en detecteert nachtdiensten automatisch
3. Je klikt op de knop voor jouw agenda-app
4. De app abonneert zich op de URL — de volgende keer dat je een nieuwe PDF uploadt, wordt je agenda **automatisch bijgewerkt**

## Vereisten

- Python 3.9+
- [pymupdf](https://pymupdf.readthedocs.io/): `pip install pymupdf`

## Starten

```bash
python3 server.py --port 8765
```

Open dan: http://localhost:8765

## Als dienst (Proxmox LXC / Debian)

```bash
sudo bash install.sh 8765
```

## Bestanden

| Bestand | Functie |
|---|---|
| `server.py` | HTTP-server (upload + agenda-links) |
| `parse_rooster.py` | PDF-parser |
| `generate_ics.py` | iCal-generator |
| `rooster.ics` | Gegenereerd kalenderbestand (na eerste upload) |
| `install.sh` | Systemd-dienst installer |

## Agenda-apps

| App | Methode |
|---|---|
| Google Calendar | Klikt op knop → abonnement via webcal:// |
| Outlook | Klikt op knop → "Subscribe from web" |
| Apple Calendar | webcal:// link opent direct |
| Andere | Plak de webcal:// URL als nieuw abonnement |

## Auteursrecht

Alle rechten voorbehouden – Thomas Werdens
