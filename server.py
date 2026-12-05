#!/usr/bin/env python3
"""
server.py – Rooster → iCal webserver
Upload een rooster-PDF, kies je agenda-app, klaar.

Gebruik:
  python3 server.py [--port 8765] [--host 0.0.0.0]

Endpoints:
  GET  /           – uploadpagina + agenda-knoppen
  POST /upload     – verwerkt PDF, redirect naar /
  GET  /rooster.ics – serveert de gegenereerde .ics
  GET  /status     – JSON-status (laatste upload, aantal shifts)
"""

import argparse
import io
import json
import logging
import os
import sys
import threading
import time
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# Zorg dat parse_rooster en generate_ics in hetzelfde pad staan
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

try:
    from parse_rooster import parse_pdf
    from generate_ics import build_ics
except ImportError as e:
    sys.exit(f"Ontbrekend bestand: {e}. Zorg dat parse_rooster.py en generate_ics.py naast server.py staan.")

ICS_PATH    = HERE / "rooster.ics"
STATUS_PATH = HERE / "status.json"

_lock   = threading.Lock()
_status = {
    "last_upload":    None,
    "week":           None,
    "name":           None,
    "shifts":         0,
    "contract_hours": 0,
    "planned_hours":  0,
    "error":          None,
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("rooster-ics")


# ──────────────────────────────────────────────────────────────────────────────
# HTML
# ──────────────────────────────────────────────────────────────────────────────

HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="nl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rooster → Agenda</title>
<style>
  :root {{
    --bg: #f5f5f7; --card: #fff; --accent: #0071e3;
    --text: #1d1d1f; --sub: #6e6e73; --border: #d2d2d7;
    --green: #28a745; --red: #dc3545; --warn: #ff9500;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
          background: var(--bg); color: var(--text); min-height: 100vh; }}
  .wrap {{ max-width: 680px; margin: 0 auto; padding: 2rem 1rem; }}
  h1 {{ font-size: 2rem; font-weight: 700; margin-bottom: .3rem; }}
  .sub {{ color: var(--sub); margin-bottom: 2rem; }}

  .card {{ background: var(--card); border: 1px solid var(--border);
            border-radius: 16px; padding: 1.5rem; margin-bottom: 1.5rem; }}
  .card h2 {{ font-size: 1.1rem; font-weight: 600; margin-bottom: 1rem; }}

  /* Upload */
  .drop-zone {{
    border: 2px dashed var(--border); border-radius: 12px;
    padding: 2rem; text-align: center; cursor: pointer;
    transition: border-color .2s, background .2s;
  }}
  .drop-zone.over {{ border-color: var(--accent); background: #e8f0fe; }}
  .drop-zone input[type=file] {{ display: none; }}
  .drop-zone p {{ color: var(--sub); margin-top: .5rem; font-size: .9rem; }}
  .btn-upload {{
    display: inline-block; margin-top: 1rem; padding: .6rem 1.4rem;
    background: var(--accent); color: #fff; border: none; border-radius: 8px;
    font-size: 1rem; cursor: pointer; font-weight: 600;
  }}
  .btn-upload:hover {{ background: #0062c4; }}

  /* Status */
  .pill {{
    display: inline-block; padding: .2rem .7rem; border-radius: 20px;
    font-size: .8rem; font-weight: 600; margin-left: .5rem;
  }}
  .pill-ok  {{ background: #d4edda; color: #155724; }}
  .pill-err {{ background: #f8d7da; color: #721c24; }}
  .pill-none{{ background: #e2e3e5; color: #383d41; }}
  .meta {{ color: var(--sub); font-size: .9rem; margin-top: .5rem; }}

  /* Agenda knoppen */
  .cal-grid {{
    display: grid; grid-template-columns: 1fr 1fr; gap: .8rem;
    margin-top: 1rem;
  }}
  @media(max-width:420px){{ .cal-grid{{ grid-template-columns: 1fr; }} }}
  .cal-btn {{
    display: flex; align-items: center; gap: .7rem;
    padding: .75rem 1rem; border-radius: 12px; border: 1px solid var(--border);
    text-decoration: none; color: var(--text); background: var(--card);
    font-weight: 600; font-size: .95rem; transition: box-shadow .2s;
  }}
  .cal-btn:hover {{ box-shadow: 0 4px 12px rgba(0,0,0,.12); }}
  .cal-btn .icon {{ font-size: 1.5rem; }}
  .cal-btn.disabled {{ opacity: .4; pointer-events: none; cursor: default; }}

  /* URL-box */
  .url-box {{
    display: flex; gap: .5rem; margin-top: .8rem;
  }}
  .url-box input {{
    flex: 1; padding: .5rem .8rem; border: 1px solid var(--border);
    border-radius: 8px; font-family: monospace; font-size: .85rem;
    background: var(--bg); color: var(--text);
  }}
  .url-box button {{
    padding: .5rem 1rem; border: none; border-radius: 8px;
    background: var(--accent); color: #fff; cursor: pointer; font-weight: 600;
  }}

  .notice {{ font-size: .82rem; color: var(--sub); margin-top: .6rem; }}
  .overnight-badge {{
    display: inline-block; padding: .15rem .5rem; border-radius: 6px;
    background: #fff3cd; color: #856404; font-size: .78rem; margin-left: .4rem;
  }}

  /* Shifts tabel */
  .shifts {{ width: 100%; border-collapse: collapse; font-size: .88rem; }}
  .shifts th {{ text-align: left; padding: .4rem .6rem; color: var(--sub);
                 border-bottom: 1px solid var(--border); font-weight: 600; }}
  .shifts td {{ padding: .4rem .6rem; border-bottom: 1px solid var(--border); }}
  .shifts tr:last-child td {{ border-bottom: none; }}

  /* ── Kalender ── */
  .cal-nav {{
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 1rem;
  }}
  .cal-nav button {{
    background: none; border: 1px solid var(--border); border-radius: 8px;
    padding: .3rem .8rem; cursor: pointer; font-size: 1rem; color: var(--text);
  }}
  .cal-nav button:hover {{ background: var(--bg); }}
  .cal-nav span {{ font-weight: 700; font-size: 1.1rem; }}

  .cal-grid-week {{
    display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px;
    margin-bottom: .3rem;
  }}
  .cal-day-name {{
    text-align: center; font-size: .75rem; font-weight: 600;
    color: var(--sub); padding: .2rem 0;
  }}
  .cal-grid-days {{
    display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px;
  }}
  .cal-cell {{
    min-height: 64px; border-radius: 10px; padding: .35rem .4rem;
    background: var(--bg); position: relative; cursor: default;
  }}
  .cal-cell.other-month {{ opacity: .35; }}
  .cal-cell.today {{ box-shadow: inset 0 0 0 2px var(--accent); }}
  .cal-cell.has-shift {{ background: #dbeafe; cursor: pointer; }}
  .cal-cell.has-night  {{ background: #ede9fe; }}
  .cal-cell:hover.has-shift,
  .cal-cell:hover.has-night {{ box-shadow: 0 2px 8px rgba(0,0,0,.12); }}
  .cal-num {{
    font-size: .82rem; font-weight: 600; color: var(--sub);
  }}
  .cal-cell.today .cal-num {{ color: var(--accent); }}
  .cal-cell.has-shift .cal-num,
  .cal-cell.has-night .cal-num {{ color: var(--text); }}
  .cal-shift-pill {{
    display: block; font-size: .7rem; font-weight: 600;
    margin-top: .25rem; padding: .15rem .35rem;
    border-radius: 5px; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis;
  }}
  .pill-dag   {{ background: #0071e3; color: #fff; }}
  .pill-nacht {{ background: #5856d6; color: #fff; }}

  /* Popup */
  .cal-popup {{
    display: none; position: fixed; inset: 0; z-index: 100;
    align-items: center; justify-content: center;
    background: rgba(0,0,0,.35);
  }}
  .cal-popup.open {{ display: flex; }}
  .cal-popup-box {{
    background: var(--card); border-radius: 16px; padding: 1.5rem;
    max-width: 340px; width: 90%; box-shadow: 0 8px 32px rgba(0,0,0,.18);
  }}
  .cal-popup-box h3 {{ font-size: 1.1rem; margin-bottom: .8rem; }}
  .cal-popup-row {{ font-size: .9rem; margin-bottom: .4rem; color: var(--sub); }}
  .cal-popup-row strong {{ color: var(--text); }}
  .cal-popup-close {{
    margin-top: 1rem; width: 100%; padding: .5rem; border: none;
    border-radius: 8px; background: var(--accent); color: #fff;
    font-size: 1rem; cursor: pointer; font-weight: 600;
  }}
</style>
</head>
<body>
<div class="wrap">
  <h1>📅 Rooster → Agenda</h1>
  <p class="sub">Upload je rooster-PDF en zet het direct in je agenda.</p>

  <!-- Upload -->
  <div class="card">
    <h2>1. Upload je rooster-PDF</h2>
    <form id="uploadForm" method="POST" action="/upload" enctype="multipart/form-data">
      <div class="drop-zone" id="dropZone">
        <input type="file" name="pdf" id="pdfInput" accept=".pdf">
        <div>📄 Sleep je PDF hier naartoe</div>
        <p id="fileName">of klik om een bestand te kiezen</p>
        <button type="button" class="btn-upload" onclick="document.getElementById('pdfInput').click()">Bestand kiezen</button>
      </div>
      <div style="text-align:center;margin-top:1rem">
        <button type="submit" class="btn-upload" id="submitBtn" {disabled}>Verwerken →</button>
      </div>
    </form>
  </div>

  <!-- Status -->
  <div class="card">
    <h2>Status
      <span class="pill {pill_class}">{pill_text}</span>
    </h2>
    {status_html}
  </div>

  <!-- Agenda knoppen -->
  <div class="card {cal_disabled_class}">
    <h2>2. Voeg toe aan je agenda</h2>
    <div class="cal-grid">
      <a href="{google_url}" target="_blank" class="cal-btn {btn_disabled}">
        <span class="icon">🗓</span>Google Calendar
      </a>
      <a href="{outlook_url}" target="_blank" class="cal-btn {btn_disabled}">
        <span class="icon">📧</span>Outlook
      </a>
      <a href="{webcal_url}" class="cal-btn {btn_disabled}">
        <span class="icon">🍎</span>Apple Calendar
      </a>
      <a href="/rooster.ics" download class="cal-btn {btn_disabled}">
        <span class="icon">⬇️</span>Download .ics
      </a>
      <!-- Alleen zichtbaar in de Android-app -->
      <button id="btn-android-cal" onclick="openInAndroidCalendar()"
              class="cal-btn {btn_disabled}"
              style="display:none;border:none;cursor:pointer;width:100%;text-align:left">
        <span class="icon">📱</span>Openen in Klender / agenda
      </button>
    </div>
    <div class="notice">
      Gebruik de knop voor jouw agenda-app. Apple Calendar / Google / Outlook abonneren zich op de URL —
      bij de volgende upload wordt je agenda <strong>automatisch bijgewerkt</strong>.
    </div>
    <h2 style="margin-top:1.2rem; font-size:1rem;">Of abonneer via URL</h2>
    <div class="url-box">
      <input type="text" id="webcalUrl" value="{webcal_url_plain}" readonly>
      <button onclick="copyUrl()">Kopiëren</button>
    </div>
    <p class="notice">Plak deze URL in je agenda-app onder "Nieuw abonnement" / "Subscribe to calendar".</p>
  </div>

  <!-- Kalender -->
  {calendar_html}

  <!-- Shifts -->
  {shifts_html}

</div>
<!-- Shift-data voor de kalender -->
<script>
const SHIFTS = {cal_json};
</script>
<script>
const drop   = document.getElementById('dropZone');
const input  = document.getElementById('pdfInput');
const submit = document.getElementById('submitBtn');
const fname  = document.getElementById('fileName');

function onFile(f) {{
  if (!f || !f.name.endsWith('.pdf')) return;
  fname.textContent = f.name;
  submit.disabled = false;
  submit.style.opacity = '1';
  // Zet het bestand ook in de file-input
  const dt = new DataTransfer();
  dt.items.add(f);
  input.files = dt.files;
}}

drop.addEventListener('dragover',  e => {{ e.preventDefault(); drop.classList.add('over'); }});
drop.addEventListener('dragleave', ()  => drop.classList.remove('over'));
drop.addEventListener('drop', e => {{
  e.preventDefault(); drop.classList.remove('over');
  onFile(e.dataTransfer.files[0]);
}});
input.addEventListener('change', () => onFile(input.files[0]));
drop.addEventListener('click', e => {{ if (e.target === drop) input.click(); }});

function copyUrl() {{
  const u = document.getElementById('webcalUrl').value;
  navigator.clipboard.writeText(u).then(() => alert('URL gekopieerd!'));
}}

// ── Android-bridge detectie ───────────────────────────────────────────────
(function() {{
  if (window.Android && window.Android.isAndroidApp && window.Android.isAndroidApp()) {{
    // Toon de Klender/agenda-knop; verberg de webcal/google knoppen (minder relevant op Android)
    const btn = document.getElementById('btn-android-cal');
    if (btn) btn.style.display = 'flex';
  }}
}})();

function openInAndroidCalendar() {{
  if (!window.Android || !window.Android.openIcsFile) {{
    alert('Niet beschikbaar buiten de app.');
    return;
  }}
  // Haal het .ics-bestand op en geef het door aan de Android-schil
  fetch('/rooster.ics')
    .then(r => r.text())
    .then(ics => window.Android.openIcsFile(ics))
    .catch(() => alert('Kon rooster.ics niet ophalen.'));
}}

// ── Kalender renderer ─────────────────────────────────────────────────────
(function() {{
  if (!SHIFTS || !SHIFTS.length) return;

  const NL_MONTHS = ['januari','februari','maart','april','mei','juni',
                     'juli','augustus','september','oktober','november','december'];
  const NL_DAYS   = ['Ma','Di','Wo','Do','Vr','Za','Zo'];

  // Bouw een map: 'YYYY-MM-DD' → shift-object
  const shiftMap = {{}};
  SHIFTS.forEach(s => {{ shiftMap[s.iso_date] = s; }});

  // Bepaal startmaand vanuit de eerste shift (of vandaag)
  const firstDate  = new Date(SHIFTS[0].iso_date + 'T12:00:00');
  let viewYear  = firstDate.getFullYear();
  let viewMonth = firstDate.getMonth(); // 0-based

  function padZ(n) {{ return String(n).padStart(2,'0'); }}
  function dateKey(y,m,d) {{ return y+'-'+padZ(m+1)+'-'+padZ(d); }}

  function renderCalendar() {{
    const grid = document.getElementById('cal-days');
    const title = document.getElementById('cal-title');
    if (!grid) return;

    title.textContent = NL_MONTHS[viewMonth] + ' ' + viewYear;
    grid.innerHTML = '';

    // Eerste dag van de maand (0=zo, maar we willen ma=0)
    const first = new Date(viewYear, viewMonth, 1);
    let startDow = first.getDay(); // 0=zo
    startDow = (startDow === 0) ? 6 : startDow - 1; // omzetten naar ma=0

    const daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();
    const daysInPrev  = new Date(viewYear, viewMonth, 0).getDate();
    const today = new Date();
    const todayKey = dateKey(today.getFullYear(), today.getMonth(), today.getDate());

    // Vorige maand (grijze cellen)
    for (let i = 0; i < startDow; i++) {{
      const d = daysInPrev - startDow + 1 + i;
      const prevM = viewMonth - 1 < 0 ? 11 : viewMonth - 1;
      const prevY = viewMonth - 1 < 0 ? viewYear - 1 : viewYear;
      const cell = makeCell(prevY, prevM, d, true, todayKey);
      grid.appendChild(cell);
    }}

    // Huidige maand
    for (let d = 1; d <= daysInMonth; d++) {{
      const cell = makeCell(viewYear, viewMonth, d, false, todayKey);
      grid.appendChild(cell);
    }}

    // Volgende maand aanvullen tot 6 rijen × 7 = 42
    const total = startDow + daysInMonth;
    const remaining = (total % 7 === 0) ? 0 : 7 - (total % 7);
    const nextM = viewMonth + 1 > 11 ? 0 : viewMonth + 1;
    const nextY = viewMonth + 1 > 11 ? viewYear + 1 : viewYear;
    for (let d = 1; d <= remaining; d++) {{
      const cell = makeCell(nextY, nextM, d, true, todayKey);
      grid.appendChild(cell);
    }}
  }}

  function makeCell(year, month, day, otherMonth, todayKey) {{
    const key   = dateKey(year, month, day);
    const shift = shiftMap[key];
    const cell  = document.createElement('div');
    cell.className = 'cal-cell';
    if (otherMonth) cell.classList.add('other-month');
    if (key === todayKey) cell.classList.add('today');

    const num = document.createElement('span');
    num.className = 'cal-num';
    num.textContent = day;
    cell.appendChild(num);

    if (shift) {{
      cell.classList.add(shift.overnight ? 'has-night' : 'has-shift');
      const pill = document.createElement('span');
      pill.className = 'cal-shift-pill ' + (shift.overnight ? 'pill-nacht' : 'pill-dag');
      pill.textContent = shift.start_t + '–' + shift.end_t;
      cell.appendChild(pill);
      const lbl = document.createElement('span');
      lbl.style.cssText = 'display:block;font-size:.68rem;margin-top:.2rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text)';
      lbl.textContent = shift.summary || '';
      cell.appendChild(lbl);
      cell.addEventListener('click', () => openPopup(shift));
    }}
    return cell;
  }}

  function openPopup(shift) {{
    const box = document.getElementById('cal-popup');
    document.getElementById('popup-day').textContent   = shift.day + ' ' + shift.date;
    document.getElementById('popup-time').textContent  = shift.start_t + ' – ' + shift.end_t + (shift.overnight ? ' (nacht)' : '');
    document.getElementById('popup-dienst').textContent = shift.summary || '–';
    box.classList.add('open');
  }}

  document.getElementById('cal-prev').addEventListener('click', () => {{
    viewMonth--;
    if (viewMonth < 0) {{ viewMonth = 11; viewYear--; }}
    renderCalendar();
  }});
  document.getElementById('cal-next').addEventListener('click', () => {{
    viewMonth++;
    if (viewMonth > 11) {{ viewMonth = 0; viewYear++; }}
    renderCalendar();
  }});
  document.getElementById('cal-popup').addEventListener('click', e => {{
    if (e.target === document.getElementById('cal-popup')) {{
      document.getElementById('cal-popup').classList.remove('open');
    }}
  }});
  document.getElementById('popup-close').addEventListener('click', () => {{
    document.getElementById('cal-popup').classList.remove('open');
  }});

  renderCalendar();
}})();
</script>
</body>
</html>
"""


def _build_html(host: str, port: int) -> str:
    base_http   = f"http://{host}:{port}"
    base_webcal = f"webcal://{host}:{port}"

    has_ics = ICS_PATH.exists()
    with _lock:
        st = dict(_status)

    # Status-blok
    if st["error"]:
        pill_class = "pill-err"
        pill_text  = "Fout"
        status_html = f'<p style="color:var(--red)">{st["error"]}</p>'
    elif has_ics and st["last_upload"]:
        pill_class  = "pill-ok"
        pill_text   = "Gereed"
        ts = datetime.fromisoformat(st["last_upload"]).strftime("%d-%m-%Y %H:%M")
        status_html = (
            f'<p class="meta">Laatste upload: <strong>{ts}</strong></p>'
            f'<p class="meta">Naam: {st["name"] or "–"} &nbsp;·&nbsp; '
            f'Week {st["week"] or "–"} &nbsp;·&nbsp; '
            f'{st["shifts"]} shift(s) &nbsp;·&nbsp; '
            f'{st["planned_hours"]:.1f} / {st["contract_hours"]:.1f} uur gepland</p>'
        )
    else:
        pill_class  = "pill-none"
        pill_text   = "Geen rooster"
        status_html = '<p class="meta">Nog geen PDF geüpload.</p>'

    # Kalender-URLs
    ics_url     = f"{base_http}/rooster.ics"
    webcal_url  = f"{base_webcal}/rooster.ics"
    google_url  = "https://www.google.com/calendar/render?cid=" + urllib.parse.quote(webcal_url, safe="")
    outlook_url = "https://outlook.live.com/calendar/0/addfromweb?url=" + urllib.parse.quote(ics_url, safe="")

    btn_disabled       = "disabled" if not has_ics else ""
    cal_disabled_class = ""  # kaart altijd zichtbaar
    disabled           = "" if not has_ics else ""

    # Kalender- en shifts-data
    calendar_html = ""
    shifts_html   = ""
    cal_json      = "[]"
    if has_ics and st.get("shifts"):
        try:
            if STATUS_PATH.exists():
                raw    = json.loads(STATUS_PATH.read_text())
                shifts = raw.get("shift_details", [])
                if shifts:
                    cal_json = json.dumps(shifts, ensure_ascii=False)

                    # ── Kalender HTML ──────────────────────────────────────
                    calendar_html = """
  <div class="card">
    <h2>3. Kalender</h2>
    <div class="cal-nav">
      <button id="cal-prev">&#8249;</button>
      <span id="cal-title"></span>
      <button id="cal-next">&#8250;</button>
    </div>
    <div class="cal-grid-week">
      <div class="cal-day-name">Ma</div>
      <div class="cal-day-name">Di</div>
      <div class="cal-day-name">Wo</div>
      <div class="cal-day-name">Do</div>
      <div class="cal-day-name">Vr</div>
      <div class="cal-day-name">Za</div>
      <div class="cal-day-name">Zo</div>
    </div>
    <div class="cal-grid-days" id="cal-days"></div>
    <p class="notice" style="margin-top:.6rem">
      🔵 Dagdienst &nbsp;&nbsp; 🟣 Nachtdienst &nbsp;&nbsp;
      Klik op een dag voor details.
    </p>
  </div>
  <!-- Popup -->
  <div class="cal-popup" id="cal-popup">
    <div class="cal-popup-box">
      <h3 id="popup-day"></h3>
      <div class="cal-popup-row">🕐 Tijd: <strong id="popup-time"></strong></div>
      <div class="cal-popup-row">📋 Dienst: <strong id="popup-dienst"></strong></div>
      <button class="cal-popup-close" id="popup-close">Sluiten</button>
    </div>
  </div>"""

                    # ── Shifts-tabel ───────────────────────────────────────
                    rows = ""
                    for s in shifts:
                        night = '<span class="overnight-badge">🌙 nacht</span>' if s.get("overnight") else ""
                        rows += (
                            f"<tr><td>{s['day']}</td>"
                            f"<td>{s['date']}</td>"
                            f"<td>{s['start_t']}–{s['end_t']}{night}</td>"
                            f"<td>{s.get('summary','')}</td></tr>"
                        )
                    shifts_html = f"""
  <div class="card">
    <h2>Shifts in dit rooster</h2>
    <table class="shifts">
      <thead><tr><th>Dag</th><th>Datum</th><th>Tijd</th><th>Dienst</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </div>"""
        except Exception:
            pass

    return HTML_TEMPLATE.format(
        disabled           = 'disabled style="opacity:.5"' if not has_ics else "",
        pill_class         = pill_class,
        pill_text          = pill_text,
        status_html        = status_html,
        google_url         = google_url,
        outlook_url        = outlook_url,
        webcal_url         = webcal_url,
        webcal_url_plain   = webcal_url,
        btn_disabled       = btn_disabled,
        cal_disabled_class = cal_disabled_class,
        calendar_html      = calendar_html,
        shifts_html        = shifts_html,
        cal_json           = cal_json,
    )


# ──────────────────────────────────────────────────────────────────────────────
# Multipart-upload parser (stdlib)
# ──────────────────────────────────────────────────────────────────────────────

def _parse_multipart(body: bytes, content_type: str) -> dict[str, bytes]:
    """Pikt bestanden en velden uit een multipart/form-data body."""
    boundary_match = None
    for part in content_type.split(";"):
        part = part.strip()
        if part.startswith("boundary="):
            boundary_match = part[len("boundary="):].strip().encode()
            break
    if not boundary_match:
        return {}

    delimiter = b"--" + boundary_match
    fields: dict[str, bytes] = {}

    parts = body.split(delimiter)
    for chunk in parts[1:]:
        if chunk.startswith(b"--"):  # eindgrens
            break
        # Scheidt headers van body (dubbele CRLF)
        if b"\r\n\r\n" not in chunk:
            continue
        raw_headers, content = chunk.split(b"\r\n\r\n", 1)
        content = content.rstrip(b"\r\n")

        headers_str = raw_headers.decode("utf-8", errors="replace")
        name = None
        for hline in headers_str.splitlines():
            if "Content-Disposition" in hline:
                for tok in hline.split(";"):
                    tok = tok.strip()
                    if tok.startswith('name="'):
                        name = tok[6:-1]
        if name:
            fields[name] = content

    return fields


# ──────────────────────────────────────────────────────────────────────────────
# HTTP Handler
# ──────────────────────────────────────────────────────────────────────────────

class RoosterHandler(BaseHTTPRequestHandler):
    server_host: str = "localhost"
    server_port: int = 8765

    def log_message(self, format: str, *args) -> None:
        log.info("%s – %s", self.address_string(), format % args)

    def _send(self, code: int, ctype: str, body: bytes | str) -> None:
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _redirect(self, location: str) -> None:
        self.send_response(303)
        self.send_header("Location", location)
        self.end_headers()

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length) if length else b""

    # GET ──────────────────────────────────────────────────────────────────────

    def do_GET(self) -> None:
        path = self.path.split("?")[0]

        if path == "/":
            html = _build_html(self.server_host, self.server_port)
            self._send(200, "text/html; charset=utf-8", html)

        elif path == "/rooster.ics":
            if ICS_PATH.exists():
                data = ICS_PATH.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/calendar; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="rooster.ics"')
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            else:
                self._send(404, "text/plain", "Nog geen .ics beschikbaar. Upload eerst een PDF.")

        elif path == "/status":
            with _lock:
                self._send(200, "application/json", json.dumps(_status, default=str))

        else:
            self._send(404, "text/plain", "Niet gevonden.")

    # POST ─────────────────────────────────────────────────────────────────────

    def do_POST(self) -> None:
        if self.path != "/upload":
            self._send(405, "text/plain", "Method Not Allowed")
            return

        ctype = self.headers.get("Content-Type", "")
        body  = self._read_body()

        if "multipart/form-data" not in ctype:
            self._send(400, "text/plain", "Verwacht multipart/form-data")
            return

        fields = _parse_multipart(body, ctype)
        pdf_bytes = fields.get("pdf")
        if not pdf_bytes:
            self._send(400, "text/plain", "Geen PDF-veld gevonden in het formulier.")
            return

        # Sla PDF tijdelijk op
        tmp_pdf = HERE / "_upload_tmp.pdf"
        tmp_pdf.write_bytes(pdf_bytes)

        try:
            data = parse_pdf(str(tmp_pdf))
            ics  = build_ics(data)
            ICS_PATH.write_text(ics, encoding="utf-8")

            # Status bijwerken
            shift_details = []
            for s in data["shifts"]:
                shift_details.append({
                    "day":      s["day"],
                    "date":     s["date"].strftime("%d-%m-%Y"),
                    "iso_date": s["date"].strftime("%Y-%m-%d"),
                    "start_t":  s["start"].strftime("%H:%M"),
                    "end_t":    s["end"].strftime("%H:%M"),
                    "overnight": s["overnight"],
                    "summary":  s.get("jobname") or s.get("projectname") or s.get("service", ""),
                })

            with _lock:
                _status.update({
                    "last_upload":    datetime.now().isoformat(),
                    "week":           data["week"],
                    "name":           data["name"],
                    "shifts":         len(data["shifts"]),
                    "contract_hours": data["contract_hours"],
                    "planned_hours":  data["planned_hours"],
                    "error":          None,
                })

            STATUS_PATH.write_text(json.dumps({
                **_status, "shift_details": shift_details
            }, default=str), encoding="utf-8")

            log.info("✓ PDF verwerkt: %d shift(s), week %s", len(data["shifts"]), data["week"])

        except Exception as exc:
            log.exception("Fout bij verwerken PDF")
            with _lock:
                _status["error"] = str(exc)

        finally:
            tmp_pdf.unlink(missing_ok=True)

        self._redirect("/")


# ──────────────────────────────────────────────────────────────────────────────
# Start
# ──────────────────────────────────────────────────────────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(description="Rooster-PDF → iCal webserver")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="0.0.0.0")
    args = ap.parse_args()

    # Herstel status uit vorige run
    if STATUS_PATH.exists():
        try:
            saved = json.loads(STATUS_PATH.read_text())
            with _lock:
                for k in _status:
                    if k in saved:
                        _status[k] = saved[k]
        except Exception:
            pass

    RoosterHandler.server_host = args.host if args.host != "0.0.0.0" else "localhost"
    RoosterHandler.server_port = args.port

    srv = HTTPServer((args.host, args.port), RoosterHandler)
    log.info("🚀 Rooster-ICS server draait op http://%s:%d", args.host, args.port)
    log.info("   Open http://localhost:%d in je browser", args.port)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        log.info("Gestopt.")


if __name__ == "__main__":
    main()
