# Sport-Buchung

Bucht automatisch Termine der "Drop In Session" (Microsoft Bookings) nach einem Plan.

- Läuft stündlich über GitHub Actions (`.github/workflows/book.yml`).
- Bucht passende freie Termine zwischen 24 Stunden und 20 Tagen im Voraus.
- Alle Daten (Buchungen, Plan) liegen verschlüsselt in `data.enc` (siehe `store.py`).
- Die Webseite in `docs/` ist passwortgeschützt und entschlüsselt die Daten erst im Browser.
- Benachrichtigungen per Push über die App ntfy.

Secrets: `NTFY_TOPIC` (Benachrichtigungskanal), `BOOKING_PIN` (Passwort).
