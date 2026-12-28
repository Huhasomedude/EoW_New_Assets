// Captures one in-game view per planet for the loading screen (src/assets/loading/<planet>.jpg).
// Usage: npm run build && node models/scripts/capture_loading.mjs   (needs: npm i -D playwright; npx playwright install chromium)
import { chromium } from 'playwright';
import { readFileSync, writeFileSync, mkdirSync } from 'fs';
import http from 'http';

const SHOTS = { earth: 4, moon: 2, mars: 1, jupiter: 1, saturn: 3, uranus: 2, neptune: 1, pluto: 2 };
const only = process.argv.slice(2);
mkdirSync('src/assets/loading', { recursive: true });
const server = http.createServer((q, r) => { r.setHeader('content-type', 'text/html'); r.end(readFileSync('dist/index.html')); }).listen(4611);
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
for (const [planet, level] of Object.entries(SHOTS)) {
  if (only.length && !only.includes(planet)) continue;
  const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
  await context.route(/^https:\/\//, r => r.abort());
  await context.addInitScript(() => localStorage.setItem('ptolemy-solar-shooter-v1', JSON.stringify({ completed: {}, inv: { owned: ['revolver'], ammo: {}, armor: 0 }, dev: true, settings: { sens: 1, fov: 72, volume: 0, music: 0, difficulty: 1 } })));
  const page = await context.newPage();
  await page.goto(`http://localhost:4611/#view=${planet}:${level}`);
  await page.waitForFunction(() => window.__game, null, { timeout: 120000 });
  await page.waitForTimeout(400);
  await page.evaluate(() => {
    const g = window.__game;
    g.resume = () => {}; g.dev.god = true; g.paused = false;
    const open = g.lv.rooms.filter(r => r.outdoor || r.kind === 'platform').sort((a, b) => (b.x1 - b.x0) * (b.y1 - b.y0) - (a.x1 - a.x0) * (a.y1 - a.y0));
    const room = open[0] ?? g.lv.rooms[1];
    const cx = (room.cx + 0.5) * 4, cz = (room.cy + 0.5) * 4;
    // pick a camera spot near the room's south-west corner that is clear of trees, walls and cover
    const clear = (x, z) => { for (let dx = -2; dx <= 2; dx++) for (let dz = -3; dz <= 1; dz++) if (g.tileWorld(x + dx * 3.5, z + dz * 3.5) !== 1) return false; return true; };
    const w = (room.x1 - room.x0 + 1) * 4, d = (room.y1 - room.y0 + 1) * 4;
    let cam = [cx - w * 0.3, cz + d * 0.3];
    search: for (const fz of [0.3, 0.2, 0.1, 0.38, 0]) for (const fx of [-0.3, -0.2, -0.36, -0.1, 0, 0.15]) if (clear(cx + w * fx, cz + d * fz)) { cam = [cx + w * fx, cz + d * fz]; break search; }
    const look = [cam[0] + 9, cam[1] - 24];
    g.player.pos.set((room.x0 + 1.5) * 4, room.fy, cz);
    // a few residents in the foreground
    const ids = [...new Set(g.enemies.map(e => e.def.id))].filter(id => !id.startsWith('boss'));
    const fx = 0.35, fz = -0.94;
    const poses = [[8.5, -2.6], [12, 3], [17, -0.5]].map(([dist, side]) => [cam[0] + fx * dist - fz * side, cam[1] + fz * dist + fx * side]);
    window.__cast = poses.map(([x, z], i) => { const e = g.spawnEnemy(ids[i % ids.length], x, z, false, true); return e && { e, x, z, yaw: Math.atan2(cam[0] - x, cam[1] - z) }; }).filter(Boolean);
    window.__room = { cx, cz, fy: room.fy, cam, look };
  });
  await page.waitForTimeout(1200);
  await page.evaluate(() => {
    const g = window.__game, r = window.__room;
    g.paused = true; g.wHolder.visible = false; g.particles.mesh.visible = false;
    g.scene.fog.near = 30; g.scene.fog.far = 230;
    g.camera.position.set(r.cam[0], r.fy + 4.2, r.cam[1]);
    g.camera.lookAt(r.look[0], r.fy + 4.4, r.look[1]);
    for (const c of window.__cast) if (c.e.model) { c.e.model.group.position.set(c.x, g.floorAt(c.x, c.z) + (c.e.def.flying ? 1.6 : 0), c.z); c.e.model.group.rotation.y = c.yaw; c.e.model.group.visible = true; }
    g.stars.position.set(0, 0, 0); g.sky.position.set(r.cx + 90, 110, r.cz - 260); g.skyLandmarks.position.set(r.cx + 40, 0, r.cz);
    const c = g.renderer.domElement;
    document.body.appendChild(c);
    c.style.cssText = 'position:fixed;inset:0;width:1280px;height:720px;z-index:99999';
  });
  // stop the game loop, draw one frame and read it straight from the canvas
  const data = await page.evaluate(() => { const g = window.__game; cancelAnimationFrame(g.raf); g.renderer.setSize(1280, 720, false); g.render(); return g.renderer.domElement.toDataURL('image/jpeg', 0.76); });
  writeFileSync(`src/assets/loading/${planet}.jpg`, Buffer.from(data.split(',')[1], 'base64'));
  console.log('captured', planet);
  await context.close();
}
await browser.close();
server.close();
