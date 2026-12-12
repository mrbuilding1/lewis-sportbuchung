"""Erzeugt docs/index.html: passwortgeschützte Übersicht und Formular.

Die Seite enthält die Daten nur verschlüsselt (Inhalt von data.enc). Erst nach Eingabe
des Passworts entschlüsselt der Browser sie (PBKDF2 + AES-GCM, wie store.py).
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
ZEITEN = [f"{h:02d}:00" for h in range(7, 20)]
TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag"]


def build() -> None:
    blob = (HERE / "data.enc").read_text().strip() if (HERE / "data.enc").exists() else "null"
    json.loads(blob)  # muss gültiges JSON sein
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
 :root{--gold:#d4af37;--gold2:#f5d77a;--bg:#0a0a0b;--card:rgba(20,20,22,.88);--line:rgba(212,175,55,.28);--text:#f1ede4;--muted:#a59f90}
 body{font-family:-apple-system,system-ui,sans-serif;margin:0;color:var(--text);min-height:100vh;background:var(--bg)}
 #bg{position:fixed;inset:0;width:100vw;height:100vh;z-index:-1;display:block}
 main{max-width:560px;margin:0 auto;padding:20px 16px 48px}
 header{display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;position:relative}
 h1{font-size:21px;margin:0;letter-spacing:.06em;text-transform:uppercase;
    background:linear-gradient(90deg,var(--gold2),var(--gold));-webkit-background-clip:text;background-clip:text;color:transparent}
 h2{font-size:13px;color:var(--gold);margin:24px 0 8px;letter-spacing:.08em;text-transform:uppercase}
 .menu-btn{border:1px solid var(--line);background:var(--card);color:var(--gold2);border-radius:8px;padding:8px 12px;font-size:14px}
 .menu{position:absolute;right:0;top:44px;background:#141416;border:1px solid var(--line);border-radius:10px;
       box-shadow:0 10px 30px #000a;min-width:210px;overflow:hidden;z-index:5}
 .menu button{display:block;width:100%;text-align:left;padding:12px 16px;border:0;background:transparent;color:var(--text);font-size:15px}
 .menu button:hover,.menu button.on{background:rgba(212,175,55,.14);color:var(--gold2)}
 .stats{display:flex;gap:12px}
 .stat,.card,ul{background:var(--card);border:1px solid var(--line);border-radius:12px;backdrop-filter:blur(3px);box-shadow:0 0 18px rgba(212,175,55,.07)}
 .stat{flex:1;padding:14px} .stat b{display:block;font-size:30px;color:var(--gold2)} .stat span{color:var(--muted);font-size:13px}
 ul{list-style:none;padding:0;margin:0}
 li{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:12px 14px;border-bottom:1px solid rgba(212,175,55,.14)}
 li:last-child{border-bottom:0} li b{color:var(--gold2)} .past{color:var(--muted)} .past b{color:var(--muted)} .empty{color:var(--muted);justify-content:center}
 .t{font-variant-numeric:tabular-nums;color:var(--gold)} .warn{color:#f59e0b;font-size:12px}
 .card{padding:16px}
 .tabs{display:flex;gap:6px;margin-bottom:14px}
 .tabs button{flex:1;padding:9px;border:1px solid var(--line);background:transparent;color:var(--text);border-radius:8px;font-size:14px}
 .tabs button.on{background:linear-gradient(135deg,var(--gold2),var(--gold));color:#111;border-color:var(--gold);font-weight:600}
 label{display:block;font-size:13px;color:var(--muted);margin:10px 0 4px}
 input,select{width:100%;box-sizing:border-box;padding:10px;border:1px solid var(--line);border-radius:8px;font-size:15px;
   background:#0f0f10;color:var(--text);color-scheme:dark}
 input:focus,select:focus{outline:none;border-color:var(--gold);box-shadow:0 0 0 2px rgba(212,175,55,.25)}
 .row{display:flex;gap:10px} .row>div{flex:1}
 .go{margin-top:16px;width:100%;padding:12px;border:0;border-radius:8px;font-size:15px;font-weight:600;color:#111;
     background:linear-gradient(135deg,var(--gold2),var(--gold));box-shadow:0 0 16px rgba(212,175,55,.35)}
 .del{border:1px solid rgba(239,68,68,.5);background:transparent;color:#f87171;border-radius:6px;padding:5px 9px;font-size:12px}
 .msg{margin-top:10px;font-size:14px;min-height:18px} .ok{color:#86efac} .err{color:#f87171}
 details.friend{background:var(--card);border:1px solid var(--line);border-radius:12px;margin-bottom:10px;overflow:hidden}
 details.friend summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;padding:14px 16px;font-size:16px}
 details.friend summary::-webkit-details-marker{display:none}
 details.friend summary b{color:var(--gold2)} details.friend summary span{color:var(--muted);font-size:13px}
 details.friend[open] summary{border-bottom:1px solid rgba(212,175,55,.2)}
 details.friend .inner{padding:4px 12px 14px} details.friend h3{font-size:12px;color:var(--gold);letter-spacing:.08em;text-transform:uppercase;margin:12px 4px 6px}
 details.friend ul{background:transparent;border:0;box-shadow:none} details.friend li{padding:10px 4px}
 .small{margin-top:10px;width:100%;padding:9px;border:1px solid var(--line);background:transparent;color:var(--gold2);border-radius:8px;font-size:14px}
 .hint{font-size:12px;color:var(--muted);margin-top:8px}
 #login{max-width:340px;margin:90px auto 0;text-align:left}
 .keep{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--muted);margin-top:12px}
 .keep input{width:auto;accent-color:var(--gold)}
</style></head><body><canvas id="bg" aria-hidden="true"></canvas><main>

<section id="login">
 <h1>Sport-Buchungen</h1>
 <div class="card" style="margin-top:16px">
  <label for="pw">Passwort</label><input id="pw" type="password" autocomplete="current-password">
  <label class="keep"><input type="checkbox" id="keep" checked> Auf diesem Gerät angemeldet bleiben</label>
  <button class="go" id="login-btn" type="button">Anmelden</button>
  <div class="msg" id="login-msg"></div>
 </div>
</section>

<section id="app" hidden>
 <header>
  <h1>Sport-Buchungen</h1>
  <button class="menu-btn" id="menu-btn" type="button">Menü &#9662;</button>
  <div class="menu" id="menu" hidden>
   <button data-view="v-home" class="on">Übersicht</button>
   <button data-view="v-new">Termin eintragen</button>
   <button data-view="v-rules">Freunde verwalten</button>
   <button id="logout">Abmelden</button>
  </div>
 </header>

 <div id="v-home" class="view">
  <h2>Kommende Termine</h2><ul id="up"></ul>
  <button class="go" id="to-friends" type="button">Freunde verwalten</button>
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
    <label for="dauer">Für wie lange</label><select id="dauer">__DAUER__</select>
   </div>
   <div id="one" hidden>
    <div class="row">
     <div><label for="datum">Datum</label><input type="date" id="datum"></div>
     <div><label for="zeit1">Uhrzeit</label><select id="zeit1">__ZEIT__</select></div>
    </div>
   </div>
   <button class="go" id="send" type="button">Eintragen</button>
   <div class="msg" id="msg"></div>
   <div class="hint">Wird innerhalb einer Stunde übernommen (Bestätigung per Push) und gebucht, sobald der Termin buchbar ist (bis 20 Tage im Voraus). Nur Uhrzeiten aus dem Kursplan können gebucht werden.</div>
  </div>
 </div>

 <div id="v-rules" class="view" hidden>
  <h2>Freunde verwalten</h2>
  <div class="hint" style="margin:0 0 10px">Auf einen Namen tippen, um die Termine zu sehen.</div>
  <div id="friends"></div>
  <div class="msg" id="rules-msg"></div>
  <div class="hint">Entfernen stoppt künftige Buchungen. Schon gebuchte Termine bleiben bestehen.</div>
 </div>
</section>

<script>
// ---- 3D-Wabenhintergrund (langsam bewegt) ----
(() => {
  const cv = document.getElementById("bg"), cx = cv.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const R = 70, H = R * Math.sqrt(3) / 2, hexes = [];
  for (let q = -20; q <= 20; q++) for (let r = -20; r <= 20; r++) {
    const x = q * 1.5 * R, y = (r + (q & 1) / 2) * 2 * H;
    if (Math.hypot(x, y) < 2100) hexes.push({x, y, ph: Math.random() * 6.28, sp: 0.15 + Math.random() * 0.2});
  }
  let W, Hh, dpr;
  const size = () => { dpr = Math.min(devicePixelRatio || 1, 2); W = innerWidth; Hh = innerHeight;
    cv.width = W * dpr; cv.height = Hh * dpr; cx.setTransform(dpr, 0, 0, dpr, 0, 0); };
  size(); addEventListener("resize", size);
  const tilt = 1.0, D = 900;
  function proj(x, y, z, a) {
    const c = Math.cos(a), s = Math.sin(a);
    const rx = x * c - y * s, ry = x * s + y * c;
    const py = ry * Math.cos(tilt) - z * Math.sin(tilt), pz = ry * Math.sin(tilt) + z * Math.cos(tilt) + D;
    const f = Math.max(W, Hh) * 0.9;
    return [W / 2 + f * rx / pz, Hh * 0.42 + f * py / pz, pz];
  }
  function frame(ms) {
    const t = still ? 0 : ms / 1000;
    const a = t * 0.012;                                   // sehr langsame Drehung
    const lx = Math.cos(t * 0.05) * 500, ly = Math.sin(t * 0.04) * 400;   // wandernder Lichtpunkt
    cx.fillStyle = "#08080a"; cx.fillRect(0, 0, W, Hh);
    const list = hexes.map(h => {
      const z = 22 * Math.sin(t * h.sp * 0.5 + h.ph);     // Waben heben und senken sich
      const pts = [];
      for (let k = 0; k < 6; k++) { const an = k * Math.PI / 3;
        pts.push(proj(h.x + R * 0.94 * Math.cos(an), h.y + R * 0.94 * Math.sin(an), z, a)); }
      const ctr = proj(h.x, h.y, z, a);
      const light = Math.max(0, 1 - Math.hypot(h.x - lx, h.y - ly) / 650);
      return {pts, depth: ctr[2], z, light};
    }).filter(o => o.depth > 120).sort((p, q) => q.depth - p.depth);
    for (const o of list) {
      const fog = Math.max(0, Math.min(1, 1.15 - o.depth / 2600));
      const lift = (o.z + 22) / 44;
      cx.beginPath(); o.pts.forEach(([x, y], k) => k ? cx.lineTo(x, y) : cx.moveTo(x, y)); cx.closePath();
      const g = 14 + lift * 10 + o.light * 18;
      cx.fillStyle = `rgba(${g + 4},${g + 2},${g},${0.95 * fog})`; cx.fill();
      const al = fog * (0.12 + o.light * 0.75 + lift * 0.12);
      cx.strokeStyle = `rgba(212,175,55,${al * 0.35})`; cx.lineWidth = 5; cx.stroke();
      cx.strokeStyle = `rgba(245,215,122,${al})`; cx.lineWidth = 1.2; cx.stroke();
    }
    const v = cx.createRadialGradient(W / 2, Hh / 2, Math.min(W, Hh) * 0.2, W / 2, Hh / 2, Math.max(W, Hh) * 0.8);
    v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,0.75)");
    cx.fillStyle = v; cx.fillRect(0, 0, W, Hh);
    if (!still) requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
})();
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
  const up = b.filter(x => x.date >= today);
  const when = x => `${TAGE[de(wd(x.date))]}, ${fmt(x.date)}`;
  const warn = x => x.unsure ? ' <span class="warn">bitte prüfen</span>' : "";
  $("up").innerHTML = up.map(x => `<li><span><b>${esc(x.name)}</b> &middot; ${when(x)}${warn(x)}</span>` +
    `<span class="t">${esc(x.time)}</span></li>`).join("") || '<li class="empty">Noch nichts gebucht</li>';

  // Freunde: alle Namen aus Plan und Buchungen
  const names = [...new Set([...data.recurring.map(r => r.name), ...data.oneoff.map(o => o.name), ...b.map(x => x.name)])]
    .sort((x, y) => x.localeCompare(y, "de"));
  $("friends").innerHTML = names.map(n => {
    const mine = up.filter(x => x.name === n);
    const rules = data.recurring.filter(r => r.name === n).map(r =>
        `<li><span>jeden ${r.weekdays.map(w => KURZ[w]).join(", ")} ${esc(r.time)} &middot; ${r.until ? "bis " + fmt(r.until) : "unbegrenzt"}</span>` +
        `<button class="del" data-id="${esc(r.id)}">Entfernen</button></li>`)
      .concat(data.oneoff.filter(o => o.name === n).map(o =>
        `<li><span>einmalig ${KURZ[de(wd(o.date))]} ${fmt(o.date)} ${esc(o.time)}</span>` +
        `<button class="del" data-id="${esc(o.id)}">Entfernen</button></li>`));
    const past = b.filter(x => x.name === n && x.date < today).length;
    return `<details class="friend"><summary><b>${esc(n)}</b><span>${mine.length} kommend</span></summary><div class="inner">
      <h3>Kommende Termine</h3><ul>${mine.map(x => `<li><span>${when(x)}${warn(x)}</span><span class="t">${esc(x.time)}</span></li>`).join("")
        || '<li class="empty">Keine</li>'}</ul>
      <h3>Automatisch buchen</h3><ul>${rules.join("") || '<li class="empty">Nichts eingetragen</li>'}</ul>
      ${past ? `<div class="hint">Schon ${past} vergangene Termine.</div>` : ""}
      <button class="small add-for" data-name="${esc(n)}" type="button">Termin für ${esc(n)} eintragen</button>
    </div></details>`;
  }).join("") || '<div class="hint">Noch keine Freunde eingetragen.</div>';
  document.querySelectorAll(".del").forEach(btn => btn.onclick = () => {
    if (confirm("Diesen Eintrag entfernen? Schon gebuchte Termine bleiben bestehen."))
      send({type: "delete", id: btn.dataset.id}, "rules-msg", "Gesendet. Wird innerhalb einer Stunde entfernt.");
  });
  document.querySelectorAll(".add-for").forEach(btn => btn.onclick = () => { $("name").value = btn.dataset.name; show("v-new"); });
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
function show(view) {
  document.querySelectorAll(".view").forEach(v => v.hidden = v.id !== view);
  document.querySelectorAll("[data-view]").forEach(x => x.classList.toggle("on", x.dataset.view === view));
  $("menu").hidden = true; scrollTo(0, 0);
}
document.querySelectorAll("[data-view]").forEach(btn => btn.onclick = () => show(btn.dataset.view));
$("to-friends").onclick = () => show("v-rules");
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
  if (!/^[A-Za-zÀ-ÿ' .\-]{1,40}$/.test(name)) return say("Bitte einen gültigen Namen eingeben.");
  if (mode === "recurring")
    send({type: "recurring", name, weekday: +$("tag").value, time: $("zeit").value, weeks: +$("dauer").value},
         "msg", "Gesendet. Eine Bestätigung kommt per Push-Nachricht.");
  else {
    if (!$("datum").value) return say("Bitte ein Datum wählen.");
    send({type: "oneoff", name, date: $("datum").value, time: $("zeit1").value},
         "msg", "Gesendet. Eine Bestätigung kommt per Push-Nachricht.");
  }
};
</script>
</main></body></html>
"""

if __name__ == "__main__":
    build()
