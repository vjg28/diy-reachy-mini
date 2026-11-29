// Renders banner.html to media/readme/banner.png (2x). Needs puppeteer-core and Chrome:
//   PUP=/path/to/node_modules/puppeteer-core node tools/readme_art/render.cjs
// with the repo served at http://127.0.0.1:8765 (python3 -m http.server 8765).
const p = require(process.env.PUP || "puppeteer-core");
(async () => {
  const b = await p.launch({ executablePath: process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: "new" });
  const pg = await b.newPage();
  await pg.setViewport({ width: 1200, height: 520, deviceScaleFactor: 2 });
  await pg.goto("http://127.0.0.1:8765/tools/readme_art/banner.html", { waitUntil: "networkidle0" });
  await pg.evaluate(() => document.fonts.ready);
  const el = await pg.$(".b");
  await el.screenshot({ path: "media/readme/banner.png", omitBackground: true });
  await b.close();
})();
