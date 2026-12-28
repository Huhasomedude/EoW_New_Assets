// Meshopt-compress the web GLBs (release GLBs in models/glb stay uncompressed for editing).
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { dedup, prune, resample, meshopt, weld, simplify, reorder, quantize } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import { readdirSync, statSync } from 'fs';
await MeshoptDecoder.ready; await MeshoptEncoder.ready; await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
let before = 0, after = 0;
for (const f of readdirSync('src/assets/models').filter(f => f.endsWith('.glb'))) {
  const p = 'src/assets/models/' + f;
  const doc = await io.read(p);
  if (doc.getRoot().listExtensionsUsed().some(e => e.extensionName === 'EXT_meshopt_compression')) continue;
  before += statSync(p).size;
  // detail-texture UVs are regenerated at load time; only foliage cards need authored ones
  for (const mesh of doc.getRoot().listMeshes()) for (const prim of mesh.listPrimitives()) {
    const n = prim.getMaterial()?.getName() || '';
    if (!/^(needles|leaves)_/.test(n)) prim.setAttribute('TEXCOORD_0', null);
  }
  const organic = /^(enemy_|boss_|player)/.test(f);
  await doc.transform(dedup({ propertyTypes: ['Accessor', 'Mesh', 'Texture'] }), resample(), weld(), ...(organic ? [simplify({ simplifier: MeshoptSimplifier, ratio: 0.6, error: 0.004 })] : []), prune({ keepLeaves: true, keepAttributes: false }), // Creatures are skinned, so full quantisation is safe. Weapons and props animate named nodes around
    // exact pivots, which position quantisation would disturb, so their positions stay as floats.
    ...(organic ? [meshopt({ encoder: MeshoptEncoder, level: 'high' })] : [reorder({ encoder: MeshoptEncoder }), quantize({ pattern: /^(NORMAL|COLOR)/ })]));
  if (!organic) doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
  await io.write(p, doc);
  after += statSync(p).size;
}
console.log(`web models: ${(before / 1e6).toFixed(1)} MB -> ${(after / 1e6).toFixed(1)} MB`);
