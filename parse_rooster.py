"""
parse_rooster.py – Parst een Werdens-stijl rooster-PDF (Schedule Thomas Werdens)
en geeft een lijst van shift-dicts terug.

Vereist: pymupdf (pip install pymupdf)
"""

import sys
import re
from datetime import datetime, timedelta, date as date_type


DAY_EN_NL = {
    "monday":    "Maandag",   "tuesday":  "Dinsdag",
    "wednesday": "Woensdag",  "thursday": "Donderdag",
    "friday":    "Vrijdag",   "saturday": "Zaterdag",
    "sunday":    "Zondag",
}


def _parse_date(s: str) -> date_type:
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Kan datum niet parsen: {s!r}")


def _make_dt(d: date_type, hh_mm: str) -> datetime:
    h, m = map(int, hh_mm.split(":"))
    return datetime(d.year, d.month, d.day, h, m)


def parse_pdf(pdf_path: str) -> dict:
    """
    Geeft een dict terug:
      {
        'week': int | None,
        'name': str,
        'contract_hours': float,
        'planned_hours': float,
        'shifts': [
          {
            'date': date,  'day': str,
            'start': datetime, 'end': datetime, 'overnight': bool,
            'service': str, 'projectname': str, 'jobname': str,
            'brk': float, 'hrs': float,
          },
          ...
        ]
      }
    """
    try:
        import pymupdf
    except ImportError:
        raise ImportError("pymupdf niet gevonden. Installeer via: pip install pymupdf")

    doc = pymupdf.open(pdf_path)
    full_text = "".join(page.get_text() for page in doc)
    doc.close()
    return _parse_text(full_text)


# Patroon voor een shift met tijden: HH:MM / HH:MM / datum / dag
_SHIFT_WITH_TIMES = re.compile(
    r"(\d{2}:\d{2})\n"                           # starttijd
    r"(\d{2}:\d{2})\n"                           # eindtijd
    r"(\d{2}-\d{2}-\d{4})\n"                     # datum
    r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\n"  # dag
    r"(.*?)"                                      # metadata (greedy stopt voor …)
    r"(?=\d{2}:\d{2}\n\d{2}:\d{2}\n|\d{2}-\d{2}-\d{4}\n|\Z)",  # volgende shift of einde
    re.DOTALL | re.IGNORECASE,
)

# Vrije dag: alleen datum + dag (geen tijden)
_FREE_DAY = re.compile(
    r"(\d{2}-\d{2}-\d{4})\n"
    r"(Saturday|Sunday|Monday|Tuesday|Wednesday|Thursday|Friday)\n",
    re.IGNORECASE,
)

# Nummers (brk / hrs) in metadata
_NUM_RE = re.compile(r"^\d+([,\.]\d+)?$")


def _parse_meta(raw: str) -> dict:
    """
    Verwerk de metadata-tekst na 'DagNaam\n'.
    Geeft: {'service', 'projectname', 'jobname', 'brk', 'hrs'}
    """
    SKIP = {
        "day", "date", "start", "end", "service", "room",
        "projectname", "jobname", "brk", "hrs",
        "contract hours", "planned hours", "schedule", "week",
    }
    tokens = [t.strip() for t in raw.splitlines() if t.strip()]

    text_parts = []
    numbers    = []
    for tok in tokens:
        if tok.lower() in SKIP:
            continue
        if _NUM_RE.match(tok):
            numbers.append(float(tok.replace(",", ".")))
        else:
            text_parts.append(tok)

    # Layout in de PDF (na dagnaam):
    #  projectname (optioneel), jobname (één of meer regels), service (laatste tekstregel)
    #  nummers: ...  brk  hrs  (laatste twee)
    hrs_val = numbers[-1] if numbers else 0.0
    brk_val = numbers[-2] if len(numbers) >= 2 else 0.0

    if len(text_parts) == 0:
        service = projectname = jobname = ""
    elif len(text_parts) == 1:
        service = text_parts[0]
        projectname = jobname = ""
    elif len(text_parts) == 2:
        projectname = text_parts[0]
        service     = text_parts[1]
        jobname     = ""
    else:
        # Eerste = projectname, laatste = service, tussenin = jobname
        projectname = text_parts[0]
        service     = text_parts[-1]
        jobname     = " ".join(text_parts[1:-1])

    return {
        "service":     service,
        "projectname": projectname,
        "jobname":     jobname,
        "brk":         brk_val,
        "hrs":         hrs_val,
    }


def _parse_text(text: str) -> dict:
    result = {
        "week":           None,
        "name":           "",
        "contract_hours": 0.0,
        "planned_hours":  0.0,
        "shifts":         [],
    }

    # Week-nummer
    m = re.search(r"Week[:\s]+(\d+)", text, re.IGNORECASE)
    if m:
        result["week"] = int(m.group(1))

    # Naam
    m = re.search(r"Schedule\s+(.+)", text, re.IGNORECASE)
    if m:
        result["name"] = m.group(1).strip()

    # Contract / planned hours (eerste twee komma-decimalen in de tekst)
    floats = [float(h.replace(",", "."))
              for h in re.findall(r"\b\d+[,\.]\d+\b", text)]
    if len(floats) >= 2:
        result["contract_hours"] = floats[0]
        result["planned_hours"]  = floats[1]

    # ----------------------------------------------------------------
    # Verwerk alle shifts met tijden
    # ----------------------------------------------------------------
    for m in _SHIFT_WITH_TIMES.finditer(text):
        start_t, end_t, date_s, day_en, meta_raw = m.groups()

        d = _parse_date(date_s)

        # Overnight-detectie
        sh, sm = map(int, start_t.split(":"))
        eh, em = map(int, end_t.split(":"))
        overnight = (eh * 60 + em) <= (sh * 60 + sm)
        end_date  = d + timedelta(days=1) if overnight else d

        meta = _parse_meta(meta_raw)

        result["shifts"].append({
            "date":        d,
            "day":         DAY_EN_NL.get(day_en.lower(), day_en.capitalize()),
            "start":       _make_dt(d, start_t),
            "end":         _make_dt(end_date, end_t),
            "overnight":   overnight,
            **meta,
        })

    return result


if __name__ == "__main__":
    import json

    path = sys.argv[1] if len(sys.argv) > 1 else "rooster.pdf"
    data = parse_pdf(path)

    def _default(o):
        return o.isoformat() if hasattr(o, "isoformat") else str(o)

    print(json.dumps(data, indent=2, default=_default, ensure_ascii=False))
