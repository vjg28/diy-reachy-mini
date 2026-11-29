// Renders preview JPEGs of the print plates and single parts for the print guide.
//   node tools/print_art/render_stls.mjs
// Writes media/print/plates/<plate name>.jpg (480px, whole 220 mm bed, same camera for all)
// and media/print/parts/<name>.jpg (240px, auto-framed). Uses three.js in headless Chrome;
// puppeteer-core comes from media/film/node_modules.
import { createRequire } from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const require = createRequire(path.join(ROOT, 'media/film/package.json'));
const puppeteer = require('puppeteer-core');

const BED = 220;
const plates = [];
for (const f of fs.readdirSync(path.join(ROOT, '2-print/plates')).sort())
  if (f.endsWith('.stl')) plates.push([`2-print/plates/${f}`, f.replace(/\.stl$/, '')]);
const parts = [];
for (const d of ['ours', 'pollen_modified', 'pollen_original'])
  for (const f of fs.readdirSync(path.join(ROOT, '2-print/parts', d)).sort())
    if (f.endsWith('.stl')) parts.push([`2-print/parts/${d}/${f}`, f.replace(/\.stl$/, '')]);

const PAGE = `<!doctype html><html><body style="margin:0;background:#fff">
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
document.body.appendChild(renderer.domElement);
const loader = new STLLoader();
const EL = 45 * Math.PI / 180, AZ = -35 * Math.PI / 180;
// view direction: from above-front (front = -Y), rotated by azimuth
const dir = new THREE.Vector3(Math.sin(AZ) * Math.cos(EL), -Math.cos(AZ) * Math.cos(EL), Math.sin(EL)).normalize();

window.renderStl = async (url, mode, size, bed) => {
  const geo = loader.parse(await (await fetch(url)).arrayBuffer());
  geo.computeVertexNormals();
  geo.computeBoundingBox();
  const bb = geo.boundingBox;
  renderer.setSize(size, size);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xffffff);
  const mat = new THREE.MeshStandardMaterial({ color: 0x9a9a9a, roughness: 0.75, metalness: 0, flatShading: false });
  const mesh = new THREE.Mesh(geo, mat);
  scene.add(mesh);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x707070, 1.1));
  const key = new THREE.DirectionalLight(0xffffff, 2.6);
  const fill = new THREE.DirectionalLight(0xffffff, 0.5);
  scene.add(key, fill);

  let center = new THREE.Vector3(), half;
  if (mode === 'plate') {
    // bed sits at 0..bed if the plate is laid out in positive coords, else centred on 0
    const c = (bb.min.x > -5 && bb.min.y > -5) ? bed / 2 : 0;
    center = new THREE.Vector3(c, c, 0);
    const g = new THREE.Mesh(new THREE.PlaneGeometry(bed, bed),
      new THREE.MeshBasicMaterial({ color: 0xf0f0f0 }));
    g.position.set(c, c, -0.3);
    scene.add(g);
    const edge = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(bed, bed)),
      new THREE.LineBasicMaterial({ color: 0xb0b0b0 }));
    edge.position.set(c, c, -0.2);
    scene.add(edge);
  }
  // plates: fixed frame for every plate (the bed plus 120 mm of headroom); parts: their own box
  const fit = mode === 'plate'
    ? new THREE.Box3(new THREE.Vector3(center.x - bed / 2, center.y - bed / 2, 0), new THREE.Vector3(center.x + bed / 2, center.y + bed / 2, 120))
    : bb;
  center = fit.getCenter(new THREE.Vector3());
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, -10000, 10000);
  cam.up.set(0, 0, 1);
  cam.position.copy(center).addScaledVector(dir, 1000);
  cam.lookAt(center);
  cam.updateMatrixWorld();
  {
    // fit the projected bounding box corners
    const inv = cam.matrixWorldInverse;
    let cx0 = Infinity, cx1 = -Infinity, cy0 = Infinity, cy1 = -Infinity;
    for (let i = 0; i < 8; i++) {
      const p = new THREE.Vector3(i & 1 ? fit.max.x : fit.min.x, i & 2 ? fit.max.y : fit.min.y, i & 4 ? fit.max.z : fit.min.z).applyMatrix4(inv);
      cx0 = Math.min(cx0, p.x); cx1 = Math.max(cx1, p.x); cy0 = Math.min(cy0, p.y); cy1 = Math.max(cy1, p.y);
    }
    // recentre on the projected box
    const offX = (cx0 + cx1) / 2, offY = (cy0 + cy1) / 2;
    const right = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0);
    const up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1);
    cam.position.addScaledVector(right, offX).addScaledVector(up, offY);
    half = Math.max(cx1 - cx0, cy1 - cy0) / 2 * (mode === 'plate' ? 1.03 : 1.1);
  }
  cam.left = -half; cam.right = half; cam.top = half; cam.bottom = -half;
  cam.updateProjectionMatrix();
  const r = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0);
  key.position.copy(dir).addScaledVector(r, -0.8).add(new THREE.Vector3(0, 0, 0.8)).multiplyScalar(500);
  fill.position.copy(dir).addScaledVector(r, 1.2).multiplyScalar(500);
  renderer.render(scene, cam);
  const out = renderer.domElement.toDataURL('image/jpeg', 0.85);
  geo.dispose();
  return { out, bb: [bb.min.toArray(), bb.max.toArray()].map(a => a.map(v => +v.toFixed(1))) };
};
window.ready = true;
</script></body></html>`;

const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (u === '/') { res.setHeader('content-type', 'text/html'); return res.end(PAGE); }
  const p = path.join(ROOT, u);
  if (!p.startsWith(ROOT) || !fs.existsSync(p)) { res.statusCode = 404; return res.end(); }
  fs.createReadStream(p).pipe(res);
}).listen(0);
const port = server.address().port;

const browser = await puppeteer.launch({
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true,
  args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage();
page.on('console', m => console.log('page:', m.text()));
await page.goto(`http://localhost:${port}/`);
await page.waitForFunction('window.ready === true', { timeout: 60000 });

const failed = [];
async function run(list, mode, size, dir) {
  fs.mkdirSync(path.join(ROOT, dir), { recursive: true });
  for (const [src, name] of list) {
    try {
      const { out, bb } = await page.evaluate((u, m, s, b) => window.renderStl(u, m, s, b), '/' + src, mode, size, BED);
      fs.writeFileSync(path.join(ROOT, dir, name + '.jpg'), Buffer.from(out.split(',')[1], 'base64'));
      console.log(`${dir}/${name}.jpg  bbox ${JSON.stringify(bb)}`);
    } catch (e) { failed.push(src); console.error('FAILED', src, e.message); }
  }
}
await run(plates, 'plate', 480, 'media/print/plates');
await run(parts, 'part', 240, 'media/print/parts');
await browser.close();
server.close();
if (failed.length) { console.error('failed:', failed.join(', ')); process.exit(1); }
