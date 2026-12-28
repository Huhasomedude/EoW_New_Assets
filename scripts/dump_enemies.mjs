// Exports enemy + boss looks from src/game/data.ts so Blender uses the same source of truth.
import { build } from 'esbuild';
import { writeFileSync } from 'fs';
const out = await build({ entryPoints: ['src/game/data.ts'], bundle: true, format: 'esm', write: false });
const d = await import('data:text/javascript;base64,' + Buffer.from(out.outputFiles[0].text).toString('base64'));
const list = [
  ...d.ENEMIES.map(e => ({ id: e.id, look: e.look, boss: false, ranged: e.ai === 'shooter' || e.ai === 'floater' })),
  ...Object.values(d.BOSSES).map(b => ({ id: b.id, look: b.look, boss: true, ranged: true })),
];
writeFileSync('models/scripts/enemies.json', JSON.stringify(list, null, 1));
console.log(list.length);
