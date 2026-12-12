# Lewis Sport-Buchung

Bucht automatisch die TASS S&C "Drop In Session" am Montag, Donnerstag und Freitag um 12:00 (Londoner Zeit).

- Laeuft taeglich zweimal ueber GitHub Actions (`.github/workflows/book.yml`).
- Bucht jeden passenden freien Termin zwischen 24 Stunden und 20 Tagen im Voraus.
- Schickt nach jeder Buchung eine Push-Nachricht ueber die App **ntfy**.
- Alle Buchungen stehen in `bookings.json`.

## Handy einrichten (Lewis)
1. App **ntfy** installieren (App Store / Google Play).
2. "+" tippen und den geheimen Kanalnamen abonnieren (steht in `.github/workflows/book.yml` bei `NTFY_TOPIC`).
3. Fertig. Jede Buchung erscheint als Nachricht, die App zeigt alle bisherigen.

## Testlauf
GitHub -> Actions -> "Sport buchen" -> "Run workflow" mit `dry_run = 1`: fuellt alles aus, klickt aber nicht auf "Book".
