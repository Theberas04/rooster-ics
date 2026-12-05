"""
generate_ics.py – Zet shift-data (van parse_rooster.py) om naar een .ics bestand.
"""

import hashlib
import textwrap
from datetime import datetime, timezone


PRODID = "-//Rooster Thomas Werdens//rooster-ics//NL"
TZID   = "Europe/Amsterdam"


def _ics_dt(dt: datetime) -> str:
    """'20261214T123000' (lokale tijd met TZID)."""
    return dt.strftime("%Y%m%dT%H%M%S")


def _fold(line: str) -> str:
    """RFC 5545 line-folding: max 75 octets, vervolg begint met spatie."""
    if len(line.encode()) <= 75:
        return line
    result = []
    while line:
        # Neem maximaal 75 bytes
        chunk = line.encode()[:75].decode("utf-8", errors="ignore")
        result.append(chunk)
        line = line[len(chunk):]
        if line:
            line = " " + line  # vervolgregels beginnen met spatie
    return "\r\n".join(result)


def _escape(s: str) -> str:
    """RFC 5545 tekst-escaping."""
    return (s
            .replace("\\", "\\\\")
            .replace(";",  "\\;")
            .replace(",",  "\\,")
            .replace("\n", "\\n"))


def _uid(shift: dict) -> str:
    key = f"{shift['start'].isoformat()}@rooster.werdens"
    return hashlib.md5(key.encode()).hexdigest() + "@rooster.werdens"


def build_ics(data: dict) -> str:
    """
    Bouwt een volledig VCALENDAR-string van parsed rooster-data.
    data: dict zoals teruggegeven door parse_rooster.parse_pdf()
    """
    name  = _escape(data.get("name", "Rooster"))
    week  = data.get("week", "?")
    now   = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        f"X-WR-CALNAME:Rooster {name}",
        f"X-WR-CALDESC:Week {week} – automatisch gegenereerd vanuit PDF-rooster",
        "X-WR-TIMEZONE:" + TZID,
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        # Tijdzonedefinitie (vereenvoudigd CET/CEST)
        "BEGIN:VTIMEZONE",
        f"TZID:{TZID}",
        "BEGIN:STANDARD",
        "DTSTART:19701025T030000",
        "RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=10",
        "TZOFFSETFROM:+0200",
        "TZOFFSETTO:+0100",
        "TZNAME:CET",
        "END:STANDARD",
        "BEGIN:DAYLIGHT",
        "DTSTART:19700329T020000",
        "RRULE:FREQ=YEARLY;BYDAY=-1SU;BYMONTH=3",
        "TZOFFSETFROM:+0100",
        "TZOFFSETTO:+0200",
        "TZNAME:CEST",
        "END:DAYLIGHT",
        "END:VTIMEZONE",
    ]

    for shift in data.get("shifts", []):
        summary_parts = [p for p in [
            shift.get("jobname", ""),
            shift.get("projectname", ""),
        ] if p]
        summary = _escape(summary_parts[0] if summary_parts else shift.get("service", "Dienst"))

        desc_parts = []
        for lbl, key in [
            ("Project",  "projectname"),
            ("Job",      "jobname"),
            ("Service",  "service"),
            ("Pauze",    None),
            ("Uren",     None),
        ]:
            if key:
                val = shift.get(key, "")
                if val:
                    desc_parts.append(f"{lbl}: {val}")
            elif lbl == "Pauze" and shift.get("brk"):
                desc_parts.append(f"Pauze: {shift['brk']:.2f} u")
            elif lbl == "Uren" and shift.get("hrs"):
                desc_parts.append(f"Uren: {shift['hrs']:.2f} u")
        if shift.get("overnight"):
            desc_parts.append("⚠ Nachtdienst (loopt door naar volgende dag)")

        description = _escape("\\n".join(desc_parts))
        location    = _escape(shift.get("service", ""))

        lines += [
            "BEGIN:VEVENT",
            f"UID:{_uid(shift)}",
            f"DTSTAMP:{now}",
            f"DTSTART;TZID={TZID}:{_ics_dt(shift['start'])}",
            f"DTEND;TZID={TZID}:{_ics_dt(shift['end'])}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{description}",
            f"LOCATION:{location}",
            "END:VEVENT",
        ]

    lines.append("END:VCALENDAR")

    # RFC 5545: CRLF + line-folding
    return "\r\n".join(_fold(l) for l in lines) + "\r\n"


def pdf_to_ics(pdf_path: str, ics_path: str) -> dict:
    """
    Handige combinatie: parse PDF en schrijf .ics in één stap.
    Geeft de parsed data terug zodat de caller er iets mee kan doen.
    """
    from parse_rooster import parse_pdf
    data = parse_pdf(pdf_path)
    ics  = build_ics(data)
    with open(ics_path, "w", encoding="utf-8") as f:
        f.write(ics)
    return data


if __name__ == "__main__":
    import sys, json

    if len(sys.argv) < 3:
        print("Gebruik: python3 generate_ics.py <rooster.pdf> <output.ics>")
        sys.exit(1)

    pdf_path = sys.argv[1]
    ics_path = sys.argv[2]

    data = pdf_to_ics(pdf_path, ics_path)

    def _default(o):
        return o.isoformat() if hasattr(o, "isoformat") else str(o)

    print(f"✓ {len(data['shifts'])} shift(s) → {ics_path}")
    print(json.dumps(data, indent=2, default=_default, ensure_ascii=False))
