/* Reachy Mini app: the browser UI. Talks only to /api (docs/app-api.md).
   Every feature degrades calmly when its endpoint is not there yet. */
"use strict";

const $ = (id) => document.getElementById(id);
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const params = new URLSearchParams(location.search);
if (params.get("theme") === "dark" || params.get("theme") === "light") document.documentElement.dataset.theme = params.get("theme");

// ---------------------------------------------------------------- icons
const ICONS = {
  play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.6v12.8a1 1 0 0 0 1.5.86l10.4-6.4a1 1 0 0 0 0-1.72L9.5 4.74A1 1 0 0 0 8 5.6z"/></svg>',
  stop: '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2.5"/></svg>',
  gear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>',
  search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
  camera: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8.5A2.5 2.5 0 0 1 6.5 6h1.2l1.5-2h5.6l1.5 2h1.2A2.5 2.5 0 0 1 20 8.5v8a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 16.5z"/><circle cx="12" cy="12.5" r="3.5"/></svg>',
  speak: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10v4h3.5L12 18V6L7.5 10z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/></svg>',
  chat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 12a7.5 7.5 0 0 1-11 6.6L4 20l1.4-4.6A7.5 7.5 0 1 1 20 12z"/></svg>',
  ear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10v4M7 7v10M11 4v16M15 8v8M19 10.5v3"/></svg>',
  sliders: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/></svg>',
  moon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>',
  sun: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/></svg>',
  busy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 3a9 9 0 1 1-9 9"/></svg>',
  hand: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 13V5.5a1.5 1.5 0 0 1 3 0V12M11 11V4.5a1.5 1.5 0 0 1 3 0V12M14 11.5V6a1.5 1.5 0 0 1 3 0v7.5a7 7 0 0 1-7 7h-.6a6 6 0 0 1-4.8-2.4L3.4 15a1.5 1.5 0 0 1 2.3-1.9L8 15.5"/></svg>',
  store: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5 5.5 4h13L20 9.5M4 9.5h16M4 9.5a2.7 2.7 0 0 0 5.3 0 2.7 2.7 0 0 0 5.4 0 2.7 2.7 0 0 0 5.3 0M5 12v8h14v-8M10 20v-5h4v5"/></svg>',
  spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M12 3c.6 4.6 2.4 6.4 7 7-4.6.6-6.4 2.4-7 7-.6-4.6-2.4-6.4-7-7 4.6-.6 6.4-2.4 7-7z"/><path d="M19 16c.2 1.6.9 2.3 2.5 2.5-1.6.2-2.3.9-2.5 2.5-.2-1.6-.9-2.3-2.5-2.5 1.6-.2 2.3-.9 2.5-2.5z"/></svg>',
  code: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="m8 8-4 4 4 4M16 8l4 4-4 4M13.5 5l-3 14"/></svg>',
  close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  volume: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10v4h3.5L12 18V6L7.5 10z"/><path d="M16 9a4 4 0 0 1 0 6"/></svg>',
  eye: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/></svg>',
  people: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="8" r="3.2"/><path d="M3 19.5a6 6 0 0 1 12 0"/><path d="M15.5 4.9a3.2 3.2 0 0 1 0 6.2M17.5 14a6 6 0 0 1 3.5 5.5"/></svg>',
  key: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="15" r="4"/><path d="m11 12 8.5-8.5M16.5 6.5l2.5 2.5M14.5 8.5l2 2"/></svg>',
  power: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M12 3v8"/><path d="M6.4 6.6a8 8 0 1 0 11.2 0"/></svg>',
  muted: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10v4h3.5L12 18V6L7.5 10z"/><path d="m16 10 4 4M20 10l-4 4"/></svg>',
};
const icon = (name) => `<span class="ico" aria-hidden="true">${ICONS[name] || ""}</span>`;
function paintIcons(root = document) {
  for (const el of root.querySelectorAll(".ico[data-icon]")) { el.innerHTML = ICONS[el.dataset.icon] || ""; el.setAttribute("aria-hidden", "true"); }
}

// ---------------------------------------------------------------- the robot face
// A tiny drawing of the robot: white rounded head, big black eyes, sage body, terracotta antenna tips.
function face(mood = "plain", tilt = 0) {
  const ant = { plain: [14, -14], happy: [24, -24], sad: [62, -62], surprised: [3, -3], angry: [-8, 8], sleepy: [48, -48],
    curious: [30, -6], calm: [10, -10], dance: [36, -18], quick: [14, -14] }[mood] || [14, -14];
  const antenna = (x, deg) => `<g transform="rotate(${deg} ${x} 30)"><path d="M${x} 30 V12" stroke="var(--stem)" stroke-width="2.4" stroke-linecap="round"/><circle cx="${x}" cy="10" r="4.2" fill="#c4553b"/></g>`;
  let eyes;
  const L = 47, R = 73, Y = 50;
  switch (mood) {
    case "happy": case "dance":
      eyes = `<path d="M${L - 8} ${Y + 2}q8 -10 16 0M${R - 8} ${Y + 2}q8 -10 16 0" stroke="var(--eye)" stroke-width="5" fill="none" stroke-linecap="round"/>`; break;
    case "sleepy":
      eyes = `<path d="M${L - 8} ${Y + 1}q8 6 16 0M${R - 8} ${Y + 1}q8 6 16 0" stroke="var(--eye)" stroke-width="4.5" fill="none" stroke-linecap="round"/>`; break;
    case "surprised":
      eyes = `<circle cx="${L}" cy="${Y}" r="11" fill="var(--eye)"/><circle cx="${R}" cy="${Y}" r="11" fill="var(--eye)"/>`
        + `<circle cx="${L + 3.5}" cy="${Y - 4}" r="3" fill="#fff"/><circle cx="${R + 3.5}" cy="${Y - 4}" r="3" fill="#fff"/>`; break;
    case "sad":
      eyes = `<circle cx="${L}" cy="${Y + 3}" r="8" fill="var(--eye)"/><circle cx="${R}" cy="${Y + 3}" r="8" fill="var(--eye)"/>`
        + `<path d="M${L - 11} ${Y - 9}l18 5V${Y - 10}zM${R + 11} ${Y - 9}l-18 5V${Y - 10}z" fill="var(--head)"/>`
        + `<circle cx="${L + 2.5}" cy="${Y + 1}" r="2.2" fill="#fff"/><circle cx="${R + 2.5}" cy="${Y + 1}" r="2.2" fill="#fff"/>`; break;
    case "angry":
      eyes = `<circle cx="${L}" cy="${Y}" r="9" fill="var(--eye)"/><circle cx="${R}" cy="${Y}" r="9" fill="var(--eye)"/>`
        + `<path d="M${L - 11} ${Y - 12}l22 8V${Y - 12}zM${R + 11} ${Y - 12}l-22 8V${Y - 12}z" fill="var(--head)"/>`; break;
    case "curious":
      eyes = `<circle cx="${L}" cy="${Y}" r="8" fill="var(--eye)"/><circle cx="${R}" cy="${Y - 1}" r="10.5" fill="var(--eye)"/>`
        + `<circle cx="${L + 2.5}" cy="${Y - 3}" r="2.4" fill="#fff"/><circle cx="${R + 3}" cy="${Y - 4.5}" r="3" fill="#fff"/>`; break;
    default:
      eyes = `<circle cx="${L}" cy="${Y}" r="9.5" fill="var(--eye)"/><circle cx="${R}" cy="${Y}" r="9.5" fill="var(--eye)"/>`
        + `<circle cx="${L + 3}" cy="${Y - 3.5}" r="2.6" fill="#fff"/><circle cx="${R + 3}" cy="${Y - 3.5}" r="2.6" fill="#fff"/>`;
  }
  return `<svg class="face" viewBox="0 0 120 100" aria-hidden="true">
    <rect x="31" y="66" width="58" height="40" rx="20" fill="var(--sage-2)"/>
    <g class="head" transform="rotate(${tilt} 60 50)">
      ${antenna(46, -ant[0])}${antenna(74, -ant[1])}
      <rect x="22" y="26" width="76" height="50" rx="25" fill="var(--head)" stroke="rgba(0,0,0,.08)" stroke-width="1.2"/>
      ${eyes}
    </g></svg>`;
}

const MOODS = [
  ["happy", /cheer|enthus|laugh|proud|success|welcom|grate|lov|yes(?!_sad)|relief|helpful|electric|toc|come|dance/],
  ["sad", /sad|downcast|lonely|resign|dying|exhaust|bored|lost|uncomfort/],
  ["surprised", /amaz|surpris|oops|scared|fear|anxi/],
  ["angry", /furious|rage|irrit|displeas|contempt|frustr|disgust|reprim|go_away|impatient|no\d|no_excited/],
  ["sleepy", /sleep|tired|serenity|calming|wake/],
  ["curious", /curious|inquir|confus|uncertain|incompreh|thought|attentive|understand|shy|waiting|indiffer/],
];
function moodOf(name) { for (const [m, re] of MOODS) if (re.test(name)) return m; return "plain"; }
function hash(s) { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) | 0; return Math.abs(h); }

// ---------------------------------------------------------------- names
const QUICK = {
  neutral: ["Centre", "Look straight ahead, calm and still.", "plain"],
  nod: ["Nod", "A friendly yes.", "happy"],
  shake: ["Shake", "A gentle no.", "plain"],
  tilt: ["Tilt", "Tilt the head, curious.", "curious"],
  look_around: ["Look around", "Have a look at the room.", "curious"],
  antennas_happy: ["Happy antennas", "Wiggle the antennas with joy.", "happy"],
  antennas_sad: ["Sad antennas", "Let the antennas droop.", "sad"],
  breathe: ["Breathe", "Slow, calm breathing.", "calm"],
  dance: ["Little dance", "A short happy dance.", "dance"],
  wake_up: ["Wake up", "Stretch and wake up.", "sleepy"],
  goto_sleep: ["Sleep", "Settle down to sleep.", "sleepy"],
};
const TITLES = { "mini-deep-sleep": "Deep sleep", "wake-mini-up": "Wake up", "toc-toc-toc": "Knock knock", no_excited1: "No! (excited)",
  no_sad1: "No (sadly)", yes_sad1: "Yes (sadly)", go_away1: "Go away", come1: "Come here" };
function titleOf(name) {
  if (QUICK[name]) return QUICK[name][0];
  if (TITLES[name]) return TITLES[name];
  const m = name.match(/^(.*?)(\d+)$/);
  let base = (m ? m[1] : name).replace(/[_-]+/g, " ").trim();
  base = base.charAt(0).toUpperCase() + base.slice(1);
  return m && m[2] !== "1" ? `${base} ${m[2]}` : base;
}
function pretty(running) {
  if (!running) return "";
  const n = String(running).replace(/^move:/, "");
  return titleOf(n);
}

// ---------------------------------------------------------------- requests
async function request(path, opt = {}) {
  let r;
  try { r = await fetch(path, { cache: "no-store", ...opt }); }
  catch (e) { const err = new Error("offline"); err.status = 0; throw err; }
  let data = null;
  try { data = await r.json(); } catch (e) { /* not JSON */ }
  if (!r.ok) {
    const d = data && (data.detail ?? data.error ?? data.message);
    const err = new Error(typeof d === "string" ? d : r.statusText);
    err.status = r.status; err.data = data; throw err;
  }
  return data ?? {};
}
const get = (path) => request(path);
const post = (path, body) => request(path, body === undefined ? { method: "POST" }
  : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const put = (path, body) => request(path, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

const robotName = () => (settings && settings.name) || "Reachy";
function humanError(err, what = "That") {
  const s = err && err.status;
  if (s === 0) return "Can't reach the robot's app. Is it still running on this computer?";
  if (s === 409 && err.data && err.data.code === "ai_running") return "AI mode is on. Stop it first to do this by hand.";
  if (s === 409) {
    const doing = pretty(String(err.message || "").replace(/^busy:\s*/i, ""));
    return doing && !/busy/i.test(doing) ? `${robotName()} is busy with “${doing}”. Press Stop, or wait a moment.`
      : `${robotName()} is busy right now. Press Stop, or wait a moment.`;
  }
  if (s === 404 || s === 405 || s === 501) return `${what} isn't available yet. It arrives with the next app update.`;
  if (s === 503) return `${what} isn't available right now. Check that the robot is plugged in.`;
  if (s === 400 || s === 422) return "That didn't quite work. Please check and try again.";
  return "Something went wrong. Please try again in a moment.";
}
function toast(msg, ms = 2600) {
  const t = $("toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => t.classList.remove("show"), ms);
}
function wsUrl(path) { return `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}${path}`; }

// ---------------------------------------------------------------- state
let info = null, settings = null, status = null, online = null;
let running = null, busy = false, lastTouch = 0;
let presets = [];

// ---------------------------------------------------------------- top bar
function setPill(el, cls, text, title) {
  el.className = el.className.replace(/\b(ok|bad|off|wait)\b/g, "").trim() + " " + cls;
  el.querySelector(".pill-text").textContent = text;
  if (title) el.title = title;
}
const CHIP = { asleep: ["Asleep", "moon"], waking: ["Waking up", "sun"], awake: ["Awake", "sun"], busy: ["Busy", "busy"] };

function deriveState(s) {
  if (!s) return "disconnected";
  if (s.state) return s.state;
  if (!s.connected) return "disconnected";
  if (s.busy) return (s.behaviour === "wake_up") ? "waking" : "busy";
  const last = s.last && typeof s.last === "object" ? s.last.name : s.last;
  if (last === "goto_sleep") return "asleep";
  return "awake";
}

function renderTop() {
  const conn = $("pill-conn"), power = $("pill-power"), chip = $("state-chip");
  if (online === false) {
    setPill(conn, "bad", "App offline");
    setPill(power, "off", "Power unknown");
    chip.hidden = true; setSleepToggle(null); return;
  }
  if (!status) return;
  setPill(conn, status.connected ? "ok" : "bad", status.connected ? ("Connected") : "Not connected");
  const p = status.power;
  power.hidden = !("power" in status);  // older app: no power monitor yet
  if (!status.connected) setPill(power, "off", "Power unknown", "Connect the robot to check its power");
  else if (p === "on") setPill(power, "ok", "Power on", "Checked " + ago(status.power_checked_at) + ". Click to check now.");
  else if (p === "off") setPill(power, "off", "Power off", "Switch the robot on. Click to check now.");
  else setPill(power, "wait", "Checking…", "Checking whether the robot's power is on");
  const st = deriveState(status);
  const c = CHIP[st];
  chip.hidden = !c;
  if (c) {
    chip.className = "chip " + st;
    chip.querySelector(".chip-icon").innerHTML = ICONS[c[1]];
    const r = String(running || "").replace(/^move:/, "");
    chip.querySelector(".chip-text").textContent = st === "busy" && running
      ? (/sleep/.test(r) ? "Going to sleep" : /wake/.test(r) ? "Waking up" : `Busy: ${pretty(running)}`) : c[0];
  }
  setSleepToggle(status.connected ? st : null);
}
function ago(t) {
  if (!t) return "just now";
  const s = Math.max(0, Math.round(Date.now() / 1000 - t));
  return s < 5 ? "just now" : s < 90 ? `${s} s ago` : `${Math.round(s / 60)} min ago`;
}
function setSleepToggle(st) {
  for (const b of $("sleep-toggle").querySelectorAll("button")) {
    const on = st === "asleep" ? b.dataset.v === "asleep" : (st === "awake" || st === "waking" || st === "busy") ? b.dataset.v === "awake" : false;
    b.setAttribute("aria-pressed", String(on));
    b.disabled = !st;
  }
}
$("sleep-toggle").addEventListener("click", async (ev) => {
  const b = ev.target.closest("button"); if (!b || b.disabled) return;
  const toSleep = b.dataset.v === "asleep";
  try {
    try { await post(toSleep ? "/api/sleep" : "/api/wake"); }
    catch (e) { if (e.status === 404 || e.status === 405) await post(`/api/behavior/${toSleep ? "goto_sleep" : "wake_up"}`); else throw e; }
    setRunning(toSleep ? "goto_sleep" : "wake_up");
    toast(toSleep ? `${robotName()} is going to sleep.` : `${robotName()} is waking up.`);
  } catch (e) { toast(humanError(e, toSleep ? "Sleep" : "Waking up")); }
});
$("pill-power").addEventListener("click", async () => {
  if (!status || !status.connected) return;
  setPill($("pill-power"), "wait", "Checking…");
  try { const r = await post("/api/power/check"); if (status) status.power = r.power; renderTop(); }
  catch (e) { toast(e.status === 409 ? "The speaker is busy. The power will be checked in a moment." : humanError(e, "The power check")); renderTop(); }
});

async function stopAll() {
  pending = null;
  const aiWasOn = typeof aiOn === "function" && aiOn();
  if (aiWasOn) await aiStop(true);  // otherwise AI mode would move it again straight away
  try {
    const r = await post("/api/stop");
    setRunning(null); lastTouch = 0; if (r && r.pose) showPose(r.pose);
    toast(aiWasOn ? "Stopped. AI mode is off and the robot is holding still." : "Stopped. Holding still.");
  } catch (e) { toast(humanError(e, "Stop")); }
}
$("stop").addEventListener("click", stopAll);

// ---------------------------------------------------------------- disconnected banner
function renderBanner() {
  const ban = $("banner");
  if (online === false) {
    ban.hidden = false;
    $("banner-art").innerHTML = face("sleepy", -6);
    $("banner-title").textContent = "The robot's app isn't running";
    $("banner-lead").textContent = "This page talks to a small app on this computer. It seems to have stopped.";
    $("banner-steps").innerHTML = "<li><span>Start the robot's app again on this computer.</span></li><li><span>Keep this page open. It reconnects by itself.</span></li>";
    $("banner-foot").textContent = "Trying again every few seconds…";
  } else if (status && !status.connected) {
    ban.hidden = false;
    $("banner-art").innerHTML = face("sleepy", 6);
    $("banner-title").textContent = `Let's connect ${robotName()}`;
    $("banner-lead").textContent = "The robot isn't talking to this computer yet. Two quick things:";
    $("banner-steps").innerHTML = "<li><span>Plug the USB cable into the port on the robot's <b>foot</b>, and the other end into this computer.</span></li>"
      + "<li><span>Switch the robot's <b>power on</b>.</span></li>";
    $("banner-foot").textContent = "Waiting for the robot. It appears here by itself.";
  } else ban.hidden = true;
}

// ---------------------------------------------------------------- moves gallery
let moves = { quick: [], emotions: [], dances: [] };
let tab = "quick", showAll = false;
const LIMIT = 12;
const cardEls = new Map();  // key -> element

function buildMoves() {
  const host = $("cards"); host.innerHTML = ""; cardEls.clear();
  for (const group of ["quick", "emotions", "dances"]) {
    $(`n-${group}`).textContent = moves[group].length || "";
    for (const m of moves[group]) {
      const el = document.createElement("article");
      el.className = "card"; el.dataset.group = group; el.dataset.key = m.key;
      el.dataset.find = `${m.title} ${m.name} ${m.description || ""} ${group}`.toLowerCase().replace(/[_-]/g, " ");
      const mood = group === "dances" ? ["dance", "plain", "curious", "dance", "surprised"][hash(m.name) % 5] : m.mood;
      const tileClass = group === "quick" ? "m-quick" : group === "dances" ? "m-dance" : `m-${mood === "curious" ? "calm" : mood}`;
      const tilt = group === "dances" ? ((hash(m.name) % 21) - 10) : mood === "curious" ? 8 : 0;
      el.innerHTML = `
        <div class="tile ${tileClass}">${face(mood, tilt)}
          <span class="playing-badge"><span class="eq"><i></i><i></i><i></i></span>Playing</span>
        </div>
        <div class="card-body">
          <div class="card-head">
            <div class="card-title"><h3>${esc(m.title)}</h3>${m.duration ? `<span class="dur">${m.duration.toFixed(1)} s</span>` : ""}</div>
            <button class="play" type="button" aria-label="Play ${esc(m.title)}">${icon("play")}</button>
          </div>
          ${m.short ? `<p class="card-desc" title="${esc(m.description || m.short)}">${esc(m.short)}</p>` : ""}
        </div>`;
      el.querySelector(".play").addEventListener("click", () => playOrStop(m));
      host.appendChild(el); cardEls.set(m.key, el);
    }
  }
  filterMoves();
  paintRunning();
}

function filterMoves() {
  const q = $("move-search").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  let shown = 0, total = 0;
  for (const el of cardEls.values()) {
    const match = q.length ? q.every((w) => el.dataset.find.includes(w)) : el.dataset.group === tab;
    if (match) total++;
    const visible = match && (q.length || showAll || total <= LIMIT);
    el.hidden = !visible;
    if (visible) shown++;
  }
  for (const t of $("move-tabs").querySelectorAll("[role=tab]")) t.setAttribute("aria-selected", String(!q.length && t.dataset.tab === tab));
  const empty = $("cards-empty");
  if (!cardEls.size) { empty.hidden = false; empty.textContent = "Loading moves…"; }
  else if (!total) {
    empty.hidden = false;
    empty.textContent = q.length ? `No moves match “${$("move-search").value.trim()}”. Try another word, like happy or dance.`
      : tab === "quick" ? "No quick moves yet." : "No recorded moves on this computer yet. Ask whoever set up the robot to download them once.";
  } else empty.hidden = true;
  const more = $("show-all");
  more.hidden = !!q.length || showAll || total <= LIMIT;
  more.textContent = `Show all ${total}`;
}

for (const t of $("move-tabs").querySelectorAll("[role=tab]")) {
  t.addEventListener("click", () => { tab = t.dataset.tab; showAll = false; $("move-search").value = ""; filterMoves(); });
}
$("move-tabs").addEventListener("keydown", (ev) => {
  if (ev.key !== "ArrowRight" && ev.key !== "ArrowLeft") return;
  const tabs = [...$("move-tabs").querySelectorAll("[role=tab]")];
  const i = tabs.indexOf(document.activeElement); if (i < 0) return;
  const next = tabs[(i + (ev.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
  next.focus(); next.click();
});
$("move-search").addEventListener("input", filterMoves);
$("show-all").addEventListener("click", () => { showAll = true; filterMoves(); });

async function playOrStop(m) {
  if (running === m.key) return stopAll();
  if (busy) { toast(`${robotName()} is busy with “${pretty(running)}”. Press Stop first.`); return; }
  try {
    if (m.group === "quick") await post(`/api/behavior/${encodeURIComponent(m.name)}`);
    else await post(`/api/moves/${encodeURIComponent(m.name)}`);
    setRunning(m.key);
  } catch (e) { toast(humanError(e, "That move")); }
}

function setRunning(key) {
  running = key || null; busy = !!running;
  paintRunning(); renderTop();
}
function paintRunning() {
  for (const [k, el] of cardEls) {
    const on = k === running;
    el.classList.toggle("playing", on);
    el.classList.toggle("dim", busy && !on);
    const b = el.querySelector(".play");
    b.innerHTML = icon(on ? "stop" : "play");
    b.setAttribute("aria-label", `${on ? "Stop" : "Play"} ${el.querySelector("h3").textContent}`);
  }
  for (const k in inputs) inputs[k].disabled = busy;
  $("moves-sub").textContent = busy ? `Playing “${pretty(running)}”. Tap its card, or Stop, to cut it short.` : "Tap a card to play it. One move runs at a time.";
}

// ---------------------------------------------------------------- pose sliders (latest value wins, ~20 Hz)
const SLIDERS = [
  ["Head position", [["x", "Forward / back", "mm"], ["y", "Left / right", "mm"], ["z", "Up / down", "mm"]]],
  ["Head angle", [["roll", "Tilt", "°"], ["pitch", "Nod", "°"], ["yaw", "Turn", "°"]]],
  ["Body and antennas", [["body_yaw", "Body turn", "°"], ["antenna_right", "Right antenna", "°"], ["antenna_left", "Left antenna", "°"]]],
];
let inputs = {}, pending = null, inFlight = false, lastSent = 0;
function readPose() { const p = {}; for (const k in inputs) p[k] = Number(inputs[k].value); return p; }
function queuePose() { pending = readPose(); lastTouch = Date.now(); pump(); }
async function pump() {
  if (inFlight || !pending) return;
  const wait = 50 - (Date.now() - lastSent);
  if (wait > 0) { clearTimeout(pump.t); pump.t = setTimeout(pump, wait); return; }
  const p = pending; pending = null; inFlight = true; lastSent = Date.now();
  try { await post("/api/pose", p); }
  catch (e) { toast(humanError(e, "Moving by hand")); }
  finally { inFlight = false; if (pending) pump(); }
}
const fmt = (v, unit) => unit === "mm" ? `${Number(v).toFixed(1)} mm` : `${Number(v).toFixed(0)}°`;
function buildSliders(limits) {
  const root = $("sliders"); root.innerHTML = ""; inputs = {};
  for (const [title, items] of SLIDERS) {
    const g = document.createElement("div"); g.className = "group";
    g.innerHTML = `<h3>${title}</h3>`;
    for (const [key, label, unit] of items) {
      if (!limits[key]) continue;
      const [lo, hi] = limits[key];
      const w = document.createElement("div"); w.className = "slider";
      w.innerHTML = `<label for="sl-${key}">${label}</label><output for="sl-${key}">${fmt(0, unit)}</output>
        <input type="range" id="sl-${key}" min="${lo}" max="${hi}" step="${unit === "mm" ? 0.5 : 1}" value="0">`;
      g.appendChild(w);
      const inp = w.querySelector("input"), out = w.querySelector("output");
      inp.addEventListener("input", () => { out.textContent = fmt(inp.value, unit); queuePose(); });
      inp.unit = unit; inp.out = out; inputs[key] = inp;
    }
    root.appendChild(g);
  }
}
function showPose(p) {
  if (!p || Date.now() - lastTouch < 1200) return;  // don't fight a finger
  for (const k in inputs) {
    const inp = inputs[k]; if (document.activeElement === inp || p[k] === undefined) continue;
    inp.value = p[k]; inp.out.textContent = fmt(p[k], inp.unit);
  }
}
$("neutral").addEventListener("click", async () => {
  try { await post("/api/neutral"); setRunning("neutral"); } catch (e) { toast(humanError(e, "Centring")); }
});

// ---------------------------------------------------------------- say
$("say-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const text = $("say-text").value.trim(); if (!text) { $("say-text").focus(); return; }
  $("say-btn").disabled = true;
  try { await post("/api/say", { text }); $("say-text").value = ""; toast(`${robotName()} is speaking…`); }
  catch (e) { toast(e.status === 409 ? `${robotName()} is still speaking. One moment.` : humanError(e, "Speaking")); }
  finally { $("say-btn").disabled = false; }
});

// ---------------------------------------------------------------- camera
let camImg = null;
function cameraMsg(text) { $("camera-msg").textContent = text; }
function cameraOn() {
  const box = $("camera");
  if (status && status.devices && status.devices.camera === false) {
    cameraMsg("No camera found. Check that the robot's USB cable is plugged in."); $("camera-toggle").checked = false; return;
  }
  cameraOff(true);
  cameraMsg("Starting the camera…");
  const img = document.createElement("img");
  img.alt = "Live view from the robot's camera";
  const tag = document.createElement("span"); tag.className = "live-tag"; tag.textContent = "LIVE";
  img.addEventListener("load", () => box.classList.add("live"), { once: true });
  img.addEventListener("error", () => {
    if (camImg !== img) return;
    cameraOff(true); $("camera-toggle").checked = false;
    cameraMsg("The camera isn't available right now. Check the robot is plugged in, then try again.");
  });
  img.src = `/api/camera.mjpg?t=${Date.now()}`;
  box.append(img, tag); camImg = img;
}
function cameraOff(quiet) {
  const box = $("camera"); box.classList.remove("live");
  if (camImg) { camImg.removeAttribute("src"); camImg.remove(); camImg = null; }
  box.querySelector(".live-tag")?.remove();
  if (!quiet) cameraMsg("The camera is off. Turn it on to see through your robot's eyes.");
}
$("camera-toggle").addEventListener("change", (ev) => (ev.target.checked ? cameraOn() : cameraOff()));
document.addEventListener("visibilitychange", () => {
  if (!$("camera-toggle").checked) return;
  if (document.hidden) cameraOff(true); else cameraOn();
});

// ---------------------------------------------------------------- listen (Web Audio, 16 kHz PCM16)
let listenWs = null, actx = null, gain = null, playHead = 0, listenOpened = false, listenWanted = false, muted = false, interimLi = null;
function b64ToFloat(b64) {
  const bin = atob(b64); const n = bin.length >> 1; const out = new Float32Array(n);
  for (let i = 0; i < n; i++) { let v = bin.charCodeAt(2 * i) | (bin.charCodeAt(2 * i + 1) << 8); if (v >= 32768) v -= 65536; out[i] = v / 32768; }
  return out;
}
function playChunk(samples, rate) {
  if (!actx || !samples.length) return;
  const buf = actx.createBuffer(1, samples.length, rate || 16000);
  buf.copyToChannel(samples, 0);
  const src = actx.createBufferSource(); src.buffer = buf; src.connect(gain);
  const now = actx.currentTime;
  if (playHead < now + 0.03 || playHead > now + 0.6) playHead = now + 0.08;  // catch up, keep latency low
  src.start(playHead); playHead += buf.duration;
}
function setLevel(rms) { $("meter-bar").style.width = `${Math.round(Math.min(1, Math.sqrt(Math.max(0, rms)) * 2.4) * 100)}%`; }
function addTranscript(text, final) {
  const list = $("transcript"); text = String(text || "").trim(); if (!text) return;
  if (!interimLi) {
    interimLi = document.createElement("li");
    const t = new Date();
    interimLi.innerHTML = `<time>${t.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</time><span></span>`;
    list.appendChild(interimLi);
  }
  interimLi.querySelector("span").textContent = text;
  interimLi.classList.toggle("interim", !final);
  if (final) interimLi = null;
  while (list.children.length > 40) list.firstElementChild.remove();
  list.scrollTop = list.scrollHeight;
}
async function listenStart() {
  listenWanted = true; listenOpened = false;
  try {
    actx = actx || new (window.AudioContext || window.webkitAudioContext)();
    if (!gain) { gain = actx.createGain(); gain.connect(actx.destination); }
    gain.gain.value = muted ? 0 : 1;
    actx.resume().catch(() => {});
  } catch (e) { /* audio optional: still show the transcript */ }
  $("listen-msg").textContent = "Connecting to the microphone…";
  let ws;
  try { ws = new WebSocket(wsUrl("/api/listen")); } catch (e) { return listenFail("Listening isn't available right now."); }
  listenWs = ws;
  ws.onopen = () => { listenOpened = true; $("listen-msg").textContent = "Listening. Words people say appear below."; $("listen-mute").hidden = false; };
  ws.onmessage = (ev) => {
    let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
    if (m.type === "audio" && m.pcm16) {
      const f = b64ToFloat(m.pcm16); playChunk(f, m.rate);
      if (m.rms === undefined) { let s = 0; for (let i = 0; i < f.length; i++) s += f[i] * f[i]; setLevel(Math.sqrt(s / (f.length || 1))); }
    } else if (m.type === "level") setLevel(m.rms);
    else if (m.type === "transcript") addTranscript(m.text, m.final !== false);
    else if (m.type === "error") $("listen-msg").textContent = m.message && m.message.length < 140 && !/Traceback|Error:/.test(m.message) ? m.message : "Listening hit a problem. Try again in a moment.";
  };
  ws.onclose = () => {
    if (listenWs !== ws) return;
    listenWs = null;
    if (listenWanted) listenFail(listenOpened ? "Listening stopped. Turn it on again to resume." : "Listening isn't available yet. It arrives with the next app update.");
  };
}
function listenFail(msg) {
  listenWanted = false; $("listen-toggle").checked = false; $("listen-mute").hidden = true; setLevel(0);
  $("listen-msg").textContent = msg;
}
function listenStop() {
  listenWanted = false;
  if (listenWs) { const ws = listenWs; listenWs = null; ws.close(); }
  $("listen-mute").hidden = true; setLevel(0); playHead = 0; interimLi = null;
  $("listen-msg").textContent = "Hear the room through your robot's microphone, with a running transcript.";
}
$("listen-toggle").addEventListener("change", (ev) => (ev.target.checked ? listenStart() : listenStop()));
$("listen-mute").addEventListener("click", () => {
  muted = !muted; if (gain) gain.gain.value = muted ? 0 : 1;
  const b = $("listen-mute"); b.innerHTML = icon(muted ? "muted" : "volume");
  b.setAttribute("aria-label", muted ? "Unmute" : "Mute"); b.title = muted ? "Unmute" : "Mute";
});

// ---------------------------------------------------------------- talk
let talkWs = null, talking = false, actionRow = null;
const TALK_STATE = { listening: "Listening…", thinking: "Thinking…", speaking: "Speaking…", idle: "Ready. Say something near the robot.", stopped: "Conversation ended." };
function chatAdd(kind, text) {
  const chat = $("chat");
  if (kind === "action") {
    if (!actionRow || actionRow !== chat.lastElementChild) { actionRow = document.createElement("div"); actionRow.className = "actions"; chat.appendChild(actionRow); }
    const c = document.createElement("span"); c.className = "action-chip"; c.textContent = text; actionRow.appendChild(c);
  } else {
    const b = document.createElement("div"); b.className = `bubble ${kind}`; b.textContent = text; chat.appendChild(b);
  }
  while (chat.children.length > 60) chat.firstElementChild.remove();
  chat.scrollTop = chat.scrollHeight;
}
function talkState(text, live) { const el = $("talk-state"); el.textContent = text; el.classList.toggle("live", !!live); }
function showNoKey(show) { $("talk-nokey").hidden = !show; }
function setTalking(on) {
  talking = on;
  const b = $("talk-btn"); b.textContent = on ? "Stop talking" : "Start talking";
  b.classList.toggle("primary", !on); b.classList.toggle("danger", on);
}
function openTalkEvents() {
  if (talkWs) return;
  let ws; try { ws = new WebSocket(wsUrl("/api/talk/events")); } catch (e) { return; }
  talkWs = ws;
  ws.onmessage = (ev) => {
    let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
    const text = m.text ?? m.message ?? "";
    if (m.type === "heard") chatAdd("heard", text);
    else if (m.type === "reply") chatAdd("reply", text);
    else if (m.type === "action") chatAdd("action", pretty(m.name || m.action || text) || "action");
    else if (m.type === "state") { const s = m.state || text; talkState(TALK_STATE[s] || pretty(s), s !== "stopped" && s !== "idle"); if (s === "stopped") setTalking(false); }
    else if (m.type === "error") {
      if (m.code === "no_key") { showNoKey(true); setTalking(false); talkState("Add an Anthropic key to start a conversation."); }
      else chatAdd("note", "Something went wrong in the conversation. It will keep trying.");
    }
  };
  ws.onclose = () => { if (talkWs === ws) talkWs = null; };
}
$("talk-btn").addEventListener("click", async () => {
  const b = $("talk-btn"); b.disabled = true;
  try {
    if (talking) {
      await post("/api/talk/stop").catch(() => {});
      setTalking(false); talkState(TALK_STATE.stopped);
      if (talkWs) { talkWs.close(); talkWs = null; }
    } else {
      if (settings && settings.api_key_set === false) { showNoKey(true); talkState("Add an Anthropic key to start a conversation."); return; }
      openTalkEvents();
      await post("/api/talk/start");
      setTalking(true); talkState(TALK_STATE.listening, true);
    }
  } catch (e) {
    const code = e.data && (e.data.code || (e.data.detail && e.data.detail.code));
    if (code === "no_key" || /no_key|api key/i.test(e.message)) { showNoKey(true); talkState("Add an Anthropic key to start a conversation."); }
    else talkState(humanError(e, "Talking"));
    if (talkWs) { talkWs.close(); talkWs = null; }
  } finally { b.disabled = false; }
});
$("nokey-open").addEventListener("click", () => openWizard("settings", KEY_STEP));

// ---------------------------------------------------------------- settings / first-run wizard
const FALLBACK_PRESETS = [
  { id: "friendly", label: "Friendly greeter", text: "Warm and welcoming. Says hello to everyone who walks in and keeps things short and kind." },
  { id: "calm", label: "Calm helper", text: "Gentle, patient and quiet. Answers questions clearly and never rushes anyone." },
  { id: "playful", label: "Playful", text: "Cheerful and a little cheeky. Loves a joke and a little dance." },
  { id: "shopkeeper", label: "Shop assistant", text: "Helpful and to the point. Knows the shop, suggests things, and invites people to look around." },
];
let wz = { step: 0, mode: "setup", preset: "friendly", voice: "", voices: null };

function openWizard(mode, step = 0) {
  const s = settings || {};
  wz.mode = mode; wz.step = step;
  wz.preset = s.personality_preset || "friendly";
  wz.voice = s.voice || "";
  $("wz-name").value = s.name || "";
  $("wz-location").value = s.location || "";
  $("wz-personality").value = s.personality || "";
  $("wz-key").value = "";
  $("wz-key").placeholder = s.api_key_set ? "A key is saved. Paste a new one to replace it." : "sk-ant-…";
  $("wz-autowake").checked = s.auto_wake !== false;
  $("wz-extra").hidden = mode !== "settings";
  $("wz-dev").checked = devMode;
  $("wz-art").innerHTML = face("happy", -6);
  $("wizard").classList.toggle("settings", mode === "settings");
  // In Settings the key lives on the AI mode page; during first-run setup, on the Voice page.
  if (mode === "settings") $("wz-ai-key-slot").appendChild($("wz-key-block"));
  else $("wz-extra").before($("wz-key-block"));
  fillAiSettings(s);
  nameHint();
  teachOpen();
  renderPresets(); wzShow();
  if (!$("wizard").open) $("wizard").showModal();
}
function renderPresets() {
  presets = (settings && Array.isArray(settings.presets) && settings.presets.length) ? settings.presets : FALLBACK_PRESETS;
  const all = [...presets, { id: "custom", label: "Write my own", text: "Describe the personality in your own words." }];
  $("wz-presets").innerHTML = all.map((p) => `<button type="button" class="preset" role="radio" data-id="${esc(p.id)}" aria-checked="${p.id === wz.preset}">
      <b>${esc(p.label)}</b><small>${esc(p.text)}</small></button>`).join("");
  $("wz-custom-wrap").hidden = wz.preset !== "custom";
}
$("wz-presets").addEventListener("click", (ev) => {
  const b = ev.target.closest(".preset"); if (!b) return;
  wz.preset = b.dataset.id;
  for (const x of $("wz-presets").children) x.setAttribute("aria-checked", String(x === b));
  $("wz-custom-wrap").hidden = wz.preset !== "custom";
  if (wz.preset === "custom") $("wz-personality").focus();
});

async function loadVoices() {
  const box = $("wz-voices");
  if (wz.voices === null) {
    box.innerHTML = `<p class="voice-note">Finding voices…</p>`;
    try { const v = await get("/api/voices"); wz.voices = Array.isArray(v) ? v : (v.voices || []); }
    catch (e) { wz.voices = []; }
  }
  if (!wz.voices.length) {
    box.innerHTML = `<p class="voice-note">Voices will show up here after the next app update. ${wz.voice ? `For now your robot uses <b>${esc(wz.voice)}</b>.` : ""}</p>`;
    return;
  }
  if (!wz.voice) wz.voice = wz.voices[0].name;
  box.innerHTML = wz.voices.map((v) => `<div class="voice" role="radio" tabindex="0" data-name="${esc(v.name)}" aria-checked="${v.name === wz.voice}">
      <span class="radio" aria-hidden="true"></span>
      <span class="vname"><b>${esc(v.name)}</b><small>${esc(langName(v.lang))}</small></span>
      <button type="button" class="btn ghost small try" data-name="${esc(v.name)}" aria-label="Try ${esc(v.name)}">${icon("play")}Try</button>
    </div>`).join("");
  box.querySelector('[aria-checked="true"]')?.scrollIntoView({ block: "nearest" });
}
function langName(code) {
  if (!code) return "";
  try { return new Intl.DisplayNames([navigator.language || "en"], { type: "language" }).of(String(code).replace("_", "-")) || code; }
  catch (e) { return code; }
}
function pickVoice(el) {
  wz.voice = el.dataset.name;
  for (const x of $("wz-voices").querySelectorAll(".voice")) x.setAttribute("aria-checked", String(x === el));
}
$("wz-voices").addEventListener("click", async (ev) => {
  const tryBtn = ev.target.closest(".try");
  const row = ev.target.closest(".voice"); if (row) pickVoice(row);
  if (!tryBtn) return;
  tryBtn.disabled = true;
  try { await post("/api/voices/try", { voice: tryBtn.dataset.name }); toast(`Listen to the robot: this is ${tryBtn.dataset.name}.`); }
  catch (e) { toast(e.status === 409 ? "The robot is speaking. Try again in a moment." : humanError(e, "Trying a voice")); }
  finally { setTimeout(() => { tryBtn.disabled = false; }, 1200); }
});
$("wz-voices").addEventListener("keydown", (ev) => {
  const row = ev.target.closest(".voice");
  if (row && (ev.key === " " || ev.key === "Enter") && ev.target === row) { ev.preventDefault(); pickVoice(row); }
});

function wzShow() {
  const last = 3;
  if (wz.mode !== "settings" && wz.step > last) wz.step = last;
  for (const p of document.querySelectorAll(".wz-page")) p.hidden = Number(p.dataset.page) !== wz.step;
  document.querySelectorAll("#wz-steps button").forEach((b, i) => {
    b.setAttribute("aria-selected", String(i === wz.step)); b.classList.toggle("done", wz.mode === "setup" && i < wz.step);
  });
  document.querySelectorAll("#wz-dots i").forEach((d, i) => d.classList.toggle("on", i === wz.step));
  const back = $("wz-back"), next = $("wz-next");
  if (wz.mode === "settings") {
    back.textContent = "Cancel"; back.hidden = false; next.textContent = "Save";
  } else {
    back.textContent = wz.step === 0 ? "Later" : "Back"; next.textContent = wz.step === last ? "Finish" : "Next";
  }
  if (wz.step === 3) loadVoices();
  const focus = [$("wz-name"), $("wz-location"), null, null, null][wz.step];
  if (focus) setTimeout(() => focus.focus({ preventScroll: true }), 60);
}
$("wz-steps").addEventListener("click", (ev) => {
  const b = ev.target.closest("button"); if (!b || wz.mode !== "settings") return;
  wz.step = Number(b.dataset.step); wzShow();
});
$("wz-back").addEventListener("click", () => {
  if (wz.mode === "settings" || wz.step === 0) { $("wizard").close(); return; }
  wz.step--; wzShow();
});
$("wz-next").addEventListener("click", () => {
  if (wz.mode === "setup" && wz.step < 3) { wz.step++; wzShow(); return; }
  saveSettings();
});
$("wz-close").addEventListener("click", () => $("wizard").close());
$("wz-form").addEventListener("keydown", (ev) => {
  if (ev.key === "Enter" && ev.target.tagName === "INPUT") { ev.preventDefault(); $("wz-next").click(); }
});

async function saveSettings() {
  const body = {
    first_run_done: true,
    name: $("wz-name").value.trim() || "Reachy",
    location: $("wz-location").value.trim(),
    personality_preset: wz.preset,
    personality: wz.preset === "custom" ? $("wz-personality").value.trim() : (settings && settings.personality) || "",
  };
  if (wz.voice) body.voice = wz.voice;
  const key = $("wz-key").value.trim(); if (key) body.api_key = key;
  if (wz.mode === "settings") {
    if (!budgetCheck()) {  // not a valid amount: show it rather than save a wrong budget
      wz.step = 4; wzShow(); $("wz-budget-amount").focus(); toast("Enter a daily AI budget from $0 to $100."); return;
    }
    body.auto_wake = $("wz-autowake").checked; Object.assign(body, readAiSettings());
  }
  const btn = $("wz-next"); btn.disabled = true;
  try {
    const saved = await put("/api/settings", body);
    settings = { ...(settings || {}), ...body, ...(saved && typeof saved === "object" ? saved : {}) };
    delete settings.api_key;
    if (key) settings.api_key_set = true;
    applySettings();
    $("wizard").close();
    toast(wz.mode === "setup" ? `All set. Say hello to ${robotName()}!` : "Saved.");
  } catch (e) {
    toast(e.status === 404 || e.status === 405 ? "Settings can't be saved yet. They arrive with the next app update." : humanError(e, "Saving"), 3600);
  } finally { btn.disabled = false; }
}
$("open-settings").addEventListener("click", () => openWizard("settings", 0));

function applySettings() {
  const name = robotName();
  $("robot-name").textContent = name;
  document.title = `${name} · Reachy Mini`;
  showNoKey(settings && settings.api_key_set === false);
  renderBanner();
  renderAi();
}

// ---------------------------------------------------------------- dev mode (remembered in this browser)
const CHANNELS = ["Arm 1", "Arm 2", "Arm 3", "Arm 4", "Arm 5", "Arm 6", "Body", "Antenna R", "Antenna L"];
let devMode = false, devTimer = null, devMissingUntil = 0;
try { devMode = localStorage.getItem("reachy.dev") === "1"; } catch (e) { /* storage blocked: stays off */ }
if (params.get("dev") === "1") devMode = true;

function setDevMode(on, quiet) {
  devMode = !!on;
  try { localStorage.setItem("reachy.dev", devMode ? "1" : "0"); } catch (e) { /* not remembered, still works */ }
  $("dev-toggle").checked = devMode; $("wz-dev").checked = devMode;
  $("dev-panel").hidden = !devMode;
  clearTimeout(devTimer);
  if (devMode) { if (status) renderDevStatus(status); pollDev(); }
  if (!quiet) toast(devMode ? "Dev mode on. The Developer panel is at the bottom." : "Dev mode off.");
}
$("dev-toggle").addEventListener("change", (ev) => setDevMode(ev.target.checked));
$("wz-dev").addEventListener("change", (ev) => setDevMode(ev.target.checked, true));

function renderDevStatus(s) {
  $("s-port").textContent = s.simulated ? "Simulated (no robot attached)" : (s.port || "–");
  $("s-conn").textContent = s.connected ? "Connected" : "Disconnected";
  $("s-resets").textContent = s.resets ? `${s.resets} (power dip?)` : "0";
  $("s-busy").textContent = running ? pretty(running) : s.speaking ? "Speaking" : "Nothing (ready)";
  const box = $("pulses"), pulses = s.pulses || [];
  if (box.children.length !== pulses.length) {
    box.innerHTML = pulses.map((_, i) => `<div class="pulse"><small>${CHANNELS[i] || "Ch " + i}</small><b></b></div>`).join("");
  }
  pulses.forEach((v, i) => { box.children[i].querySelector("b").textContent = v; });
}

const DEV_ORDER = ["firmware", "firmware_version", "loop_hz", "loop_rate", "loop_rate_hz", "loop_jitter_ms", "jitter_ms", "jitter",
  "power_probe", "power_ratio", "power_probe_ratio", "power_probe_at", "clearance_mm", "head_body_clearance_mm", "calibration",
  "audio", "audio_devices", "camera_index", "camera"];
const DEV_LABELS = { firmware: "Firmware", firmware_version: "Firmware", loop_hz: "Control loop", loop_rate: "Control loop", loop_rate_hz: "Control loop",
  loop_jitter_ms: "Loop jitter", jitter_ms: "Loop jitter", jitter: "Loop jitter", power_probe: "Power probe", power_ratio: "Power probe ratio",
  power_probe_ratio: "Power probe ratio", power_probe_at: "Power probed", clearance_mm: "Head–body clearance", head_body_clearance_mm: "Head–body clearance",
  calibration: "Calibration", audio: "Audio", audio_devices: "Audio", camera_index: "Camera index", camera: "Camera" };
const humanKey = (k) => DEV_LABELS[k] || k.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
function devValue(k, v) {
  if (v === null || v === undefined || v === "") return "–";
  if (typeof v === "number") {
    if (/(^|_)at$|time$/.test(k) && v > 1e9) return `${new Date(v * 1000).toLocaleTimeString()} (${ago(v)})`;
    const n = Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : String(Number(v.toFixed(3)));
    return /hz|rate/.test(k) ? `${n} Hz` : /_ms$|jitter/.test(k) ? `${n} ms` : /_mm$/.test(k) ? `${n} mm` : n;
  }
  if (typeof v === "boolean") return v ? "yes" : "no";
  if (Array.isArray(v)) return v.map((x) => (typeof x === "object" ? JSON.stringify(x) : String(x))).join(", ");
  if (typeof v === "object") return Object.entries(v).map(([a, b]) => `${a.replace(/_/g, " ")}: ${devValue(a, b)}`).join(" · ");
  return String(v);
}
function renderDev(d) {
  const keys = Object.keys(d).filter((k) => !/^(log|logs|log_lines)$/.test(k));
  keys.sort((a, b) => ((DEV_ORDER.indexOf(a) + 1 || 99) - (DEV_ORDER.indexOf(b) + 1 || 99)));
  $("dev-info").innerHTML = keys.map((k) => `<dt>${esc(humanKey(k))}</dt><dd>${esc(devValue(k, d[k]))}</dd>`).join("");
  let log = d.logs ?? d.log ?? d.log_lines ?? [];
  if (typeof log === "string") log = log.split("\n");
  const box = $("dev-log"), atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 4;
  box.textContent = log.slice(-20).map((l) => (typeof l === "string" ? l : JSON.stringify(l))).join("\n") || "No log lines yet.";
  if (atEnd) box.scrollTop = box.scrollHeight;
  $("dev-info-col").hidden = false;
}
async function pollDev() {
  clearTimeout(devTimer);
  if (!devMode) return;
  if (Date.now() >= devMissingUntil && !document.hidden) {
    try { renderDev(await get("/api/dev")); }
    catch (e) {
      $("dev-info-col").hidden = true;
      if (e.status === 404 || e.status === 405) devMissingUntil = Date.now() + 30000;  // not in this app yet: ask again later
    }
  }
  devTimer = setTimeout(pollDev, 2000);
}

// ---------------------------------------------------------------- status poll (~1 s)
function applyStatus(s) {
  status = s; online = true;
  const r = s.running !== undefined ? s.running : (s.busy ? (s.behaviour || "moving") : null);
  if (r !== running) { running = r; busy = !!r; paintRunning(); }
  renderTop(); renderBanner();
  $("brand-sub").textContent = s.simulated ? "Simulated robot" : "Reachy Mini";
  if (s.talking !== undefined && s.talking !== talking) { setTalking(s.talking); if (s.talking) { openTalkEvents(); talkState(TALK_STATE.listening, true); } }
  if (!busy) showPose(s.pose);
  if (devMode) renderDevStatus(s);
}
async function poll() {
  try { applyStatus(await get("/api/status")); }
  catch (e) { online = false; renderTop(); renderBanner(); }
  setTimeout(poll, 1000);
}

// ---------------------------------------------------------------- AI mode settings (Settings > AI mode)
const KEY_STEP = 4;
const BUDGETS = [0.5, 1, 2, 5, 10];
const money = (v) => { const n = Number(v) || 0; return n >= 10 || Number.isInteger(n) ? `$${n.toFixed(n % 1 ? 2 : 0)}` : `$${n.toFixed(2)}`; };
let aiPick = { reply: "smart", budget: 2, provider: "anthropic" };

function pickRadio(group, v) {
  for (const b of $(group).querySelectorAll("[role=radio]")) b.setAttribute("aria-checked", String(b.dataset.v === String(v)));
}
function fillAiSettings(s) {
  const wake = Array.isArray(s.wake_on) ? s.wake_on : typeof s.wake_on === "string" ? s.wake_on.split(/[_,\s]*or[_,\s]*|,/) : ["name"];
  $("wz-wake-name").checked = wake.includes("name");
  $("wz-wake-face").checked = wake.includes("face");
  $("wz-wake-motion").checked = wake.includes("motion_voice") || wake.includes("motion");
  aiPick.reply = ["smart", "name_only", "chatty"].includes(s.reply_mode) ? s.reply_mode : "smart";
  pickRadio("wz-reply", aiPick.reply);
  const mins = Number(s.sleep_after_min) || 15, sel = $("wz-sleep-after");
  if (![...sel.options].some((o) => Number(o.value) === mins)) sel.add(new Option(`${mins} minutes`, String(mins)));
  sel.value = String(mins);
  const b0 = Number(s.ai_daily_budget_usd);
  aiPick.budget = Number.isFinite(b0) && b0 >= 0 && b0 <= 100 ? b0 : 2;
  $("wz-budget").innerHTML = BUDGETS.map((v) => `<button type="button" role="radio" data-v="${v}" aria-checked="${v === aiPick.budget}">${money(v)}</button>`).join("");
  $("wz-budget-amount").value = aiPick.budget.toFixed(2);
  budgetCheck();
  aiPick.provider = "anthropic";  // OpenAI arrives later
  pickRadio("wz-provider", aiPick.provider);
  const model = s.model || "claude-haiku-5-5", msel = $("wz-model");
  if (model && ![...msel.options].some((o) => o.value === model)) msel.add(new Option(model, model));
  msel.value = model;
  $("wz-stt-model").value = s.stt_model === "fast" ? "fast" : "accurate";
}
// the daily budget: quick-pick buttons, or any amount typed (0-100, saved to cents)
function budgetCheck() {
  const el = $("wz-budget-amount"), raw = el.value.trim(), v = Number(raw);
  const ok = raw !== "" && Number.isFinite(v) && v >= 0 && v <= 100;
  el.setAttribute("aria-invalid", String(!ok));
  $("wz-budget-err").hidden = ok;
  if (ok) aiPick.budget = Math.round(v * 100) / 100;
  pickRadio("wz-budget", ok ? String(aiPick.budget) : "");  // a button stays lit only if the amount is its own
  return ok;
}
$("wz-budget-amount").addEventListener("input", budgetCheck);
$("wz-budget-amount").addEventListener("change", () => { if (budgetCheck()) $("wz-budget-amount").value = aiPick.budget.toFixed(2); });
function readAiSettings() {
  const wake = [];
  if ($("wz-wake-name").checked) wake.push("name");
  if ($("wz-wake-face").checked) wake.push("face");
  if ($("wz-wake-motion").checked) wake.push("motion_voice");
  return { reply_mode: aiPick.reply, wake_on: wake, sleep_after_min: Number($("wz-sleep-after").value),
    ai_daily_budget_usd: aiPick.budget, provider: aiPick.provider, model: $("wz-model").value,
    stt_model: $("wz-stt-model").value };
}
for (const [group, key] of [["wz-reply", "reply"], ["wz-budget", "budget"], ["wz-provider", "provider"]]) {
  $(group).addEventListener("click", (ev) => {
    const b = ev.target.closest("[role=radio]"); if (!b || b.disabled) return;
    aiPick[key] = key === "budget" ? Number(b.dataset.v) : b.dataset.v;
    pickRadio(group, b.dataset.v);
    if (key === "budget") { $("wz-budget-amount").value = Number(b.dataset.v).toFixed(2); budgetCheck(); }
  });
}
for (const id of ["wz-wake-name", "wz-wake-face", "wz-wake-motion"]) {
  $(id).addEventListener("change", () => {
    if (!$("wz-wake-name").checked && !$("wz-wake-face").checked && !$("wz-wake-motion").checked) {
      $(id).checked = true; toast("Keep at least one way to wake up, or it sleeps until you press Wake.");
    }
  });
}
function nameHint() {
  const n = $("wz-name").value.trim() || "Reachy";
  $("wz-name-hint").textContent = `Pick a distinctive name: I wake up when you say “Hey ${n}”.`;
}
$("wz-name").addEventListener("input", nameHint);

// ---------------------------------------------------------------- teach me my name
// Records the owner saying the name 3 times; the robot keeps how its speech-to-text wrote it
// ("Cutu" -> "cute too", "Q2") as aliases it also wakes up to. Backend: /api/name/learn/*.
let teach = { ws: null, running: false };
const teachName = () => $("wz-name").value.trim() || robotName();
function teachOpen() {
  $(wz.mode === "settings" ? "teach-slot-ai" : "teach-slot-name").appendChild($("teach"));
  $("teach-optional").hidden = wz.mode === "settings";
  if (!teach.running) teachIdle();
  teachAliases();
}
function teachLight(cls) { $("teach-light").className = `teach-light${cls ? " " + cls : ""}`; }
function teachMsg(text, live) { $("teach-msg").textContent = text; $("teach").classList.toggle("live", !!live); }
function teachIdle(msg) {
  teach.running = false;
  teachLight("");
  teachMsg(msg || `Say my name 3 times so I learn how “${teachName()}” sounds in your voice.`);
  const b = $("teach-btn"); b.disabled = false; b.textContent = $("teach-heard").children.length ? "Teach me again" : "Teach me my name";
}
function teachAliases() {
  const el = $("teach-aliases");
  const same = settings && String(settings.name || "").toLowerCase() === teachName().toLowerCase();
  const a = (same && settings.name_aliases) || [];
  el.hidden = !a.length;
  el.innerHTML = a.length ? `I also wake up to ${a.map((x) => `<b>“${esc(x)}”</b>`).join(", ")}.<button type="button" class="link-btn" id="teach-forget">Forget these</button>` : "";
}
function teachHeard(m) {
  const ol = $("teach-heard"); ol.hidden = false;
  const li = document.createElement("li");
  if (m.kept) li.className = "kept";
  li.innerHTML = m.text ? `<span>${m.attempt}. Heard <q>${esc(m.text)}</q></span><small>${esc(m.note || "")}</small>`
    : `<span>${m.attempt}.</span><small>${esc(m.note || "I didn't hear anything.")}</small>`;
  ol.appendChild(li);
}
function teachClose() { const ws = teach.ws; teach.ws = null; if (ws) try { ws.close(); } catch (e) { /* gone */ } }
async function teachStart() {
  if (teach.running) return;
  const name = teachName();
  $("teach-heard").innerHTML = ""; $("teach-heard").hidden = true;
  const b = $("teach-btn"); b.disabled = true;
  teachLight("wait"); teachMsg("Getting ready…");
  try {
    await new Promise((resolve, reject) => {
      let ws; try { ws = new WebSocket(wsUrl("/api/name/learn/events")); } catch (e) { reject(e); return; }
      teach.ws = ws;
      ws.onopen = () => resolve();
      ws.onerror = () => reject(new Error("no events"));
      ws.onmessage = (ev) => { let m; try { m = JSON.parse(ev.data); } catch (e) { return; } if (teach.ws === ws) onTeach(m); };
      ws.onclose = () => { if (teach.ws === ws) { teach.ws = null; if (teach.running) teachIdle("Lost the connection. Try again."); } };
    });
    teach.running = true;
    await post("/api/name/learn/start", { name });
    b.disabled = false; b.textContent = "Stop";
  } catch (e) {
    teachClose();
    const code = e && e.data && (e.data.code || (e.data.detail && e.data.detail.code));
    teachIdle(e.status === 404 || e.status === 405 ? "Name learning arrives with the next app update."
      : code === "talk_running" ? "Stop talking in Manual mode first, then try again."
      : code === "busy" ? "I'm already learning. Give me a moment." : humanError(e, "Learning my name"));
  }
}
async function teachStop() {
  teachClose();
  try { await post("/api/name/learn/stop"); } catch (e) { /* it stops on its own */ }
  teachIdle("Stopped. Nothing was saved.");
}
function onTeach(m) {
  if (m.type !== "name_learn") return;
  switch (m.step) {
    case "start": case "wait": teachLight("wait"); teachMsg("Getting ready… a moment of quiet, please."); break;
    case "listen": teachLight("go"); teachMsg(`Now say “${m.say}” (${m.attempt} of ${m.total})`, true); break;
    case "speech": teachLight("go speech"); teachMsg("Listening…", true); break;
    case "transcribing": teachLight("busy"); teachMsg("Got it…"); break;
    case "heard": case "missed": teachLight(""); teachHeard(m); teachMsg("Wait for the green light."); break;
    case "done": {
      teachClose(); teach.running = false;
      const added = m.added || [];
      if (m.saved) {
        settings = { ...(settings || {}), name_aliases: m.aliases || [], name: teachName() };
        applySettings();
      }
      const heard = [...$("teach-heard").children].length;
      teachIdle(added.length ? `Learned. I'll also wake up when I hear ${added.map((a) => `“${a}”`).join(" or ")}.`
        : heard ? "Nothing new to learn: I understood you, or it didn't sound like my name. Try again closer to me." : "I didn't hear you. Try again closer to me.");
      teachLight(added.length ? "ok" : "");
      teachAliases();
      break;
    }
    case "stopped": teachClose(); teachIdle("Stopped. Nothing was saved."); break;
    case "error":
      teachClose();
      teachIdle(m.code === "no_mic" ? "I can't hear: the microphone isn't available."
        : m.code === "no_stt" ? "Speech-to-text isn't available on this computer." : "Something went wrong. Try again.");
      break;
  }
}
$("teach-btn").addEventListener("click", () => (teach.running ? teachStop() : teachStart()));
$("teach-aliases").addEventListener("click", async (ev) => {
  if (!ev.target.closest("#teach-forget")) return;
  try {
    const saved = await put("/api/settings", { name_aliases: [] });
    settings = { ...(settings || {}), ...(saved && typeof saved === "object" ? saved : { name_aliases: [] }) };
    teachAliases(); toast("Forgotten.");
  } catch (e) { toast(humanError(e, "Forgetting")); }
});
$("wz-name").addEventListener("input", () => { if (!teach.running) { teachIdle(); teachAliases(); } });
$("wizard").addEventListener("close", () => { if (teach.running) teachStop(); });

// ---------------------------------------------------------------- mode switch (Manual / AI mode)
let mode = "manual";
try { if (localStorage.getItem("reachy.mode") === "ai") mode = "ai"; } catch (e) { /* stays manual */ }
if (params.get("mode") === "ai" || params.get("mode") === "manual") mode = params.get("mode");
let manualCamWasOn = false;

function setMode(m, quiet) {
  mode = m === "ai" ? "ai" : "manual";
  try { localStorage.setItem("reachy.mode", mode); } catch (e) { /* not remembered */ }
  for (const b of $("modes").querySelectorAll(".mode")) {
    const on = b.dataset.mode === mode;
    b.classList.toggle("active", on);
    if (on) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  }
  $("manual-view").hidden = mode !== "manual";
  $("ai-view").hidden = mode !== "ai";
  // one camera stream at a time: pause Manual's while AI mode is on screen
  if (mode === "ai") { manualCamWasOn = $("camera-toggle").checked && !!camImg; if (manualCamWasOn) cameraOff(true); }
  else if (manualCamWasOn && $("camera-toggle").checked) { manualCamWasOn = false; cameraOn(); }
  renderAi(); syncAiCam(); wantEvents();
  if (mode === "ai") pollAi();
  if (!quiet) window.scrollTo({ top: 0, behavior: "smooth" });
}
$("modes").addEventListener("click", (ev) => {
  const b = ev.target.closest(".mode"); if (!b || b.disabled || b.dataset.mode === mode) return;
  setMode(b.dataset.mode);
});

// ---------------------------------------------------------------- AI mode: state
let ai = null;               // last GET /api/ai/state
let aiMissing = false;       // the app has no AI mode yet (404)
let aiMissingUntil = 0, aiTimer = null, aiBusyBtn = false;
let aiThinking = 0, aiHearing = 0;   // short-lived flags from events (timestamps)
let aiNoKeyShown = false;
const aiOn = () => !!(ai && ai.running);
const reflexOnly = () => $("ai-reflex").checked;
try { $("ai-reflex").checked = localStorage.getItem("reachy.reflex") === "1"; } catch (e) { /* default off */ }

const PHASES = {
  off: { title: "Ready when you are", icon: "power", mood: "plain", tilt: 0 },
  asleep: { title: "Asleep", icon: "moon", mood: "sleepy", tilt: 4 },
  watching: { title: "Watching the room", icon: "eye", mood: "curious", tilt: -4 },
  following: { title: "Following someone", icon: "people", mood: "plain", tilt: 6 },
  listening: { title: "Listening…", icon: "ear", mood: "curious", tilt: 8 },
  thinking: { title: "Thinking…", icon: "spark", mood: "curious", tilt: -8 },
  talking: { title: "Talking", icon: "speak", mood: "happy", tilt: 0 },
};
function aiPhase(s = ai) {
  if (!s || !s.running) return "off";
  const now = Date.now();
  if (s.speaking) return "talking";
  if (s.brain !== false && now - aiThinking < 10000) return "thinking";
  if (s.presence === "asleep") return "asleep";
  if (s.listening || now - aiHearing < 8000) return "listening";
  if ((s.following !== null && s.following !== undefined) || s.presence === "engaged") return "following";
  if (s.presence === "conversing") return "listening";
  return "watching";
}
const wakeList = () => {
  const w = settings && settings.wake_on;
  return Array.isArray(w) ? w : ["name"];
};
function aiLead(phase, s) {
  const n = robotName(), people = (s && s.people) || [], k = people.length;
  const seen = k === 1 ? "1 person in view" : k ? `${k} people in view` : "";
  const brainless = s && s.brain === false;
  switch (phase) {
    case "off":
      if (aiMissing) return "AI mode is almost here. It arrives with the next app update.";
      return reflexOnly()
        ? `Press Start and ${n} wakes up, looks around and follows people by itself, without AI.`
        : `Press Start and ${n} looks after the room by itself: it wakes up when called, follows people and chats.`;
    case "asleep": {
      const w = wakeList(), ways = [];
      if (w.includes("name")) ways.push(`you say “Hey ${n}”`);
      if (w.includes("face")) ways.push("it sees someone");
      if (w.includes("motion_voice")) ways.push("it hears voices and sees movement");
      return ways.length ? `Resting quietly. It wakes up when ${ways.join(" or ")}.` : "Resting quietly. Press Wake to wake it up.";
    }
    case "watching": return brainless ? "Awake and looking around, on reflexes only." : "Awake and looking around for visitors.";
    case "following": return `Keeping its eyes on the person in front of it${seen ? ` (${seen})` : ""}.`;
    case "listening": return "Someone is talking. It's paying attention.";
    case "thinking": return "Working out what to say.";
    case "talking": return "Speaking through its own speaker.";
  }
  return "";
}

let lastFace = "";
function renderAi() {
  if (!$("ai-view")) return;
  if (aiTyping && Date.now() - aiThinking >= 10000) dropTyping();  // it chose to stay quiet
  const s = ai, on = aiOn(), phase = aiPhase(s), P = PHASES[phase];
  const hero = $("ai-hero");
  hero.className = `panel ai-hero ${phase}${on ? " on" : ""}`;
  $("ai-eyebrow-text").textContent = !on ? "AI mode is off" : s.brain === false ? "On · reflexes only" : "AI mode is on";
  $("ai-state-text").textContent = P.title;
  $("ai-state-ico").innerHTML = ICONS[P.icon] || "";
  $("ai-lead").textContent = aiLead(phase, s);
  const fkey = `${phase}`;
  if (fkey !== lastFace) { $("ai-face").innerHTML = face(P.mood, P.tilt); lastFace = fkey; }
  $("ai-face").className = `ai-face ${phase}`;
  // "Say Hey <name>" while awake and not already in a conversation
  const showHint = on && s.brain !== false && wakeList().includes("name")
    && ["watching", "following"].includes(phase) && s.presence !== "conversing";
  $("ai-hint").hidden = !showHint;
  $("ai-hint-text").textContent = `Say “Hey ${robotName()}” to talk to me`;
  // asleep: the last thing it heard, so a missed "Hey <name>" makes sense
  const lh = on && phase === "asleep" && s.last_heard && s.last_heard.text ? s.last_heard : null;
  $("ai-heard").hidden = !lh;
  if (lh) {
    $("ai-heard-text").textContent = `Heard: “${lh.text}”${lh.matched ? " (my name!)" : ""}`;
    $("ai-heard").classList.toggle("match", !!lh.matched);
    $("ai-heard").title = `How close to my name: ${Math.round((lh.score || 0) * 100)}%`;
  }
  const btn = $("ai-start");
  btn.classList.toggle("primary", !on); btn.classList.toggle("danger", on);
  btn.innerHTML = `${icon(on ? "stop" : "play")}<span>${on ? "Stop" : "Start"}</span>`;
  btn.setAttribute("aria-label", on ? "Stop AI mode" : "Start AI mode");
  btn.disabled = aiBusyBtn;
  $("ai-reflex").disabled = on;
  $("ai-reflex").closest(".ai-reflex").classList.toggle("locked", on);
  if (on) $("ai-reflex").checked = s.brain === false;
  // no key: offer Settings, or reflexes only
  const noKey = settings && settings.api_key_set === false;
  $("ai-nokey").hidden = !(aiNoKeyShown || (noKey && !on && !reflexOnly()));
  $("ai-nokey-title").textContent = "Add an Anthropic key in Settings";
  $("mode-live").hidden = !on;
  $("ai-empty").textContent = on && s.brain === false
    ? "Reflexes only: it looks and follows but doesn't chat. Turn Reflexes off to have conversations."
    : "What people say and how your robot answers shows up here, with the moves it makes.";
  $("ai-cam-title-text").textContent = "What I see";
  renderToday(); renderPeople(); syncAiCam();
}

function renderToday() {
  const s = ai || {}, turns = Number(s.turns_today) || 0, cost = Number(s.cost_today) || 0;
  const b0 = Number(settings && settings.ai_daily_budget_usd), budget = Number.isFinite(b0) && b0 >= 0 ? b0 : 2;
  $("ai-turns").textContent = String(turns);
  $("ai-turns").nextElementSibling.textContent = turns === 1 ? "reply" : "replies";
  $("ai-cost").textContent = cost > 0 && cost < 0.01 ? "<$0.01" : `$${cost.toFixed(2)}`;
  $("ai-budget-of").textContent = `of ${money(budget)} today`;
  const frac = budget > 0 ? Math.min(1, cost / budget) : 1;
  $("ai-budget-bar").style.width = `${Math.round(frac * 100)}%`;
  $("ai-budget-bar").parentElement.classList.toggle("high", frac >= 0.8);
  const note = $("ai-today-note");
  note.classList.toggle("warn", frac >= 1);
  note.textContent = frac >= 1 ? "Today's AI budget is used up. It stops chatting until tomorrow; reflexes keep going."
    : frac >= 0.8 ? "Nearly at today's AI budget. You can raise it in Settings."
    : "The AI only costs money while it's chatting. Reflexes are free.";
}

// ---------------------------------------------------------------- AI mode: camera with people overlay
let aiImg = null;
function aiCamMsg(t) { $("ai-cam-msg").textContent = t; }
function syncAiCam() {
  const want = mode === "ai" && aiOn() && $("ai-cam-toggle").checked && ai.camera !== false && !document.hidden;
  const box = $("ai-cam");
  if (!want) {
    if (aiImg) { aiImg.removeAttribute("src"); aiImg.remove(); aiImg = null; }
    box.classList.remove("live");
    box.querySelector(".live-tag")?.remove();
    aiCamMsg(!aiOn() ? "The view turns on with AI mode."
      : !$("ai-cam-toggle").checked ? "The view is hidden. The robot still sees."
      : ai.camera === false ? "The camera is resting to save power." : "");
    return;
  }
  if (aiImg) return;
  if (status && status.devices && status.devices.camera === false) { aiCamMsg("No camera found. Check that the robot's USB cable is plugged in."); return; }
  aiCamMsg("Starting the camera…");
  const img = document.createElement("img");
  img.alt = "Live view from the robot's camera";
  const tag = document.createElement("span"); tag.className = "live-tag"; tag.textContent = "LIVE";
  img.addEventListener("load", () => { box.classList.add("live"); renderPeople(); }, { once: true });
  img.addEventListener("error", () => {
    if (aiImg !== img) return;
    img.remove(); aiImg = null; box.classList.remove("live"); tag.remove();
    aiCamMsg("The camera isn't available right now. It tries again in a moment.");
    setTimeout(syncAiCam, 8000);
  });
  img.src = `/api/camera.mjpg?t=${Date.now()}`;
  box.prepend(img); box.append(tag); aiImg = img;
}
$("ai-cam-toggle").addEventListener("change", syncAiCam);
document.addEventListener("visibilitychange", () => { syncAiCam(); if (!document.hidden) pollAi(); });

// Where a person sits in the upright frame (0..1). Prefer a box from the app; else from the angles
// (pinhole, 92 deg diagonal lens, yaw + = left, pitch + = down: the same model as reachy.vision).
function personRect(p, iw, ih) {
  const b = p.box || p.bbox;
  if (Array.isArray(b) && b.length === 4) {
    const big = b.some((v) => v > 1.5);
    return big ? { x: b[0] / iw, y: b[1] / ih, w: b[2] / iw, h: b[3] / ih } : { x: b[0], y: b[1], w: b[2], h: b[3] };
  }
  if (typeof p.yaw !== "number") return null;
  const f = Math.hypot(iw, ih) / 2 / Math.tan((46 * Math.PI) / 180);
  const u = iw / 2 - f * Math.tan((p.yaw * Math.PI) / 180);
  const v = ih / 2 + f * Math.tan(((p.pitch || 0) * Math.PI) / 180);
  const w = Math.max(0.06, Math.min(0.6, Number(p.size) || 0.15)) * iw, h = w * 1.2;
  return { x: (u - w / 2) / iw, y: (v - h / 2) / ih, w: w / iw, h: h / ih };
}
function renderPeople() {
  const people = (aiOn() && ai.people) || [], k = people.length;
  const count = $("ai-count");
  count.hidden = !aiOn() || ai.camera === false;
  count.innerHTML = `${icon("people")}${k === 0 ? "Nobody in view" : k === 1 ? "1 person" : `${k} people`}`;
  const layer = $("ai-boxes"), box = $("ai-cam");
  if (!aiImg || !box.classList.contains("live")) { layer.innerHTML = ""; return; }
  const iw = aiImg.naturalWidth || 1080, ih = aiImg.naturalHeight || 1920;
  const W = box.clientWidth, H = box.clientHeight, sc = Math.max(W / iw, H / ih);
  const ox = (W - iw * sc) / 2, oy = (H - ih * sc) / 2;
  const seen = new Set();
  for (const p of people) {
    const r = personRect(p, iw, ih); if (!r) continue;
    const id = `pb-${p.id ?? people.indexOf(p)}`; seen.add(id);
    let el = layer.querySelector(`#${CSS.escape(id)}`);
    if (!el) { el = document.createElement("div"); el.className = "ai-box"; el.id = id; el.innerHTML = "<span></span>"; layer.appendChild(el); }
    const on = ai.following !== null && ai.following !== undefined && String(ai.following) === String(p.id);
    el.classList.toggle("on", on);
    el.querySelector("span").textContent = on ? "Following" : "";
    el.querySelector("span").hidden = !on;
    Object.assign(el.style, { left: `${ox + r.x * iw * sc}px`, top: `${oy + r.y * ih * sc}px`, width: `${r.w * iw * sc}px`, height: `${r.h * ih * sc}px` });
  }
  for (const el of [...layer.children]) if (!seen.has(el.id)) el.remove();
}
if (window.ResizeObserver) new ResizeObserver(() => renderPeople()).observe($("ai-cam"));
else window.addEventListener("resize", () => { if (mode === "ai") renderPeople(); });

// ---------------------------------------------------------------- AI mode: start / stop
function aiErrCode(e) { return e && e.data && (e.data.code || (e.data.detail && (e.data.detail.code || e.data.detail))); }
async function aiStart(reflex = reflexOnly()) {
  if (!reflex && settings && settings.api_key_set === false) { aiNoKeyShown = true; renderAi(); $("ai-nokey").scrollIntoView({ block: "nearest", behavior: "smooth" }); return; }
  aiBusyBtn = true; renderAi();
  try {
    await post(`/api/ai/start${reflex ? "?brain=false" : ""}`);
    aiMissing = false; aiNoKeyShown = false;
    ai = { ...(ai || {}), running: true, brain: !reflex, presence: (ai && ai.presence) || "idle" };
    chatNote(reflex ? "AI mode started, reflexes only." : "AI mode started.", "spark");
    toast(reflex ? `${robotName()} is on reflexes: looking, following, no AI.` : `${robotName()} is on its own now.`);
  } catch (e) {
    const code = aiErrCode(e);
    if (code === "no_key" || /no_key|api key/i.test(e.message)) { aiNoKeyShown = true; if (settings) settings.api_key_set = false; }
    else if (e.status === 404 || e.status === 405) { aiMissing = true; toast("AI mode isn't available yet. It arrives with the next app update.", 3600); }
    else if (e.status === 409) toast(`${robotName()} is busy right now. Press Stop, or wait a moment, then try again.`);
    else toast(humanError(e, "AI mode"));
  } finally { aiBusyBtn = false; renderAi(); wantEvents(); pollAi(); }
}
async function aiStop(quiet) {
  aiBusyBtn = true; renderAi();
  try {
    await post("/api/ai/stop");
    if (ai) ai = { ...ai, running: false, speaking: false, listening: false };
    aiThinking = 0; aiHearing = 0; dropTyping();
    chatNote("AI mode stopped.", "power");
    if (!quiet) toast(`AI mode is off. ${robotName()} is back in your hands.`);
  } catch (e) {
    if (!quiet) toast(e.status === 404 || e.status === 405 ? "AI mode isn't available yet. It arrives with the next app update." : humanError(e, "Stopping AI mode"));
  } finally { aiBusyBtn = false; renderAi(); wantEvents(); }
}
$("ai-start").addEventListener("click", () => (aiOn() ? aiStop() : aiStart()));
$("ai-reflex").addEventListener("change", () => {
  try { localStorage.setItem("reachy.reflex", reflexOnly() ? "1" : "0"); } catch (e) { /* not remembered */ }
  if (reflexOnly()) aiNoKeyShown = false;
  renderAi();
});
$("ai-nokey-open").addEventListener("click", () => openWizard("settings", KEY_STEP));
$("ai-nokey-reflex").addEventListener("click", () => { $("ai-reflex").checked = true; $("ai-reflex").dispatchEvent(new Event("change")); aiStart(true); });

async function pollAi() {
  clearTimeout(aiTimer);
  const fast = mode === "ai" || aiOn();
  if (!document.hidden && Date.now() >= aiMissingUntil && online !== false) {
    try {
      const s = await get("/api/ai/state");
      const was = aiOn();
      ai = s; aiMissing = false;
      if (!was && aiOn()) wantEvents();
      renderAi(); wantEvents();
    } catch (e) {
      if (e.status === 404 || e.status === 405) { aiMissing = true; ai = null; aiMissingUntil = Date.now() + 15000; renderAi(); }
    }
  }
  aiTimer = setTimeout(pollAi, fast ? 1000 : 5000);
}

// ---------------------------------------------------------------- AI mode: live events + transcript
let aiNameTimer = null;
let aiWs = null, aiWsOpened = false, aiWsRetry = null, aiActionRow = null, aiLastStamp = 0, aiTyping = null;
function wantEvents() {
  const want = aiOn() || mode === "ai";
  if (want && !aiWs && !aiWsRetry && !aiMissing) openAiEvents();
  if (!want && aiWs) { const ws = aiWs; aiWs = null; ws.close(); }
}
function openAiEvents() {
  let ws; try { ws = new WebSocket(wsUrl("/api/ai/events")); } catch (e) { return; }
  aiWs = ws; aiWsOpened = false;
  ws.onopen = () => { aiWsOpened = true; };
  ws.onmessage = (ev) => { let m; try { m = JSON.parse(ev.data); } catch (e) { return; } onAiEvent(m); };
  ws.onclose = () => {
    if (aiWs !== ws) return;
    aiWs = null;
    // not there yet, or dropped: try again calmly
    aiWsRetry = setTimeout(() => { aiWsRetry = null; wantEvents(); }, aiWsOpened ? 2000 : 10000);
  };
}
function chatScroll() { const c = $("ai-chat"); c.scrollTop = c.scrollHeight; fadeChat(); }
function fadeChat() { const c = $("ai-chat"); c.classList.toggle("scrolled", c.scrollTop > 4); }
$("ai-chat").addEventListener("scroll", fadeChat, { passive: true });
function chatTrim() { const c = $("ai-chat"); while (c.children.length > 120) c.firstElementChild.remove(); }
function chatStamp() {
  const now = Date.now();
  if (now - aiLastStamp < 5 * 60 * 1000) return;
  aiLastStamp = now;
  const t = document.createElement("div"); t.className = "stamp";
  t.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  $("ai-chat").appendChild(t);
}
function chatShown() { $("ai-empty").hidden = $("ai-chat").children.length > 0; $("ai-clear").hidden = !$("ai-chat").children.length; }
function dropTyping() { if (aiTyping) { aiTyping.remove(); aiTyping = null; chatShown(); } }
function chatBubble(kind, text, turn) {
  text = String(text || "").trim(); if (!text) return;
  // the brain speaks sentence by sentence: sentences of the same turn join one bubble
  const last = $("ai-chat").lastElementChild;
  if (kind === "reply" && turn != null && last && last.classList.contains("reply") && last.dataset.turn === String(turn)) {
    last.appendChild(document.createTextNode(" " + text)); chatScroll(); return;
  }
  dropTyping(); chatStamp();
  const b = document.createElement("div"); b.className = `bubble ${kind}`;
  if (turn != null) b.dataset.turn = String(turn);
  b.innerHTML = `<span class="who">${kind === "reply" ? esc(robotName()) : "Someone"}</span>`;
  b.appendChild(document.createTextNode(text));
  $("ai-chat").appendChild(b); chatTrim(); chatShown(); chatScroll();
}
function chatNote(text, ico, warn) {
  const chat = $("ai-chat"), last = chat.lastElementChild;
  if (last && last.classList.contains("event") && last.dataset.text === text) return;  // no repeats in a row
  chatStamp();
  const n = document.createElement("div"); n.className = `event${warn ? " warn" : ""}`; n.dataset.text = text;
  n.innerHTML = `${ico ? icon(ico) : ""}<span>${esc(text)}</span>`;
  chat.appendChild(n); chatTrim(); chatShown(); chatScroll();
}
function chatTyping() {
  if (aiTyping) return;
  aiTyping = document.createElement("div"); aiTyping.className = "bubble reply typing"; aiTyping.setAttribute("aria-label", "Thinking");
  aiTyping.innerHTML = "<i></i><i></i><i></i>";
  $("ai-chat").appendChild(aiTyping); chatShown(); chatScroll();
}
const BEHAVIOUR_WORDS = { nod: "Nod", shake: "Shake", tilt: "Tilt", look_around: "Look around", antennas_happy: "Happy antennas",
  antennas_sad: "Sad antennas", breathe: "Breathe", dance: "Little dance", wake_up: "Wake up", goto_sleep: "Sleep" };
function actionChip(m) {
  const a = m.args || {}, name = m.name || m.action || "";
  let label = "", kind = "other";
  if (name === "play_emotion") { label = titleOf(String(a.name || a.emotion || "")); kind = "emotion"; }
  else if (name === "play_dance") { label = titleOf(String(a.name || a.dance || "")); kind = "dance"; }
  else if (name === "do") { const b = String(a.behaviour || a.behavior || a.name || ""); label = BEHAVIOUR_WORDS[b] || titleOf(b); kind = "emotion"; }
  else if (name === "look_at_scene") label = "Took a look";
  else if (name === "go_to_sleep") label = "Went to sleep";
  else if (name === "stay_awake") label = "Staying awake";
  else if (name === "play_move") { const n = String(a.name || ""); label = titleOf(n); kind = moodOf(n) === "plain" && /danc|groov|step|jump|wiggl/.test(n) ? "dance" : "emotion"; }
  else return;  // looks, following, camera and listening switches are too small to list
  if (!label) return;
  const chat = $("ai-chat");
  if (!aiActionRow || aiActionRow !== chat.lastElementChild) {
    aiActionRow = document.createElement("div"); aiActionRow.className = "actions"; chat.appendChild(aiActionRow);
  }
  const c = document.createElement("span"); c.className = `action-chip ${kind}`; c.textContent = label;
  aiActionRow.appendChild(c); chatTrim(); chatShown(); chatScroll();
}
function onAiEvent(m) {
  const t = m.type;
  if (!ai) ai = { running: true };
  switch (t) {
    case "heard": clearTimeout(aiNameTimer); chatBubble("heard", m.text); aiHearing = 0; break;
    case "name_called": {
      // usually a "heard" with the same words follows; show these only if it doesn't
      aiHearing = Date.now(); clearTimeout(aiNameTimer);
      const words = m.text || m.after;
      if (words) aiNameTimer = setTimeout(() => chatBubble("heard", words), 1500);
      break;
    }
    case "reply": aiThinking = 0; chatBubble("reply", m.text, m.turn); break;
    case "action": actionChip(m); break;
    case "thinking": aiThinking = Date.now(); if (ai.brain !== false) chatTyping(); break;
    case "speech_start": aiHearing = Date.now(); break;
    case "speech_end": aiHearing = Date.now() - 6000; break;
    case "wake_heard": ai.last_heard = { text: m.text, score: m.score, matched: !!m.matched, t: m.t }; break;
    case "presence": {
      const before = ai.presence; ai.presence = m.state;
      if (m.state === "asleep" && before && before !== "asleep") chatNote("Fell asleep.", "moon");
      else if (before === "asleep" && m.state !== "asleep") chatNote("Woke up.", "sun");
      break;
    }
    case "person_appeared": chatNote("Someone came by.", "people"); break;
    case "people": ai.people = m.people || m.list || []; break;
    case "speaking": ai.speaking = !!(m.on ?? m.speaking ?? true); if (ai.speaking) { aiThinking = 0; dropTyping(); } break;
    case "state": if (m.state && typeof m.state === "object") ai = { ...ai, ...m.state }; break;
    case "error":
      dropTyping(); aiThinking = 0;
      if (m.code === "no_key") { aiNoKeyShown = true; chatNote("It needs an Anthropic key to chat. Add one in Settings.", "key", true); }
      else if (m.code === "budget") chatNote("Today's AI budget is used up. It stops chatting until tomorrow.", "sun", true);
      else chatNote(m.message && m.message.length < 120 && !/Traceback|Error:|Exception/.test(m.message) ? m.message : "Something went wrong with the AI. It keeps trying.", null, true);
      break;
    default: return;
  }
  renderAi();
}
$("ai-clear").addEventListener("click", () => { $("ai-chat").innerHTML = ""; aiActionRow = null; aiTyping = null; aiLastStamp = 0; chatShown(); });

// ---------------------------------------------------------------- start
async function loadSettings() {
  try { settings = await get("/api/settings"); }
  catch (e) { settings = null; }
  applySettings();
  if ((settings && settings.first_run_done === false) || params.has("setup")) openWizard("setup", Number(params.get("step") || 0));
}

(async function start() {
  paintIcons();
  $("brand-mark").innerHTML = face("plain");
  $("camera-ph").querySelector(".ico").innerHTML = ICONS.camera;
  filterMoves();
  setDevMode(devMode, true);
  setMode(mode, true);
  poll();
  loadSettings();
  for (;;) {
    try { info = await get("/api/info"); break; }
    catch (e) { await new Promise((r) => setTimeout(r, 2000)); }
  }
  buildSliders(info.limits || {});
  $("say-panel").hidden = info.say === false;
  moves.quick = (info.behaviors || []).filter((n) => n !== "wake_up" && n !== "goto_sleep").map((n) => ({
    key: n, name: n, group: "quick", title: titleOf(n), short: QUICK[n] ? QUICK[n][1] : "", mood: QUICK[n] ? QUICK[n][2] : "plain",
  }));
  try {
    const rec = await get("/api/moves");
    for (const g of ["emotions", "dances"]) {
      moves[g] = (rec[g] || []).map((m) => ({ key: `move:${m.name}`, name: m.name, group: g, title: titleOf(m.name),
        short: m.short, description: m.description, duration: m.duration, mood: moodOf(m.name) }));
    }
  } catch (e) { toast("Couldn't load the recorded moves. Quick moves still work."); }
  buildMoves();
  if (params.get("tab")) $("move-tabs").querySelector(`[data-tab="${params.get("tab")}"]`)?.click();

})();
