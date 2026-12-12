"""
Bucht automatisch die "Drop In Session" (TASS S&C, Microsoft Bookings)
fuer Lewis: Montag, Donnerstag und Freitag um 12:00 (Londoner Zeit).

Erlaubtes Buchungsfenster laut Seite: fruehestens 30 Tage, spaetestens 24 h vorher.
Das Skript laeuft taeglich und bucht jeden passenden Termin im Fenster, der noch
nicht in bookings.json steht. Nach jeder Buchung kommt eine Push-Nachricht ueber
ntfy aufs Handy.

Einstellungen ueber Umgebungsvariablen:
  NTFY_TOPIC   ntfy-Kanalname ntfy-Kanalname (Pflicht fuer Benachrichtigungen)
  NAME         Name im Formular (Standard: Lewis)
  DAYS_AHEAD   wie viele Tage im Voraus maximal gebucht wird (Standard: 20, max 29)
  DRY_RUN      "1" = alles ausfuellen, aber NICHT auf "Book" klicken
"""
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

URL = "https://bookings.cloud.microsoft/book/TASSSCBookingPage@ComputingServices.onmicrosoft.com/"
# Die Seite leitet sonst nach dem Laden auf diese Adresse um und baut sich neu auf.
LOAD_URL = URL + "?ismsaljsauthenabled=true"
# Kalendertage sind <div role="button" data-value="2026-12-17T00:00:00.000Z"
#   aria-label="Thursday, December 17, 2026. Times available">
DAY_BUTTONS = '[role=button][data-value]'
TZ = ZoneInfo("Europe/London")
WEEKDAYS = {0: "Montag", 3: "Donnerstag", 4: "Freitag"}  # Mo, Do, Fr
SLOT_TIME = "12:00"
NAME = os.environ.get("NAME", "Lewis")
DAYS_AHEAD = min(int(os.environ.get("DAYS_AHEAD", "20")), 29)
DRY_RUN = os.environ.get("DRY_RUN") == "1" or (
    os.environ.get("DRY_RUN", "") == "" and os.environ.get("SCHARF_GESCHALTET", "ja") != "ja")
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
STATE = Path(__file__).with_name("bookings.json")


def notify(title: str, message: str, tags: str = "") -> None:
    print(f"[notify] {title}: {message}")
    if not NTFY_TOPIC:
        return
    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        headers={"Title": title.encode("utf-8"), "Tags": tags},
        method="POST",
    )
    try:
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as e:  # Benachrichtigung darf die Buchung nicht stoppen
        print(f"ntfy fehlgeschlagen: {e}")


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"booked": []}


def save_state(state: dict) -> None:
    state["booked"].sort(key=lambda b: b["date"])
    STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")


def candidate_dates(booked: set) -> list:
    now = datetime.now(TZ)
    out = []
    for i in range(1, DAYS_AHEAD + 1):
        d = (now + timedelta(days=i)).date()
        start = datetime(d.year, d.month, d.day, 12, 0, tzinfo=TZ)
        if d.weekday() in WEEKDAYS and start - now > timedelta(hours=24, minutes=5) \
                and d.isoformat() not in booked:
            out.append(d)
    return out


def date_label(d: date) -> str:
    # z. B. "Thursday, December 17, 2026"
    return d.strftime("%A, %B %d, %Y")


def dump(page, tag: str) -> None:
    """Speichert Screenshot und HTML zur Fehlersuche (debug/)."""
    Path("debug").mkdir(exist_ok=True)
    try:
        page.screenshot(path=f"debug/{tag}.png", full_page=True)
        Path(f"debug/{tag}.html").write_text(page.content())
        print(f"  Debug gespeichert: debug/{tag}.png, URL {page.url}", flush=True)
    except Exception as e:
        print(f"  Debug fehlgeschlagen: {e}", flush=True)


def fetch_free_dates(page) -> set:
    """Liest die freien 12:00-Termine direkt aus der Antwort der Seite (diesen und naechsten Monat)."""
    free = set()

    def on_response(r):
        if "GetStaffAvailability" not in r.url or not r.ok:
            return
        try:
            data = r.json()
        except Exception:
            return
        for staff in data.get("staffAvailabilityResponse", []):
            for it in staff.get("availabilityItems", []):
                start = it.get("startDateTime", {}).get("dateTime", "")
                # SLOTS_AVAILABLE = Gruppentermin mit freien Plaetzen, AVAILABLE = Trainer frei.
                # Ob 12:00 wirklich buchbar ist, prueft danach die Seite selbst.
                if (it.get("status") in ("BOOKINGSAVAILABILITYSTATUS_SLOTS_AVAILABLE",
                                         "BOOKINGSAVAILABILITYSTATUS_AVAILABLE")
                        and start[11:16] == SLOT_TIME):
                    free.add(start[:10])

    page.on("response", on_response)
    page.goto(LOAD_URL, wait_until="domcontentloaded")
    try:
        page.locator(DAY_BUTTONS).first.wait_for(state="attached", timeout=45000)
    except PWTimeout:
        dump(page, "laden")
        raise
    page.wait_for_timeout(5000)
    try:
        page.get_by_role("button", name="Next month").click(timeout=5000)
        page.wait_for_timeout(5000)
    except PWTimeout:
        pass
    page.remove_listener("response", on_response)
    return free


def wait_for_availability(page) -> None:
    """Wartet, bis der Kalender die freien Tage geladen hat (kommt nach dem Seitenaufbau)."""
    try:
        page.locator('[role=button][data-value][aria-label*="Times available"]').first.wait_for(timeout=15000)
    except PWTimeout:
        pass  # in diesem Monat ist evtl. wirklich nichts frei
    page.wait_for_timeout(1000)


def open_month(page, d: date) -> None:
    """Blaettert im Kalender vor, bis der Monat von d sichtbar ist."""
    for _ in range(3):
        if page.locator(f'[role=button][aria-label^="{date_label(d)}"]').count():
            return
        page.get_by_role("button", name="Next month").click()
        wait_for_availability(page)


def try_book(page, d: date) -> str:
    """Gibt 'booked', 'dry', 'unavailable' oder 'error:<text>' zurueck."""
    page.goto(LOAD_URL, wait_until="domcontentloaded")
    page.locator(DAY_BUTTONS).first.wait_for(state="attached", timeout=45000)
    wait_for_availability(page)
    open_month(page, d)
    day_btn = page.locator(f'[role=button][aria-label^="{date_label(d)}"]')
    if not day_btn.count():
        labels = page.locator(DAY_BUTTONS).evaluate_all(
            "els => els.slice(0, 4).map(e => e.getAttribute('aria-label') + ' | ' + e.innerText)")
        print(f"  Kalendertag {date_label(d)} nicht gefunden. Beispiele: {labels}", flush=True)
        dump(page, "tag-" + d.isoformat())
        return "unavailable"
    if "No available times" in (day_btn.first.get_attribute("aria-label") or ""):
        return "unavailable"
    day_btn.first.click()
    try:
        page.wait_for_selector('label[for^="timeslot_"]', timeout=15000)
    except PWTimeout:
        print("  keine Uhrzeiten angezeigt", flush=True)
        return "unavailable"

    slot = page.locator('label[for^="timeslot_"]', has_text=SLOT_TIME)
    if not slot.count():
        return "unavailable"
    slot.first.click()

    page.get_by_placeholder("First and last name *").fill(NAME)

    if DRY_RUN:
        return "dry"

    def is_booking_call(r) -> bool:
        u = r.url
        return (r.request.method == "POST" and "/BookingsService/api/" in u
                and not any(x in u for x in ("GetStaffAvailability", "/services", "customQuestions")))

    try:
        with page.expect_response(is_booking_call, timeout=30000) as resp_info:
            page.get_by_role("button", name="Book", exact=True).click()
        resp = resp_info.value
    except PWTimeout:
        # Geklickt, aber keine eindeutige Antwort: lieber nicht nochmal buchen.
        return "unsure"
    if resp.ok:
        return "booked"
    return f"error:HTTP {resp.status}"


def main() -> int:
    state = load_state()
    booked = {b["date"] for b in state["booked"]}
    todo = candidate_dates(booked)
    print(f"Pruefe {len(todo)} Termine: {[d.isoformat() for d in todo]}", flush=True)
    if not todo:
        return 0

    failures = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(locale="en-US", timezone_id="Europe/London")
        page.set_default_timeout(20000)
        free = fetch_free_dates(page)
        print(f"Frei um {SLOT_TIME}: {sorted(free)}", flush=True)
        todo = [d for d in todo if d.isoformat() in free]
        dry_hits = []
        for d in todo:
            pretty = f"{WEEKDAYS[d.weekday()]} {d.strftime('%d.%m.')} um {SLOT_TIME}"
            try:
                result = try_book(page, d)
            except PWTimeout as e:
                result = f"error:Timeout ({e.__class__.__name__})"
            except Exception as e:
                result = f"error:{e}"
            print(d, result, flush=True)

            if result == "booked":
                state["booked"].append({"date": d.isoformat(), "time": SLOT_TIME,
                                        "booked_at": datetime.now(TZ).isoformat(timespec="minutes")})
                save_state(state)
                total = len(state["booked"])
                notify(f"Gebucht: {pretty} ✅",
                       f"Drop In Session ist gebucht. Das ist Buchung Nr. {total}.",
                       "white_check_mark")
            elif result == "unsure":
                state["booked"].append({"date": d.isoformat(), "time": SLOT_TIME, "unsure": True,
                                        "booked_at": datetime.now(TZ).isoformat(timespec="minutes")})
                save_state(state)
                notify(f"Bitte pruefen: {pretty} ❓",
                       f"Buchen wurde abgeschickt, aber die Bestaetigung war unklar. Bitte kurz nachsehen: {URL}",
                       "question")
            elif result == "dry":
                dry_hits.append(pretty)
            elif result.startswith("error"):
                failures += 1
                notify(f"Buchung fehlgeschlagen: {pretty} ⚠️",
                       f"Bitte selbst buchen: {URL}\n({result})", "warning")
        browser.close()
    if DRY_RUN:
        body = ("Waere gebucht worden: " + ", ".join(dry_hits)) if dry_hits else \
               "Gerade ist kein passender Termin frei (Mo/Do/Fr 12:00)."
        notify("Testlauf fertig 🧪", body + "\nEs wurde nichts gebucht.", "test_tube")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
