// Renders the assembly step pictures for 4-assembly/ASSEMBLY.md: in each, the parts that step adds
// are orange (lifted a little where it helps show where they go), the parts already built are light grey.
//   node tools/print_art/render_steps.mjs [step ids...]
// Uses site/build/parts3d.html and media/print/robot_parts.glb; writes media/assembly/<id>.jpg.
// Then crop the white margin: uv run --no-project --with pillow python tools/print_art/trim_white.py media/assembly/*.jpg
import { createRequire } from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const require = createRequire(path.join(ROOT, 'media/film/package.json'));
const puppeteer = require('puppeteer-core');
const OUT = path.join(ROOT, 'media/assembly');

const BASE = ['foot', 'x_yaw_servo', 'body_down_no_clips', 'bearing_adapter', 'x_bearing', 'base_cap_a'];
const DRIVE = [...BASE, 'plate_spacer_x3', 'stewart_plate', 'x_head_servos', 'electronics_bay', 'x_controller', 'crank_arm_x6', 'x_rods', 'yaw_coupler_a', 'speaker_tray', 'x_speaker'];
const EYES = ['glasses_dolder_no_centre_hole', 'lens_cap_d40_3dprint', 'lens_cap_d30_3dprint', 'eye_spacer_d40', 'eye_spacer_d30', 'x_eye_glass'];
const FRONT = [...EYES, 'head_front_3dprint', 'camera_holder', 'x_camera', 'hub_shelf', 'x_hub', 'x_sound_card'];
const BACK = ['head_back_rebuilt', 'antenna_holder_left', 'antenna_holder_right', 'antenna_interface_x2', 'x_antenna_servos'];
const HIGH = '700,520,560', LOW = '700,250,560', BACKV = '-650,350,-520', TOP = '420,750,360';

// id: [new parts, parts already there, lift mm, view]
const STEPS = {
  '2-1_foot': [['foot', 'x_yaw_servo'], [], 0, HIGH],
  '2-2_bearing': [['bearing_adapter', 'x_bearing'], ['body_down_no_clips'], -35, LOW],
  '2-3_body_on_foot': [['body_down_no_clips', 'bearing_adapter', 'x_bearing', 'base_cap_a'], ['foot', 'x_yaw_servo'], 45, HIGH],
  '3-1_servo_deck': [['plate_spacer_x3', 'stewart_plate', 'x_head_servos'], BASE, 35, HIGH],
  '3-2_bay': [['electronics_bay', 'x_controller'], [...BASE, 'plate_spacer_x3', 'stewart_plate', 'x_head_servos'], 25, TOP],
  '3-3_arms': [['crank_arm_x6'], [...BASE, 'plate_spacer_x3', 'stewart_plate', 'x_head_servos', 'electronics_bay', 'x_controller'], 15, TOP],
  '3-4_rods': [['x_rods'], [...BASE, 'plate_spacer_x3', 'stewart_plate', 'x_head_servos', 'electronics_bay', 'x_controller', 'crank_arm_x6'], 0, HIGH],
  '3-5_coupler': [['yaw_coupler_a'], [...BASE, 'plate_spacer_x3', 'stewart_plate', 'x_head_servos', 'electronics_bay', 'x_controller', 'crank_arm_x6', 'x_rods'], 45, TOP],
  '3-6_speaker': [['speaker_tray', 'x_speaker'], DRIVE.filter(p => !['speaker_tray', 'x_speaker'].includes(p)), 25, TOP],
  '4-1_eyes': [EYES, [], 0, HIGH],
  '4-2_face': [['head_front_3dprint'], EYES, 0, HIGH],
  '4-3_camera': [['camera_holder', 'x_camera'], ['glasses_dolder_no_centre_hole', 'lens_cap_d40_3dprint', 'lens_cap_d30_3dprint', 'eye_spacer_d40', 'eye_spacer_d30'], 0, BACKV],
  '4-4_head_tray': [['hub_shelf', 'x_hub', 'x_sound_card'], ['glasses_dolder_no_centre_hole', 'lens_cap_d40_3dprint', 'lens_cap_d30_3dprint', 'camera_holder', 'x_camera'], 0, BACKV],
  '4-5_antennas': [['antenna_holder_left', 'antenna_holder_right', 'antenna_interface_x2', 'x_antenna_servos'], ['head_back_rebuilt'], 0, HIGH],
  '5-1_head_base': [['neck_reference_3dprint'], DRIVE, 30, HIGH],
  '5-2_body_top': [['body_top_3dprint'], [...DRIVE, 'neck_reference_3dprint'], 40, HIGH],
  '5-3_head': [[...BACK, ...FRONT, 'head_mic_3dprint'], [...DRIVE, 'neck_reference_3dprint', 'body_top_3dprint'], 30, HIGH],
  '5-4_antennas': [['antenna_body_3dprint_x2', 'antenna_whip_print'], [...DRIVE, 'neck_reference_3dprint', 'body_top_3dprint', ...BACK, ...FRONT, 'head_mic_3dprint'], 0, HIGH],
};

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
await page.setViewport({ width: 640, height: 480, deviceScaleFactor: 1.5 });
fs.mkdirSync(OUT, { recursive: true });
const only = process.argv.slice(2);
for (const [id, [nw, show, lift, view]] of Object.entries(STEPS)) {
  if (only.length && !only.includes(id)) continue;
  await page.goto(`${url}?shot&new=${nw.join(',')}&show=${show.join(',')}&lift=${lift}&view=${view}`);
  await page.waitForFunction('window.ready === true', { timeout: 60000 });
  await new Promise(r => setTimeout(r, 400));
  await page.screenshot({ path: path.join(OUT, `${id}.jpg`), type: 'jpeg', quality: 85 });
  console.log(`media/assembly/${id}.jpg`);
}
await browser.close();
server.close();
