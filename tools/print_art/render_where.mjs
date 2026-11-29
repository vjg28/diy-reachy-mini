// Renders one "where it goes" picture per printed part: the robot ghosted, that part in orange.
//   node tools/print_art/render_where.mjs
// Uses site/build/parts3d.html (?shot&sel=<part>) and media/print/robot_parts.glb; writes
// media/print/where/<part>.jpg. puppeteer-core comes from media/film/node_modules.
import { createRequire } from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const require = createRequire(path.join(ROOT, 'media/film/package.json'));
const puppeteer = require('puppeteer-core');
const OUT = path.join(ROOT, 'media/print/where');
const VIEW = '560,260,430&ty=150';
const types = { '.html': 'text/html', '.glb': 'model/gltf-binary', '.jpg': 'image/jpeg' };

const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.statusCode = 404; return res.end(); }
  res.setHeader('content-type', types[path.extname(p)] || 'application/octet-stream');
  fs.createReadStream(p).pipe(res);
}).listen(0);
const url = `http://localhost:${server.address().port}/site/build/parts3d.html`;

const browser = await puppeteer.launch({
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true, args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage();
page.on('pageerror', e => console.error('page error:', e.message));
await page.setViewport({ width: 300, height: 400, deviceScaleFactor: 1 });
fs.mkdirSync(OUT, { recursive: true });
const parts = JSON.parse(fs.readFileSync(path.join(ROOT, 'site/build/parts3d.html'), 'utf8').match(/window\.PARTS = (\[.*?\]);/)[1]);
const only = process.argv.slice(2);
for (const p of parts) {
  if (only.length && !only.includes(p.file)) continue;
  if (p.file === "foot_pad_x4") continue;  // not in the model
  await page.goto(`${url}?shot&view=${VIEW}&sel=${p.file}`);
  await page.waitForFunction('window.ready === true', { timeout: 60000 });
  await new Promise(r => setTimeout(r, 400));
  await page.screenshot({ path: path.join(OUT, `${p.file}.jpg`), type: 'jpeg', quality: 85 });
  console.log(`media/print/where/${p.file}.jpg`);
}
await browser.close();
server.close();
