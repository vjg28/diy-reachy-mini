// Shared behaviour for every page: the top bar, and the values from project.json.
// Usage: <script src="<root>/site/assets/site.js" defer></script>
// Any element with data-var="cost_inr" (or another key of project.json) gets its value.
(function () {
  const me = document.currentScript;
  const root = new URL("../../", me.src);           // repo root (site/assets/ -> /)
  const site = new URL("../", me.src);              // site/
  const NAV = [
    ["Home", "index.html"],
    "|",
    ["Parts", "build/parts.html"],
    ["Print", "build/print.html"],
    ["Electronics", "build/electronics.html"],
    ["Assembly", "build/assembly.html"],
    ["Software", "build/software.html"],
    "|",
    ["How it was made", "story/index.html"],
    ["Simulation", "story/simulation.html"],
    ["Gallery", "story/gallery.html"],
  ];

  // Shared fonts and the bar's styles (pages ported from artifacts may not load them).
  if (!document.querySelector('link[href*="site/assets/site.css"]')) {
    const l = document.createElement("link");
    l.rel = "stylesheet"; l.href = new URL("site.css", me.src).href;
    document.head.appendChild(l);
  }
  if (!document.querySelector('link[href*="fonts.googleapis.com"]')) {
    const f = document.createElement("link");
    f.rel = "stylesheet";
    f.href = "https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@75..100,500..800&family=Public+Sans:ital,wght@0,400;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;600&display=swap";
    document.head.appendChild(f);
  }

  function nav() {
    if (document.body.hasAttribute("data-no-nav") || document.querySelector(".site-nav")) return;
    const here = location.pathname.replace(/\/$/, "/index.html");
    const items = NAV.map((n) => {
      if (n === "|") return '<li class="sep" aria-hidden="true"></li>';
      const href = new URL(n[1], site);
      const cur = here.endsWith(href.pathname) ? ' aria-current="page"' : "";
      return `<li><a class="l" href="${href.href}"${cur}>${n[0]}</a></li>`;
    }).join("");
    const el = document.createElement("nav");
    el.className = "site-nav";
    el.setAttribute("aria-label", "Site");
    el.innerHTML = `<div class="in"><a class="brand" href="${new URL("index.html", site).href}"><i></i><span>Reachy Mini · Off-the-Shelf</span></a><ul>${items}</ul></div>`;
    document.body.prepend(el);
  }

  const up = (v, step) => Math.ceil(v / step) * step;
  function fmt(key, v, p) {
    // Same rule as tools/sync_vars.py: the total is rounded up to ₹100 with a "~".
    if (key === "cost_inr") return "~₹" + up(v, 100).toLocaleString("en-IN");
    if (key === "cost_usd") return "~$" + up(up(p.cost_inr, 100) / p.usd_inr, 1).toLocaleString("en-US");
    if (key.startsWith("cost_inr")) return "₹" + Number(v).toLocaleString("en-IN");
    return String(v);
  }

  async function vars() {
    const els = document.querySelectorAll("[data-var]");
    if (!els.length && !document.querySelector("[data-href]")) return;
    try {
      const p = await (await fetch(new URL("project.json", root))).json();
      els.forEach((e) => { const k = e.dataset.var; if (k in p || k === "cost_usd") e.textContent = fmt(k, p[k], p); });
      document.querySelectorAll("[data-href]").forEach((a) => { const u = p[a.dataset.href]; if (u && !u.includes("OWNER")) a.href = u; });
    } catch (_) { /* keep the text already in the page */ }
  }

  const go = () => { nav(); vars(); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", go); else go();
})();
