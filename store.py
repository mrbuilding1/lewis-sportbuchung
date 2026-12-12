"""Verschluesselte Ablage aller Daten (Buchungen + Plan) in data.enc.

Das Repository ist oeffentlich, deshalb liegt nichts im Klartext darin. Schluessel:
PBKDF2-SHA256 aus dem Passwort (Secret BOOKING_PIN), dann AES-256-GCM.
Die Webseite entschluesselt dieselbe Datei im Browser mit demselben Passwort.
"""
import base64
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITERATIONS = 310_000
HERE = Path(__file__).parent
DATA = HERE / "data.enc"
OLD_STATE = HERE / "bookings.json"
OLD_PLAN = HERE / "plan.json"
DEFAULT = {
    "booked": [],
    "recurring": [],
    "oneoff": [],
    "processed_requests": [],
}


def _key(password: str, salt: bytes) -> bytes:
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                      iterations=ITERATIONS).derive(password.encode())


def encrypt(data: dict, password: str) -> dict:
    salt, iv = os.urandom(16), os.urandom(12)
    ct = AESGCM(_key(password, salt)).encrypt(iv, json.dumps(data, ensure_ascii=False).encode(), None)
    b64 = lambda b: base64.b64encode(b).decode()
    return {"v": 1, "iter": ITERATIONS, "salt": b64(salt), "iv": b64(iv), "ct": b64(ct)}


def decrypt(blob: dict, password: str) -> dict:
    d = lambda k: base64.b64decode(blob[k])
    return json.loads(AESGCM(_key(password, d("salt"))).decrypt(d("iv"), d("ct"), None))


def load(password: str) -> dict:
    if DATA.exists():
        data = decrypt(json.loads(DATA.read_text()), password)
    else:  # einmalige Uebernahme der alten Klartext-Dateien
        data = json.loads(json.dumps(DEFAULT))
        if OLD_STATE.exists():
            data["booked"] = json.loads(OLD_STATE.read_text()).get("booked", [])
        if OLD_PLAN.exists():
            data.update({k: v for k, v in json.loads(OLD_PLAN.read_text()).items()
                         if k in ("recurring", "oneoff", "processed_requests")})
    for b in data["booked"]:
        b.setdefault("name", "?")
    for k, v in DEFAULT.items():
        data.setdefault(k, json.loads(json.dumps(v)))
    return data


def save(data: dict, password: str) -> None:
    DATA.write_text(json.dumps(encrypt(data, password)) + "\n")
    for old in (OLD_STATE, OLD_PLAN):
        if old.exists():
            old.unlink()
