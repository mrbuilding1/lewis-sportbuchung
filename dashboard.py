"""Erzeugt docs/index.html: passwortgeschuetzte Uebersicht und Formular.

Die Seite enthaelt die Daten nur verschluesselt (Inhalt von data.enc). Erst nach Eingabe
des Passworts entschluesselt der Browser sie (PBKDF2 + AES-GCM, wie store.py).
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
ZEITEN = [f"{h:02d}:00" for h in range(7, 20)]
TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag"]


def build() -> None:
    blob = (HERE / "data.enc").read_text().strip() if (HERE / "data.enc").exists() else "null"
    json.loads(blob)  # muss gueltiges JSON sein
    opt_tage = "".join(f'<option value="{i}">{t}</option>' for i, t in enumerate(TAGE))
    opt_zeit = "".join(f'<option{" selected" if z == "12:00" else ""}>{z}</option>' for z in ZEITEN)
    opt_dauer = "".join(f'<option value="{w}">{w} Woche{"n" if w > 1 else ""}</option>' for w in (1, 2, 4, 8, 12)) \
        + '<option value="0">Unbegrenzt</option>'

    page = TEMPLATE.replace("__BLOB__", blob).replace("__TAGE__", opt_tage) \
        .replace("__ZEIT__", opt_zeit).replace("__DAUER__", opt_dauer)
    (HERE / "docs").mkdir(exist_ok=True)
    (HERE / "docs" / "index.html").write_text(page)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Sport-Buchungen</title>
<style>
 body{font-family:-apple-system,system-ui,sans-serif;margin:0;background:#f4f5f7;color:#1d2433}
 main{max-width:560px;margin:0 auto;padding:20px 16px 48px}
 header{display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;position:relative}
 h1{font-size:21px;margin:0} h2{font-size:15px;color:#445;margin:22px 0 8px}
 .menu-btn{border:1px solid #cfd4de;background:#fff;border-radius:8px;padding:8px 12px;font-size:14px}
 .menu{position:absolute;right:0;top:44px;background:#fff;border-radius:10px;box-shadow:0 6px 24px #0002;
       min-width:210px;overflow:hidden;z-index:5}
 .menu button{display:block;width:100%;text-align:left;padding:12px 16px;border:0;background:#fff;font-size:15px}
 .menu button:hover,.menu button.on{background:#eef1f6}
 .stats{display:flex;gap:12px}
 .stat{flex:1;background:#fff;border-radius:12px;padding:14px;box-shadow:0 1px 2px #0001}
 .stat b{display:block;font-size:28px} .stat span{color:#667;font-size:13px}
 ul{list-style:none;padding:0;margin:0;background:#fff;border-radius:12px;box-shadow:0 1px 2px #0001}
 li{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:12px 14px;border-bottom:1px solid #eef}
 li:last-child{border-bottom:0} .past{color:#889} .empty{color:#889;justify-content:center}
 .t{font-variant-numeric:tabular-nums} .warn{color:#b45309;font-size:12px}
 .card{background:#fff;border-radius:12px;padding:16px;box-shadow:0 1px 2px #0001}
 .tabs{display:flex;gap:6px;margin-bottom:14px}
 .tabs button{flex:1;padding:9px;border:1px solid #cfd4de;background:#fff;border-radius:8px;font-size:14px}
 .tabs button.on{background:#3d4a63;color:#fff;border-color:#3d4a63}
 label{display:block;font-size:13px;color:#556;margin:10px 0 4px}
 input,select{width:100%;box-sizing:border-box;padding:10px;border:1px solid #cfd4de;border-radius:8px;font-size:15px;background:#fff}
 .row{display:flex;gap:10px} .row>div{flex:1}
 .go{margin-top:16px;width:100%;padding:12px;border:0;border-radius:8px;background:#3d4a63;color:#fff;font-size:15px}
 .del{border:1px solid #e3c2c2;background:#fff;color:#a33;border-radius:6px;padding:5px 9px;font-size:12px}
 .msg{margin-top:10px;font-size:14px;min-height:18px} .ok{color:#16794a} .err{color:#a33}
 .hint{font-size:12px;color:#889;margin-top:8px}
 #login{max-width:340px;margin:80px auto 0}
 .keep{display:flex;align-items:center;gap:8px;font-size:14px;color:#556;margin-top:12px}
 .keep input{width:auto}
</style></head><body><main>

<section id="login">
 <h1>Sport-Buchungen</h1>
 <div class="card" style="margin-top:16px">
  <label for="pw">Passwort</label><input id="pw" type="password" autocomplete="current-password">
  <label class="keep"><input type="checkbox" id="keep" checked> Auf diesem Geraet angemeldet bleiben</label>
  <button class="go" id="login-btn" type="button">Anmelden</button>
  <div class="msg" id="login-msg"></div>
 </div>
</section>

<section id="app" hidden>
 <header>
  <h1>Sport-Buchungen</h1>
  <button class="menu-btn" id="menu-btn" type="button">Menue &#9662;</button>
  <div class="menu" id="menu" hidden>
   <button data-view="v-home" class="on">Uebersicht</button>
   <button data-view="v-new">Termin eintragen</button>
   <button data-view="v-rules">Eintraege verwalten</button>
   <button id="logout">Abmelden</button>
  </div>
 </header>

 <div id="v-home" class="view">
  <div class="stats">
   <div class="stat"><b id="n-up">0</b><span>kommende</span></div>
   <div class="stat"><b id="n-all">0</b><span>insgesamt gebucht</span></div>
  </div>
  <h2>Kommende Termine</h2><ul id="up"></ul>
  <h2>Vergangene Termine</h2><ul id="past"></ul>
 </div>

 <div id="v-new" class="view" hidden>
  <h2>Termin eintragen</h2>
  <div class="card">
   <div class="tabs"><button type="button" id="t-rec" class="on">Wiederkehrend</button><button type="button" id="t-one">Einmalig</button></div>
   <label for="name">Name</label><input id="name" maxlength="40" placeholder="Vor- und Nachname">
   <div id="rec">
    <div class="row">
     <div><label for="tag">Tag</label><select id="tag">__TAGE__</select></div>
     <div><label for="zeit">Uhrzeit</label><select id="zeit">__ZEIT__</select></div>
    </div>
    <label for="dauer">Fuer wie lange</label><select id="dauer">__DAUER__</select>
   </div>
   <div id="one" hidden>
    <div class="row">
     <div><label for="datum">Datum</label><input type="date" id="datum"></div>
     <div><label for="zeit1">Uhrzeit</label><select id="zeit1">__ZEIT__</select></div>
    </div>
   </div>
   <button class="go" id="send" type="button">Eintragen</button>
   <div class="msg" id="msg"></div>
   <div class="hint">Wird innerhalb einer Stunde uebernommen (Bestaetigung per Push) und gebucht, sobald der Termin buchbar ist (bis 20 Tage im Voraus). Nur Uhrzeiten aus dem Kursplan koennen gebucht werden.</div>
  </div>
 </div>

 <div id="v-rules" class="view" hidden>
  <h2>Wiederholungen und Einzeltermine</h2><ul id="rules"></ul>
  <div class="msg" id="rules-msg"></div>
  <div class="hint">Entfernen stoppt kuenftige Buchungen. Schon gebuchte Termine bleiben bestehen.</div>
 </div>
</section>

<script>
const BLOB = __BLOB__;
const TAGE = ["Montag","Dienstag","Mittwoch","Donnerstag","Freitag","Samstag","Sonntag"];
const KURZ = ["Mo","Di","Mi","Do","Fr","Sa","So"];
const $ = id => document.getElementById(id);
const enc = new TextEncoder();
const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
let PW = null;

async function decrypt(pw) {
  const base = await crypto.subtle.importKey("raw", enc.encode(pw), "PBKDF2", false, ["deriveKey"]);
  const key = await crypto.subtle.deriveKey({name:"PBKDF2", salt:b64(BLOB.salt), iterations:BLOB.iter, hash:"SHA-256"},
    base, {name:"AES-GCM", length:256}, false, ["decrypt"]);
  const pt = await crypto.subtle.decrypt({name:"AES-GCM", iv:b64(BLOB.iv)}, key, b64(BLOB.ct));
  return JSON.parse(new TextDecoder().decode(pt));
}
async function topic(pw) {
  const buf = await crypto.subtle.digest("SHA-256", enc.encode("lewis-sport:" + pw));
  return "lsreq-" + [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("").slice(0, 24);
}
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
const fmt = iso => { const [y,m,d] = iso.split("-"); return `${d}.${m}.${y}`; };
const wd = iso => new Date(iso + "T12:00:00Z").getUTCDay();   // 0 = Sonntag
const de = js => (js + 6) % 7;                                  // 0 = Montag

function render(data) {
  const today = new Date().toISOString().slice(0, 10);
  const b = [...data.booked].sort((x, y) => (x.date + x.time + x.name).localeCompare(y.date + y.time + y.name));
  const up = b.filter(x => x.date >= today), past = b.filter(x => x.date < today).reverse().slice(0, 30);
  const row = (x, cls) => `<li class="${cls}"><span><b>${esc(x.name)}</b> &middot; ${TAGE[de(wd(x.date))]}, ${fmt(x.date)}` +
    `${x.unsure ? ' <span class="warn">bitte pruefen</span>' : ""}</span><span class="t">${esc(x.time)}</span></li>`;
  $("n-up").textContent = up.length; $("n-all").textContent = b.length;
  $("up").innerHTML = up.map(x => row(x, "up")).join("") || '<li class="empty">Noch nichts gebucht</li>';
  $("past").innerHTML = past.map(x => row(x, "past")).join("") || '<li class="empty">Noch keine</li>';
  const rules = data.recurring.map(r => `<li><span><b>${esc(r.name)}</b> &middot; jeden ${r.weekdays.map(w => KURZ[w]).join(", ")} ` +
      `${esc(r.time)} &middot; ${r.until ? "bis " + fmt(r.until) : "unbegrenzt"}</span><button class="del" data-id="${esc(r.id)}">Entfernen</button></li>`)
    .concat(data.oneoff.map(o => `<li><span><b>${esc(o.name)}</b> &middot; einmalig ${KURZ[de(wd(o.date))]} ${fmt(o.date)} ` +
      `${esc(o.time)}</span><button class="del" data-id="${esc(o.id)}">Entfernen</button></li>`));
  $("rules").innerHTML = rules.join("") || '<li class="empty">Keine Eintraege</li>';
  document.querySelectorAll(".del").forEach(btn => btn.onclick = () => {
    if (confirm("Diesen Eintrag entfernen? Schon gebuchte Termine bleiben bestehen."))
      send({type: "delete", id: btn.dataset.id}, "rules-msg", "Gesendet. Wird innerhalb einer Stunde entfernt.");
  });
}

async function login(pw, remember) {
  if (!BLOB) { $("login-msg").textContent = "Noch keine Daten vorhanden."; return; }
  try { render(await decrypt(pw)); }
  catch (e) { $("login-msg").textContent = "Falsches Passwort."; $("login-msg").className = "msg err"; localStorage.removeItem("pw"); return; }
  PW = pw;
  if (remember) localStorage.setItem("pw", pw);
  $("login").hidden = true; $("app").hidden = false;
}
$("login-btn").onclick = () => login($("pw").value, $("keep").checked);
$("pw").onkeydown = e => { if (e.key === "Enter") $("login-btn").click(); };
if (localStorage.getItem("pw")) login(localStorage.getItem("pw"), true);

$("menu-btn").onclick = () => { $("menu").hidden = !$("menu").hidden; };
document.querySelectorAll("[data-view]").forEach(btn => btn.onclick = () => {
  document.querySelectorAll(".view").forEach(v => v.hidden = v.id !== btn.dataset.view);
  document.querySelectorAll("[data-view]").forEach(x => x.classList.toggle("on", x === btn));
  $("menu").hidden = true;
});
$("logout").onclick = () => { localStorage.removeItem("pw"); location.reload(); };

let mode = "recurring";
$("t-rec").onclick = () => { mode = "recurring"; $("rec").hidden = false; $("one").hidden = true; $("t-rec").className = "on"; $("t-one").className = ""; };
$("t-one").onclick = () => { mode = "oneoff"; $("rec").hidden = true; $("one").hidden = false; $("t-one").className = "on"; $("t-rec").className = ""; };

async function send(payload, msgId, okText) {
  const say = (t, ok) => { $(msgId).textContent = t; $(msgId).className = "msg " + (ok ? "ok" : "err"); };
  try {
    const r = await fetch("https://ntfy.sh/" + await topic(PW), {method: "POST", body: JSON.stringify(payload)});
    if (!r.ok) throw new Error(r.status);
    say(okText, true);
  } catch (e) { say("Senden fehlgeschlagen, bitte nochmal versuchen.", false); }
}
$("send").onclick = () => {
  const name = $("name").value.trim();
  const say = t => { $("msg").textContent = t; $("msg").className = "msg err"; };
  if (!/^[A-Za-zÀ-ÿ' .\-]{1,40}$/.test(name)) return say("Bitte einen gueltigen Namen eingeben.");
  if (mode === "recurring")
    send({type: "recurring", name, weekday: +$("tag").value, time: $("zeit").value, weeks: +$("dauer").value},
         "msg", "Gesendet. Eine Bestaetigung kommt per Push-Nachricht.");
  else {
    if (!$("datum").value) return say("Bitte ein Datum waehlen.");
    send({type: "oneoff", name, date: $("datum").value, time: $("zeit1").value},
         "msg", "Gesendet. Eine Bestaetigung kommt per Push-Nachricht.");
  }
};
</script>
</main></body></html>
"""

if __name__ == "__main__":
    build()
