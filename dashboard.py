"""Erzeugt docs/index.html: Uebersicht aller Buchungen plus Formular fuer neue Eintraege."""
import html
import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
ZEITEN = [f"{h:02d}:00" for h in range(7, 20)]
e = html.escape


def build(here: Path) -> None:
    state = json.loads((here / "bookings.json").read_text()) if (here / "bookings.json").exists() else {"booked": []}
    plan = json.loads((here / "plan.json").read_text()) if (here / "plan.json").exists() else {"recurring": [], "oneoff": []}
    booked = state.get("booked", [])
    today = datetime.now(ZoneInfo("Europe/London")).date()
    upcoming, past = [], []
    for b in sorted(booked, key=lambda b: (b["date"], b["time"], b.get("name", ""))):
        d = date.fromisoformat(b["date"])
        (upcoming if d >= today else past).append((d, b))

    def row(d, b, cls):
        note = ' <span class="warn">bitte pruefen</span>' if b.get("unsure") else ""
        return (f'<li class="{cls}"><span><b>{e(b.get("name", "Lewis"))}</b> &middot; {TAGE[d.weekday()]}, '
                f'{d.strftime("%d.%m.%Y")}{note}</span><span class="t">{e(b.get("time", "12:00"))}</span></li>')

    up = "\n".join(row(d, b, "up") for d, b in upcoming) or '<li class="empty">Noch nichts gebucht</li>'
    pa = "\n".join(row(d, b, "past") for d, b in reversed(past[-30:])) or '<li class="empty">Noch keine</li>'

    rules = []
    for r in plan.get("recurring", []):
        tage = ", ".join(KURZ[w] for w in r["weekdays"])
        bis = f'bis {date.fromisoformat(r["until"]).strftime("%d.%m.%Y")}' if r.get("until") else "unbegrenzt"
        rules.append(f'<li><span><b>{e(r["name"])}</b> &middot; jeden {tage} {e(r["time"])} &middot; {bis}</span>'
                     f'<button class="del" data-id="{e(r["id"])}">Entfernen</button></li>')
    for o in plan.get("oneoff", []):
        d = date.fromisoformat(o["date"])
        rules.append(f'<li><span><b>{e(o["name"])}</b> &middot; einmalig {KURZ[d.weekday()]} '
                     f'{d.strftime("%d.%m.%Y")} {e(o["time"])}</span>'
                     f'<button class="del" data-id="{e(o["id"])}">Entfernen</button></li>')
    rules_html = "\n".join(rules) or '<li class="empty">Keine Eintraege</li>'

    opt_tage = "".join(f'<option value="{i}">{TAGE[i]}</option>' for i in range(5))
    opt_zeit = "".join(f'<option{" selected" if z == "12:00" else ""}>{z}</option>' for z in ZEITEN)
    opt_dauer = "".join(f'<option value="{w}">{w} Woche{"n" if w > 1 else ""}</option>' for w in (1, 2, 4, 8, 12)) \
        + '<option value="0">Unbegrenzt</option>'
    stand = datetime.now(ZoneInfo("Europe/London")).strftime("%d.%m.%Y")

    (here / "docs").mkdir(exist_ok=True)
    (here / "docs" / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sport-Buchungen</title>
<style>
 body{{font-family:-apple-system,system-ui,sans-serif;margin:0;background:#f4f5f7;color:#1d2433}}
 main{{max-width:560px;margin:0 auto;padding:24px 16px 48px}}
 h1{{font-size:22px;margin:0 0 4px}} .sub{{color:#667;font-size:14px;margin-bottom:20px}}
 .stats{{display:flex;gap:12px;margin-bottom:8px}}
 .stat{{flex:1;background:#fff;border-radius:12px;padding:14px;box-shadow:0 1px 2px #0001}}
 .stat b{{display:block;font-size:28px}} .stat span{{color:#667;font-size:13px}}
 h2{{font-size:15px;color:#445;margin:24px 0 8px}}
 ul{{list-style:none;padding:0;margin:0;background:#fff;border-radius:12px;box-shadow:0 1px 2px #0001}}
 li{{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:12px 14px;border-bottom:1px solid #eef}}
 li:last-child{{border-bottom:0}} .past{{color:#889}} .empty{{color:#889;justify-content:center}}
 .t{{font-variant-numeric:tabular-nums}} .warn{{color:#b45309;font-size:12px}}
 .card{{background:#fff;border-radius:12px;padding:16px;box-shadow:0 1px 2px #0001}}
 .tabs{{display:flex;gap:6px;margin-bottom:14px}}
 .tabs button{{flex:1;padding:9px;border:1px solid #cfd4de;background:#fff;border-radius:8px;font-size:14px}}
 .tabs button.on{{background:#3d4a63;color:#fff;border-color:#3d4a63}}
 label{{display:block;font-size:13px;color:#556;margin:10px 0 4px}}
 input,select{{width:100%;box-sizing:border-box;padding:10px;border:1px solid #cfd4de;border-radius:8px;font-size:15px;background:#fff}}
 .row{{display:flex;gap:10px}} .row>div{{flex:1}}
 .go{{margin-top:16px;width:100%;padding:12px;border:0;border-radius:8px;background:#3d4a63;color:#fff;font-size:15px}}
 .del{{border:1px solid #e3c2c2;background:#fff;color:#a33;border-radius:6px;padding:5px 9px;font-size:12px}}
 #msg{{margin-top:10px;font-size:14px;min-height:18px}} .ok{{color:#16794a}} .err{{color:#a33}}
 .hint{{font-size:12px;color:#889;margin-top:8px}}
</style></head><body><main>
<h1>Sport-Buchungen</h1>
<div class="sub">Drop In Session &middot; Stand {stand}</div>
<div class="stats">
 <div class="stat"><b>{len(upcoming)}</b><span>kommende</span></div>
 <div class="stat"><b>{len(booked)}</b><span>insgesamt gebucht</span></div>
</div>

<h2>Kommende Termine</h2><ul>{up}</ul>

<h2>Neue Buchung eintragen</h2>
<div class="card">
 <div class="tabs"><button type="button" id="t-rec" class="on">Wiederkehrend</button><button type="button" id="t-one">Einmalig</button></div>
 <label for="name">Name</label><input id="name" maxlength="40" placeholder="Vor- und Nachname">
 <div id="rec">
  <div class="row">
   <div><label for="tag">Tag</label><select id="tag">{opt_tage}</select></div>
   <div><label for="zeit">Uhrzeit</label><select id="zeit">{opt_zeit}</select></div>
  </div>
  <label for="dauer">Fuer wie lange</label><select id="dauer">{opt_dauer}</select>
 </div>
 <div id="one" hidden>
  <div class="row">
   <div><label for="datum">Datum</label><input type="date" id="datum"></div>
   <div><label for="zeit1">Uhrzeit</label><select id="zeit1">{opt_zeit}</select></div>
  </div>
 </div>
 <label for="pin">PIN</label><input id="pin" type="password" inputmode="numeric" placeholder="PIN">
 <button class="go" id="send" type="button">Eintragen</button>
 <div id="msg"></div>
 <div class="hint">Wird innerhalb einer Stunde uebernommen und gebucht, sobald der Termin buchbar ist (bis 20 Tage im Voraus). Nur Uhrzeiten, die es im Kursplan gibt, koennen gebucht werden.</div>
</div>

<h2>Eingetragene Wiederholungen und Einzeltermine</h2><ul>{rules_html}</ul>

<h2>Vergangene Termine</h2><ul>{pa}</ul>
</main>
<script>
const $ = id => document.getElementById(id);
let mode = "recurring";
$("t-rec").onclick = () => {{ mode = "recurring"; $("rec").hidden = false; $("one").hidden = true; $("t-rec").className = "on"; $("t-one").className = ""; }};
$("t-one").onclick = () => {{ mode = "oneoff"; $("rec").hidden = true; $("one").hidden = false; $("t-one").className = "on"; $("t-rec").className = ""; }};
$("pin").value = localStorage.getItem("pin") || "";

async function topic(pin) {{
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("lewis-sport:" + pin));
  return "lsreq-" + [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("").slice(0, 24);
}}
function say(text, ok) {{ $("msg").textContent = text; $("msg").className = ok ? "ok" : "err"; }}

async function send(payload, okText) {{
  const pin = $("pin").value.trim();
  if (!pin) return say("Bitte PIN eingeben.", false);
  localStorage.setItem("pin", pin);
  try {{
    const r = await fetch("https://ntfy.sh/" + await topic(pin), {{ method: "POST", body: JSON.stringify(payload) }});
    if (!r.ok) throw new Error(r.status);
    say(okText, true);
  }} catch (e) {{ say("Senden fehlgeschlagen, bitte nochmal versuchen.", false); }}
}}

$("send").onclick = () => {{
  const name = $("name").value.trim();
  if (!/^[A-Za-z\\u00C0-\\u00FF' .\\-]{{1,40}}$/.test(name)) return say("Bitte einen gueltigen Namen eingeben.", false);
  if (mode === "recurring") {{
    send({{ type: "recurring", name, weekday: +$("tag").value, time: $("zeit").value, weeks: +$("dauer").value }},
         "Gesendet. Eine Bestaetigung kommt per Push-Nachricht, wenn die PIN stimmt.");
  }} else {{
    if (!$("datum").value) return say("Bitte ein Datum waehlen.", false);
    send({{ type: "oneoff", name, date: $("datum").value, time: $("zeit1").value }},
         "Gesendet. Eine Bestaetigung kommt per Push-Nachricht, wenn die PIN stimmt.");
  }}
}};
document.querySelectorAll(".del").forEach(b => b.onclick = () => {{
  if (confirm("Diesen Eintrag entfernen? Schon gebuchte Termine bleiben bestehen.")) send({{ type: "delete", id: b.dataset.id }}, "Gesendet. Wird innerhalb einer Stunde entfernt.");
}});
</script>
</body></html>
""")


if __name__ == "__main__":
    build(Path(__file__).parent)
