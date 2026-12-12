"""
Bucht automatisch die "Drop In Session" (TASS S&C, Microsoft Bookings).

Alle Daten liegen verschluesselt in data.enc (siehe store.py). Was gebucht wird:
  - recurring: wiederkehrende Termine (Name, Wochentage, Uhrzeit, bis wann)
  - oneoff:    einmalige Termine (Name, Datum, Uhrzeit)
Neue Eintraege kommen ueber das Formular auf der Webseite (docs/index.html). Das Formular
schickt sie an einen ntfy-Kanal, der sich aus der PIN ergibt; dieses Skript holt sie dort ab.

Erlaubtes Buchungsfenster laut Seite: fruehestens 30 Tage, spaetestens 24 h vorher.
Gebucht wird alles, was im Fenster liegt (max. DAYS_AHEAD Tage) und noch nicht
gebucht ist. Nach jeder Buchung kommt eine Push-Nachricht ueber ntfy.

Umgebungsvariablen:
  NTFY_TOPIC   ntfy-Kanal fuer Benachrichtigungen (Secret)
  BOOKING_PIN  Passwort fuer Webseite, Formular und Datenverschluesselung (Secret)
  DAYS_AHEAD   wie viele Tage im Voraus maximal gebucht wird (Standard: 20, max 29)
  DRY_RUN      "1" = alles ausfuellen, aber NICHT auf "Book" klicken
"""
import hashlib
import json
import os
import re
import sys
import urllib.request
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://bookings.cloud.microsoft/book/TASSSCBookingPage@ComputingServices.onmicrosoft.com/"
# Die Seite leitet sonst nach dem Laden auf diese Adresse um und baut sich neu auf.
LOAD_URL = URL + "?ismsaljsauthenabled=true"
# Kalendertage sind <div role="button" data-value="2026-12-17T00:00:00.000Z"
#   aria-label="Thursday, December 17, 2026. Times available">
DAY_BUTTONS = '[role=button][data-value]'
TZ = ZoneInfo("Europe/London")
TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
DAYS_AHEAD = min(int(os.environ.get("DAYS_AHEAD", "20")), 29)
DRY_RUN = os.environ.get("DRY_RUN") == "1" or (
    os.environ.get("DRY_RUN", "") == "" and os.environ.get("SCHARF_GESCHALTET", "ja") != "ja")
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
BOOKING_PIN = os.environ.get("BOOKING_PIN", "").strip()
HERE = Path(__file__).parent
NAME_RE = re.compile(r"^[A-Za-zÀ-ÿ' .\-]{1,40}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


# ---------------------------------------------------------------- Hilfen

def request_topic(pin: str) -> str:
    """Gleiche Berechnung wie im Formular (docs/index.html)."""
    return "lsreq-" + hashlib.sha256(f"lewis-sport:{pin}".encode()).hexdigest()[:24]


def notify(title: str, message: str, tags: str = "") -> None:
    # Die Protokolle auf GitHub sind oeffentlich: keine Namen oder Termine ausgeben.
    print(f"[notify] Nachricht gesendet ({tags or 'info'})", flush=True)
    if not NTFY_TOPIC:
        return
    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}", data=message.encode("utf-8"),
        headers={"Title": title.encode("utf-8"), "Tags": tags}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as e:  # Benachrichtigung darf die Buchung nicht stoppen
        print(f"ntfy fehlgeschlagen: {e.__class__.__name__}")


def pretty(d: date, t: str) -> str:
    return f"{TAGE[d.weekday()]} {d.strftime('%d.%m.')} um {t}"


def now() -> datetime:
    return datetime.now(TZ)


# ---------------------------------------------------------------- Anfragen vom Formular

def fetch_requests(plan: dict) -> bool:
    """Holt neue Eintraege aus dem Formular und traegt sie in plan.json ein."""
    if not BOOKING_PIN:
        return False
    url = f"https://ntfy.sh/{request_topic(BOOKING_PIN)}/json?poll=1&since=24h"
    try:
        lines = urllib.request.urlopen(url, timeout=20).read().decode().splitlines()
    except Exception as e:
        print(f"Anfragen abholen fehlgeschlagen: {e.__class__.__name__}")
        return False
    done = set(plan.setdefault("processed_requests", []))
    changed = False
    for line in lines:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if msg.get("event") != "message" or msg.get("id") in done:
            continue
        done.add(msg["id"])
        plan["processed_requests"].append(msg["id"])
        changed = True
        try:
            handle_request(plan, json.loads(msg.get("message", "")))
        except Exception as e:
            notify("Eintrag abgelehnt ⚠️", f"Konnte den Eintrag nicht lesen ({e}).", "warning")
    plan["processed_requests"] = plan["processed_requests"][-300:]
    return changed


def handle_request(plan: dict, r: dict) -> None:
    kind = r.get("type")
    if kind == "delete":
        rid = str(r.get("id", ""))
        for key in ("recurring", "oneoff"):
            before = len(plan[key])
            plan[key] = [x for x in plan[key] if x["id"] != rid]
            if len(plan[key]) != before:
                notify("Eintrag entfernt 🗑️", "Wird ab jetzt nicht mehr gebucht. "
                       "Schon gebuchte Termine bitte selbst absagen.", "wastebasket")
        return
    name = str(r.get("name", "")).strip()
    t = str(r.get("time", ""))
    if not NAME_RE.match(name):
        raise ValueError("ungueltiger Name")
    if not TIME_RE.match(t):
        raise ValueError("ungueltige Uhrzeit")
    if kind == "recurring":
        wd = int(r.get("weekday", -1))
        weeks = int(r.get("weeks", 0))
        if not 0 <= wd <= 6 or not 0 <= weeks <= 52:
            raise ValueError("ungueltiger Tag oder Dauer")
        until = (now().date() + timedelta(weeks=weeks)).isoformat() if weeks else None
        plan["recurring"].append({"id": uuid.uuid4().hex[:8], "name": name, "weekdays": [wd],
                                  "time": t, "until": until})
        dauer = f"{weeks} Wochen (bis {date.fromisoformat(until).strftime('%d.%m.%Y')})" if weeks else "unbegrenzt"
        notify(f"Neu: {name}, jeden {TAGE[wd]} {t} 📅", f"Dauer: {dauer}. Wird automatisch gebucht.", "calendar")
    elif kind == "oneoff":
        d = date.fromisoformat(str(r.get("date", "")))
        if not now().date() <= d <= now().date() + timedelta(days=60):
            raise ValueError("Datum liegt nicht in den naechsten 60 Tagen")
        plan["oneoff"].append({"id": uuid.uuid4().hex[:8], "name": name, "date": d.isoformat(), "time": t})
        notify(f"Neu: {name}, einmalig {pretty(d, t)} 📅", "Wird gebucht, sobald es moeglich ist.", "calendar")
    else:
        raise ValueError("unbekannter Typ")


# ---------------------------------------------------------------- Was ist zu buchen?

def targets(plan: dict, booked: set) -> list:
    """Liste von (datum, uhrzeit, name) im Buchungsfenster, die noch nicht gebucht sind."""
    n = now()
    out = []

    def ok(d: date, t: str) -> bool:
        h, m = map(int, t.split(":"))
        start = datetime(d.year, d.month, d.day, h, m, tzinfo=TZ)
        return timedelta(hours=24, minutes=5) < start - n and (d - n.date()).days <= DAYS_AHEAD

    for r in plan["recurring"]:
        for i in range(1, DAYS_AHEAD + 1):
            d = n.date() + timedelta(days=i)
            if d.weekday() in r["weekdays"] and (not r["until"] or d.isoformat() <= r["until"]) \
                    and ok(d, r["time"]) and (d.isoformat(), r["time"], r["name"]) not in booked:
                out.append((d, r["time"], r["name"]))
    for o in plan["oneoff"]:
        d = date.fromisoformat(o["date"])
        if ok(d, o["time"]) and (o["date"], o["time"], o["name"]) not in booked:
            out.append((d, o["time"], o["name"]))
    return sorted(set(out))


def expire_oneoffs(plan: dict, booked: set) -> None:
    """Einmalige Termine, die nicht mehr buchbar sind, entfernen (mit Hinweis, falls nicht gebucht)."""
    keep = []
    for o in plan["oneoff"]:
        d = date.fromisoformat(o["date"])
        h, m = map(int, o["time"].split(":"))
        if datetime(d.year, d.month, d.day, h, m, tzinfo=TZ) - now() > timedelta(hours=24):
            keep.append(o)
        elif (o["date"], o["time"], o["name"]) not in booked:
            notify(f"Nicht gebucht: {o['name']}, {pretty(d, o['time'])} ⚠️",
                   f"Der Termin war nicht frei. Bitte selbst schauen: {URL}", "warning")
    plan["oneoff"] = keep
    plan["recurring"] = [r for r in plan["recurring"] if not r["until"] or r["until"] >= now().date().isoformat()]


# ---------------------------------------------------------------- Browser

def date_label(d: date) -> str:
    return d.strftime("%A, %B %d, %Y")  # z. B. "Thursday, December 17, 2026"


def dump(page, tag: str) -> None:
    Path("debug").mkdir(exist_ok=True)
    try:
        page.screenshot(path=f"debug/{tag}.png", full_page=True)
        print(f"  Debug gespeichert: debug/{tag}.png, URL {page.url}", flush=True)
    except Exception as e:
        print(f"  Debug fehlgeschlagen: {e}", flush=True)


def fetch_free_slots(page, PWTimeout) -> set:
    """Liest freie (datum, uhrzeit) direkt aus den Daten der Seite (diesen und naechsten Monat)."""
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
                # Ob die Uhrzeit wirklich buchbar ist, prueft danach die Seite selbst.
                if it.get("status") in ("BOOKINGSAVAILABILITYSTATUS_SLOTS_AVAILABLE",
                                        "BOOKINGSAVAILABILITYSTATUS_AVAILABLE"):
                    free.add((start[:10], start[11:16]))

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


def try_book(page, d: date, t: str, name: str, PWTimeout) -> str:
    """Gibt 'booked', 'dry', 'unavailable', 'unsure' oder 'error:<text>' zurueck."""
    page.goto(LOAD_URL, wait_until="domcontentloaded")
    page.locator(DAY_BUTTONS).first.wait_for(state="attached", timeout=45000)
    day = page.locator(f'[role=button][aria-label^="{date_label(d)}"]')
    for _ in range(3):
        try:
            page.locator('[role=button][data-value][aria-label*="Times available"]').first.wait_for(timeout=15000)
        except PWTimeout:
            pass
        page.wait_for_timeout(1000)
        if day.count():
            break
        page.get_by_role("button", name="Next month").click()
    if not day.count() or "No available times" in (day.first.get_attribute("aria-label") or ""):
        return "unavailable"
    day.first.click()
    try:
        page.wait_for_selector('label[for^="timeslot_"]', timeout=15000)
    except PWTimeout:
        return "unavailable"
    slot = page.locator('label[for^="timeslot_"]', has_text=t)
    if not slot.count():
        return "unavailable"
    slot.first.click()
    page.get_by_placeholder("First and last name *").fill(name)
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
        return "unsure"  # geklickt, aber keine eindeutige Antwort: lieber nicht nochmal buchen
    return "booked" if resp.ok else f"error:HTTP {resp.status}"


# ---------------------------------------------------------------- Ablauf

def main() -> int:
    if not BOOKING_PIN:
        print("Secret BOOKING_PIN fehlt: ohne Passwort koennen die Daten nicht gelesen werden.")
        return 1
    import store
    data = store.load(BOOKING_PIN)
    state = plan = data  # Buchungen und Plan liegen zusammen in der verschluesselten Datei

    fetch_requests(plan)
    booked = {(b["date"], b["time"], b["name"]) for b in state["booked"]}
    expire_oneoffs(plan, booked)
    store.save(data, BOOKING_PIN)

    todo = targets(plan, booked)
    print(f"Offene Termine im Buchungsfenster: {len(todo)}", flush=True)
    if not todo:
        return 0

    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

    failures, dry_hits, counts = 0, [], {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(locale="en-US", timezone_id="Europe/London")
        page.set_default_timeout(20000)
        free = fetch_free_slots(page, PWTimeout)
        print(f"Freie Zeitfenster gefunden: {len(free)}", flush=True)
        for d, t, name in todo:
            if (d.isoformat(), t) not in free:
                continue
            label = pretty(d, t)
            try:
                result = try_book(page, d, t, name, PWTimeout)
            except Exception as e:
                result = f"error:{e.__class__.__name__}: {str(e)[:200]}"
            counts[result.split(":")[0]] = counts.get(result.split(":")[0], 0) + 1
            entry = {"date": d.isoformat(), "time": t, "name": name,
                     "booked_at": now().isoformat(timespec="minutes")}
            if result == "booked":
                state["booked"].append(entry)
                store.save(data, BOOKING_PIN)
                total = sum(1 for b in state["booked"] if b["name"] == name)
                notify(f"Gebucht: {name}, {label} ✅", f"Drop In Session ist gebucht ({name}: Buchung Nr. {total}).",
                       "white_check_mark")
            elif result == "unsure":
                entry["unsure"] = True
                state["booked"].append(entry)
                store.save(data, BOOKING_PIN)
                notify(f"Bitte pruefen: {name}, {label} ❓",
                       f"Buchen wurde abgeschickt, aber die Bestaetigung war unklar. Bitte nachsehen: {URL}",
                       "question")
            elif result == "dry":
                dry_hits.append(f"{name} {label}")
            elif result.startswith("error"):
                failures += 1
                notify(f"Buchung fehlgeschlagen: {name}, {label} ⚠️", f"Bitte selbst buchen: {URL}\n({result})",
                       "warning")
        browser.close()
    print(f"Ergebnis: {counts}", flush=True)
    state["booked"].sort(key=lambda b: (b["date"], b["time"], b["name"]))
    store.save(data, BOOKING_PIN)
    if DRY_RUN:
        body = ("Waere gebucht worden: " + ", ".join(dry_hits)) if dry_hits else "Gerade ist kein passender Termin frei."
        notify("Testlauf fertig 🧪", body + "\nEs wurde nichts gebucht.", "test_tube")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
