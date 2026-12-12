"""Erzeugt docs/index.html: Uebersicht aller gebuchten Termine aus bookings.json."""
import html
import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def build(state_path: Path, out_path: Path) -> None:
    booked = json.loads(state_path.read_text()).get("booked", []) if state_path.exists() else []
    today = datetime.now(ZoneInfo("Europe/London")).date()
    upcoming, past = [], []
    for b in sorted(booked, key=lambda b: b["date"]):
        d = date.fromisoformat(b["date"])
        (upcoming if d >= today else past).append((d, b))

    def row(d, b, cls):
        note = ' <span class="warn">bitte pruefen</span>' if b.get("unsure") else ""
        return (f'<li class="{cls}"><span class="d">{TAGE[d.weekday()]}, {d.strftime("%d.%m.%Y")}</span>'
                f'<span class="t">{html.escape(b.get("time", "12:00"))}</span>{note}</li>')

    up = "\n".join(row(d, b, "up") for d, b in upcoming) or '<li class="empty">Noch nichts gebucht</li>'
    pa = "\n".join(row(d, b, "past") for d, b in reversed(past)) or '<li class="empty">Noch keine</li>'
    stand = datetime.now(ZoneInfo("Europe/London")).strftime("%d.%m.%Y")
    out_path.parent.mkdir(exist_ok=True)
    out_path.write_text(f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sport-Buchungen</title>
<style>
 body{{font-family:-apple-system,system-ui,sans-serif;margin:0;background:#f4f5f7;color:#1d2433}}
 main{{max-width:520px;margin:0 auto;padding:24px 16px}}
 h1{{font-size:22px;margin:0 0 4px}} .sub{{color:#667;font-size:14px;margin-bottom:20px}}
 .stats{{display:flex;gap:12px;margin-bottom:24px}}
 .stat{{flex:1;background:#fff;border-radius:12px;padding:14px;box-shadow:0 1px 2px #0001}}
 .stat b{{display:block;font-size:28px}} .stat span{{color:#667;font-size:13px}}
 h2{{font-size:15px;color:#445;margin:20px 0 8px}}
 ul{{list-style:none;padding:0;margin:0;background:#fff;border-radius:12px;box-shadow:0 1px 2px #0001}}
 li{{display:flex;justify-content:space-between;padding:12px 14px;border-bottom:1px solid #eef}}
 li:last-child{{border-bottom:0}} .past{{color:#889}} .empty{{color:#889;justify-content:center}}
 .t{{font-variant-numeric:tabular-nums}} .warn{{color:#b45309;font-size:12px}}
</style></head><body><main>
<h1>Sport-Buchungen</h1>
<div class="sub">Drop In Session &middot; Mo, Do, Fr 12:00 &middot; Stand {stand}</div>
<div class="stats">
 <div class="stat"><b>{len(upcoming)}</b><span>kommende</span></div>
 <div class="stat"><b>{len(booked)}</b><span>insgesamt gebucht</span></div>
</div>
<h2>Kommende Termine</h2><ul>{up}</ul>
<h2>Vergangene Termine</h2><ul>{pa}</ul>
</main></body></html>
""")


if __name__ == "__main__":
    here = Path(__file__).parent
    build(here / "bookings.json", here / "docs" / "index.html")
