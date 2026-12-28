"""Shared Blender (bpy 4.2) toolkit for Ethics of War assets.

Every asset is exported three ways:
  models/blend/<cat>/<name>.blend   - editable source (rig, actions, textures)
  models/glb/<cat>/<name>.glb       - self-contained, textured GLB for release
  src/assets/models/<name>.glb      - lean web GLB (textures shared at runtime)

Blender is Z-up. Characters face -Y (becomes +Z in glTF). Weapons point +Y (-Z).
"""
import bpy, bmesh, math, os, random, sys
import numpy as np
from mathutils import Vector, Matrix, Euler, noise
from mathutils.bvhtree import BVHTree
import addon_utils

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
TEXDIR = os.path.join(ROOT, 'models', 'textures')
WEBTEX = os.path.join(ROOT, 'src', 'assets', 'textures')
WEBGLB = os.path.join(ROOT, 'src', 'assets', 'models')


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable('io_scene_gltf2')
    bpy.context.scene.render.fps = 30
    MATS.clear()


def lin(c):
    """0xRRGGBB (sRGB) -> linear RGB tuple."""
    out = []
    for s in (16, 8, 0):
        v = ((c >> s) & 255) / 255
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return tuple(out)


# ------------------------------------------------------------------ textures
S = 256


def _noise(rng, beta=2.0, sx=1.0, sy=1.0):
    """Tileable fractal noise in [0,1] via spectral filtering."""
    f = np.fft.fft2(rng.standard_normal((S, S)))
    fy = np.fft.fftfreq(S)[:, None] * S * sy
    fx = np.fft.fftfreq(S)[None, :] * S * sx
    r = np.sqrt(fx * fx + fy * fy)
    r[0, 0] = 1
    a = np.real(np.fft.ifft2(f / r ** (beta / 2 + 0.2)))
    a -= a.min()
    return a / max(a.max(), 1e-9)


def _voronoi(rng, n):
    pts = rng.random((n, 2)) * S
    y, x = np.mgrid[0:S, 0:S]
    d1 = np.full((S, S), 1e9)
    d2 = np.full((S, S), 1e9)
    for px, py in pts:
        dx = np.minimum(np.abs(x - px), S - np.abs(x - px))
        dy = np.minimum(np.abs(y - py), S - np.abs(y - py))
        d = np.sqrt(dx * dx + dy * dy)
        nd1 = np.minimum(d1, d)
        d2 = np.minimum(d2, np.maximum(d1, d))
        d1 = nd1
    return d1, d2


def _normal(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def _surface(kind):
    """returns (albedo detail [S,S] or [S,S,3], height, normal strength)."""
    rng = np.random.default_rng(abs(hash_s(kind)) % (2 ** 31))
    y, x = np.mgrid[0:S, 0:S] / S
    n1, n2, n3 = _noise(rng, 2.0), _noise(rng, 1.0), _noise(rng, 3.0)
    if kind == 'skin':
        d1, d2 = _voronoi(rng, 420)
        pores = np.clip((d2 - d1) / 6, 0, 1)
        a = 0.86 + 0.22 * (n3 - 0.5) + 0.12 * (n2 - 0.5) - 0.06 * (1 - pores)
        return a, pores * 0.5 + n1, 2.0
    if kind == 'cloth':
        weave = (np.sin(x * S * math.pi / 2) * np.sin(y * S * math.pi / 2)) * 0.5 + 0.5
        a = 0.8 + 0.16 * (weave - 0.5) + 0.3 * (n3 - 0.5) + 0.1 * (n2 - 0.5)
        return a, weave * 0.35 + n1 * 2.2, 2.2
    if kind == 'leather':
        d1, d2 = _voronoi(rng, 260)
        cr = np.clip((d2 - d1) / 4, 0, 1)
        a = 0.74 + 0.16 * cr + 0.3 * (n3 - 0.5)
        return a, cr * 1.2 + n1, 2.0
    if kind in ('metal', 'paint'):
        brushed = _noise(rng, 1.4, 0.06, 1.0)
        scratch = np.zeros((S, S))
        for _ in range(90):
            px, py = rng.random(2) * S
            ang = rng.random() * math.pi
            for t in range(int(rng.integers(6, 46))):
                scratch[int(py + math.sin(ang) * t) % S, int(px + math.cos(ang) * t) % S] = 1
        if kind == 'metal':
            a = 0.82 + 0.16 * (brushed - 0.5) + 0.22 * (n3 - 0.5) + 0.2 * scratch
        else:
            chips = (n1 > 0.7).astype(float)
            a = 0.84 + 0.2 * (n3 - 0.5) + 0.12 * scratch - 0.3 * chips
        return a, brushed * 0.25 - scratch * 0.35 + n1 * 0.4, 1.4
    if kind == 'wood':
        warp = _noise(rng, 3.0)
        rings = np.sin((x * 9 + warp * 3.2 + 0.25 * np.sin(y * 2 * math.pi)) * 2 * math.pi)
        fine = _noise(rng, 1.2, 1.0, 0.08)
        a = 0.7 + 0.14 * rings + 0.35 * (fine - 0.5) + 0.15 * (n3 - 0.5)
        return a, rings * 0.25 + fine, 1.8
    if kind == 'bark':
        warp = _noise(rng, 2.6)
        ridge = 1 - np.abs(np.sin((x * 7 + warp * 2.5) * math.pi))
        fine = _noise(rng, 1.2, 1.0, 0.2)
        a = 0.95 - 0.55 * ridge ** 2 + 0.35 * (fine - 0.5)
        return a, -ridge ** 1.5 * 2.0 + fine, 2.6
    if kind == 'rock':
        d1, d2 = _voronoi(rng, 38)
        crack = np.clip((d2 - d1) / 3, 0, 1)
        a = 0.6 + 0.45 * n1 + 0.2 * (n2 - 0.5) - 0.15 * (1 - crack)
        return a, n1 * 3 + crack * 0.8 + n2 * 0.6, 2.6
    if kind in ('ice', 'crystal'):
        d1, d2 = _voronoi(rng, 30 if kind == 'ice' else 18)
        edge = 1 - np.clip((d2 - d1) / 5, 0, 1)
        a = 0.78 + 0.28 * (n3 - 0.5) + 0.25 * edge + 0.1 * (d1 / d1.max())
        return a, d1 / d1.max() * 2 + n1 * 0.5, 2.0
    if kind == 'chitin':
        d1, d2 = _voronoi(rng, 90)
        cell = np.clip((d2 - d1) / 7, 0, 1)
        a = 0.55 + 0.35 * cell + 0.3 * (n3 - 0.5)
        return a, cell * 2 + n2 * 0.4, 2.4
    return 0.92 + 0.06 * (n2 - 0.5), n1, 0.6


def hash_s(s):
    h = 2166136261
    for ch in s:
        h = ((h ^ ord(ch)) * 16777619) & 0xffffffff
    return h


SURFACES = ['skin', 'cloth', 'leather', 'metal', 'paint', 'wood', 'bark', 'rock', 'ice', 'crystal', 'chitin', 'plain']


def save_image(name, arr, path, fmt='PNG', quality=82):
    """arr: [h,w,3|4] floats, row 0 = top."""
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :arr.shape[2]] = np.clip(arr, 0, 1)
    img = bpy.data.images.new(name, w, h, alpha=arr.shape[2] == 4)
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.filepath_raw = path
    img.file_format = fmt
    img.save(quality=quality)
    bpy.data.images.remove(img)


def _foliage(kind):
    rng = np.random.default_rng(7 if kind == 'needles' else 11)
    img = np.zeros((S, S, 4), np.float32)
    img[..., :3] = (0.16, 0.26, 0.12)

    def stroke(x0, y0, x1, y1, w, col):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            t = i / n
            px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            r = w * (1 - 0.6 * t)
            xa, xb = int(max(0, px - r)), int(min(S - 1, px + r)) + 1
            ya, yb = int(max(0, py - r)), int(min(S - 1, py + r)) + 1
            img[ya:yb, xa:xb, :3] = col
            img[ya:yb, xa:xb, 3] = 1

    def leaf(cx, cy, r, ang, col):
        y, x = np.mgrid[0:S, 0:S]
        u = (x - cx) * math.cos(ang) + (y - cy) * math.sin(ang)
        v = -(x - cx) * math.sin(ang) + (y - cy) * math.cos(ang)
        m = (u / r) ** 2 + (v / (r * 0.68 * np.clip(1 - u / r * 0.45, 0.2, 2))) ** 2 < 1
        shade = 1 + 0.18 * np.sign(v)[..., None] - 0.45 * (np.abs(v) < 1.0)[..., None] * -1
        img[..., :3] = np.where(m[..., None], np.clip(np.array(col) * shade, 0, 1), img[..., :3])
        img[..., 3] = np.where(m, 1, img[..., 3])

    if kind == 'needles':
        stroke(S / 2, S - 2, S / 2, 14, 3.5, (0.25, 0.16, 0.09))
        for side in range(9):
            by = S - 26 - side * 24
            for sd in (-1, 1):
                ex, ey = S / 2 + sd * (112 - side * 9), by - 34
                stroke(S / 2, by, ex, ey, 2.2, (0.24, 0.17, 0.09))
                for k in range(26):
                    t = k / 26
                    bx, byy = S / 2 + (ex - S / 2) * t, by + (ey - by) * t
                    for s2 in (-1, 1):
                        g = 0.8 + rng.random() * 0.5
                        stroke(bx, byy, bx + sd * 10 + s2 * rng.integers(2, 14), byy - 8 + s2 * rng.integers(4, 18),
                               1.3, (0.12 * g, 0.27 * g, 0.13 * g))
    else:
        for i in range(12):
            a = rng.random() * 6.28
            stroke(S / 2, S - 4, S / 2 + math.cos(a) * 90, S / 2 + math.sin(a) * 90, 2.0, (0.3, 0.22, 0.12))
        for i in range(150):
            a, rr = rng.random() * 6.28, math.sqrt(rng.random()) * 108
            g = 0.75 + rng.random() * 0.55
            leaf(S / 2 + math.cos(a) * rr, S / 2 + math.sin(a) * rr, 14 + rng.random() * 7, rng.random() * 6.28,
                 (0.29 * g, 0.42 * g, 0.14 * g))
    return img


def build_textures():
    os.makedirs(TEXDIR, exist_ok=True)
    os.makedirs(WEBTEX, exist_ok=True)
    for k in SURFACES:
        a, h, st = _surface(k)
        rgb = np.dstack([a, a, a])
        nrm = _normal(h, st)
        save_image(k, rgb, os.path.join(TEXDIR, k + '_albedo.png'))
        save_image(k + 'n', nrm, os.path.join(TEXDIR, k + '_normal.png'))
        save_image(k + 'j', rgb, os.path.join(WEBTEX, k + '_albedo.jpg'), 'JPEG', 80)
        save_image(k + 'nj', nrm, os.path.join(WEBTEX, k + '_normal.jpg'), 'JPEG', 86)
    for k in ('needles', 'leaves'):
        img = _foliage(k)
        save_image(k, img, os.path.join(TEXDIR, k + '.png'))
        save_image(k + 'w', img, os.path.join(WEBTEX, k + '.png'))


# ------------------------------------------------------------------ materials
MATS = {}


def mat(surf, color, rough=0.7, metal=0.0, emit=0.0, tag=''):
    """Material name = <surf>_<hex>_..; the web loader picks textures from <surf>."""
    key = f'{surf}_{color:06x}_{int(rough * 100)}_{int(metal * 100)}_{int(emit * 10)}{("_" + tag) if tag else ""}'
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    rgb = lin(color)
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit > 0:
        b.inputs['Emission Color'].default_value = (*rgb, 1)
        b.inputs['Emission Strength'].default_value = emit
    m['surf'], m['rgb'] = surf, list(rgb)
    MATS[key] = m
    return m


def _texture_materials(on):
    """Wire (or unwire) image textures so the release GLB is self-contained."""
    for m in MATS.values():
        nt = m.node_tree
        b = nt.nodes['Principled BSDF']
        surf = m['surf']
        for n in [n for n in nt.nodes if n.name.startswith('tx')]:
            nt.nodes.remove(n)
        b.inputs['Base Color'].default_value = (*m['rgb'], 1)
        if not on:
            continue
        foliage = surf in ('needles', 'leaves')
        if not foliage and (surf == 'plain' or surf not in SURFACES):
            continue
        tc = nt.nodes.new('ShaderNodeTexImage')
        tc.name = 'txc'
        tc.image = bpy.data.images.load(os.path.join(TEXDIR, surf + ('.png' if foliage else '_albedo.png')), check_existing=True)
        mix = nt.nodes.new('ShaderNodeMix')
        mix.name = 'txm'
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs[0].default_value = 1.0
        nt.links.new(tc.outputs['Color'], mix.inputs[6])
        mix.inputs[7].default_value = (1, 1, 1, 1) if foliage else (*m['rgb'], 1)
        nt.links.new(mix.outputs[2], b.inputs['Base Color'])
        if foliage:
            nt.links.new(tc.outputs['Alpha'], b.inputs['Alpha'])
            m.blend_method = 'CLIP'
            continue
        tn = nt.nodes.new('ShaderNodeTexImage')
        tn.name = 'txn'
        tn.image = bpy.data.images.load(os.path.join(TEXDIR, surf + '_normal.png'), check_existing=True)
        tn.image.colorspace_settings.name = 'Non-Color'
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.name = 'txnm'
        nm.inputs['Strength'].default_value = 0.8
        nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])


# ------------------------------------------------------------------ geometry
class Part:
    """Raw polygon soup: verts, faces, per-face material, optional explicit uvs."""

    def __init__(self, verts=None, faces=None, m=None, uvs=None, bone=None, smooth=True):
        self.v = [Vector(p) for p in (verts or [])]
        self.f = [list(f) for f in (faces or [])]
        self.m = [m] * len(self.f)
        self.uv = uvs or [None] * len(self.f)
        self.bone = [bone] * len(self.v)
        self.sm = [smooth] * len(self.f)

    def add(self, o):
        n = len(self.v)
        self.v += o.v
        self.f += [[i + n for i in f] for f in o.f]
        self.m += o.m
        self.uv += o.uv
        self.bone += o.bone
        self.sm += o.sm
        return self

    def xf(self, M):
        for i, p in enumerate(self.v):
            self.v[i] = M @ p
        if M.determinant() < 0:
            self.f = [f[::-1] for f in self.f]
            self.uv = [u[::-1] if u else None for u in self.uv]
        return self

    def move(self, x=0, y=0, z=0):
        return self.xf(Matrix.Translation((x, y, z)))

    def rot(self, rx=0, ry=0, rz=0, about=(0, 0, 0)):
        c = Vector(about)
        return self.xf(Matrix.Translation(c) @ Euler((rx, ry, rz)).to_matrix().to_4x4() @ Matrix.Translation(-c))

    def rig(self, bone):
        self.bone = [bone] * len(self.v)
        return self

    def rough(self, amt, scale=3.0, seed=0):
        """noise displacement along radial direction from centroid"""
        c = sum(self.v, Vector()) / max(1, len(self.v))
        off = Vector((seed * 7.3, seed * 3.1, seed * 5.7))
        for i, p in enumerate(self.v):
            d = (p - c)
            if d.length > 1e-6:
                self.v[i] = p + d.normalized() * noise.fractal(p * scale + off, 1.0, 2.0, 3) * amt
        return self


def loft(path, radii, m, seg=10, cap=True, bone=None, smooth=True, twist=0.0, up=None):
    """Tube along path; radii: float or (rx, ry) per point."""
    pts = [Vector(p) for p in path]
    n = len(pts)
    verts, faces, uvs = [], [], []
    prev = None
    lengths = [0]
    for i in range(1, n):
        lengths.append(lengths[-1] + (pts[i] - pts[i - 1]).length)
    avg = 0
    for i in range(n):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        ref = Vector(up) if up else (prev if prev else (Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))))
        a = (ref - t * ref.dot(t)).normalized()
        prev = a
        b = t.cross(a).normalized()
        r = radii[i] if isinstance(radii, list) else radii
        rx, ry = r if isinstance(r, (list, tuple)) else (r, r)
        avg += (rx + ry) / 2
        for k in range(seg):
            an = k / seg * math.tau + twist
            verts.append(pts[i] + a * math.cos(an) * rx + b * math.sin(an) * ry)
    circ = math.tau * avg / n
    rep = max(1, round(circ * 2.5))
    for i in range(n - 1):
        for k in range(seg):
            a0, a1 = i * seg + k, i * seg + (k + 1) % seg
            faces.append([a0, a1, a1 + seg, a0 + seg])
            u0, u1 = k / seg * rep, (k + 1) / seg * rep
            v0, v1 = lengths[i] * 2.5, lengths[i + 1] * 2.5
            uvs.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    if cap:
        faces.append(list(range(seg))[::-1])
        uvs.append(None)
        faces.append([(n - 1) * seg + k for k in range(seg)])
        uvs.append(None)
    return Part(verts, faces, m, uvs, bone, smooth)


def cyl(a, b, r, m, seg=12, r2=None, bone=None, bevel=True):
    """Machined cylinder with chamfered ends."""
    a, b = Vector(a), Vector(b)
    r2 = r if r2 is None else r2
    d = (b - a).normalized()
    e = min(r, r2 if r2 > 0 else r, (b - a).length) * 0.14 if bevel else 0
    p = loft([a, a, a + d * e, b - d * e, b, b],
             [max(r * 0.05, 1e-4), r - e, r, r2, max(r2 - e, 1e-4), max(r2 * 0.05, 1e-4)], m, seg, True, bone, True)
    for i in range(len(p.f)):
        if i < seg or (2 * seg <= i < 3 * seg):
            pass
    return p


def ball(c, r, m, seg=12, rings=8, bone=None, smooth=True):
    rx, ry, rz = r if isinstance(r, (list, tuple)) else (r, r, r)
    c = Vector(c)
    verts = [c + Vector((0, 0, -rz))]
    for i in range(1, rings):
        ph = -math.pi / 2 + math.pi * i / rings
        for k in range(seg):
            th = k / seg * math.tau
            verts.append(c + Vector((math.cos(th) * math.cos(ph) * rx, math.sin(th) * math.cos(ph) * ry, math.sin(ph) * rz)))
    verts.append(c + Vector((0, 0, rz)))
    faces = [[0, 1 + (k + 1) % seg, 1 + k] for k in range(seg)]
    for i in range(rings - 2):
        for k in range(seg):
            a0, a1 = 1 + i * seg + k, 1 + i * seg + (k + 1) % seg
            faces.append([a0, a1, a1 + seg, a0 + seg])
    top = len(verts) - 1
    base = 1 + (rings - 2) * seg
    faces += [[base + k, base + (k + 1) % seg, top] for k in range(seg)]
    return Part(verts, faces, m, None, bone, smooth)


def box(c, size, m, bevel=0.0, bone=None, seg=1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * 0.45), segments=seg, affect='EDGES', profile=0.6, clamp_overlap=True)
    p = _from_bm(bm, m, bone)
    return p.move(*c)


def _from_bm(bm, m, bone=None, smooth=False):
    bm.verts.index_update()
    verts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return Part(verts, faces, m, None, bone, smooth)


def prism(profile, width, m, bevel=0.004, x=0.0, bone=None):
    """Extrude a side-view outline [(y_forward, z_up)] across X - for receivers, stocks, grips."""
    bm = bmesh.new()
    vs = [bm.verts.new((x - width / 2, y, z)) for y, z in profile]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(width, 0, 0), verts=[e for e in r['geom'] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect='EDGES', profile=0.55, clamp_overlap=True)
    return _from_bm(bm, m, bone)


def torus(c, R, r, m, axis='Z', seg=24, sides=8, bone=None, arc=math.tau):
    verts, faces = [], []
    n = seg if arc >= math.tau - 1e-3 else seg + 1
    for i in range(n):
        a = i / seg * arc
        for k in range(sides):
            b = k / sides * math.tau
            rr = R + r * math.cos(b)
            verts.append(Vector((rr * math.cos(a), rr * math.sin(a), r * math.sin(b))))
    for i in range(seg):
        for k in range(sides):
            a0 = i * sides + k
            a1 = i * sides + (k + 1) % sides
            b0 = ((i + 1) % n) * sides + k
            b1 = ((i + 1) % n) * sides + (k + 1) % sides
            faces.append([a0, b0, b1, a1])
    p = Part(verts, faces, m, None, bone, True)
    if axis == 'X':
        p.rot(0, math.pi / 2, 0)
    elif axis == 'Y':
        p.rot(math.pi / 2, 0, 0)
    return p.move(*c)


def rivets(points, r, m, bone=None):
    p = Part()
    for c in points:
        p.add(ball(c, r, m, 6, 4, bone))
    return p


def crystal(c, r, length, m, direction=(0, 0, 1), bone=None, sides=6):
    c, d = Vector(c), Vector(direction).normalized()
    p = loft([c - d * length * 0.15, c + d * length * 0.05, c + d * length * 0.68, c + d * length],
             [r * 0.35, r, r * 0.82, 0.002], m, sides, True, bone, False)
    return p


# ------------------------------------------------------------------ objects
def _box_uv(co, n):
    ax = max(range(3), key=lambda i: abs(n[i]))
    if ax == 0:
        return (co.y * 2.0, co.z * 2.0)
    if ax == 1:
        return (co.x * 2.0, co.z * 2.0)
    return (co.x * 2.0, co.y * 2.0)


def to_object(name, part, parent=None, origin=(0, 0, 0), uv_scale=1.0, auto_smooth=True):
    origin = Vector(origin)
    me = bpy.data.meshes.new(name)
    slots = []
    for m in part.m:
        if m not in slots:
            slots.append(m)
    me.from_pydata([p - origin for p in part.v], [], part.f)
    for m in slots:
        me.materials.append(m)
    uvl = me.uv_layers.new(name='UVMap')
    me.update()
    for i, poly in enumerate(me.polygons):
        poly.material_index = slots.index(part.m[i])
        poly.use_smooth = part.sm[i]
        ex = part.uv[i]
        for j, li in enumerate(poly.loop_indices):
            if ex:
                uvl.data[li].uv = ex[j]
            else:
                u = _box_uv(part.v[me.loops[li].vertex_index], poly.normal)
                uvl.data[li].uv = (u[0] * uv_scale, u[1] * uv_scale)
    if auto_smooth:
        # hard edges where faces meet at a steep angle
        bm = bmesh.new()
        bm.from_mesh(me)
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(48):
                e.smooth = False
        bm.to_mesh(me)
        bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = origin
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = Matrix()
        ob.location = origin - world_loc(parent)
    return ob


def empty(name, loc=(0, 0, 0), parent=None):
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc) - (world_loc(parent) if parent else Vector())
    if parent:
        ob.parent = parent
    return ob


def world_loc(o):
    v = Vector()
    while o:
        v += o.location
        o = o.parent
    return v


def bake_ao(objects, dist=0.25, strength=0.75, rays=14, ground=False):
    """Ambient occlusion baked into vertex colours."""
    verts, polys = [], []
    bpy.context.view_layer.update()
    for o in objects:
        base = len(verts)
        M = o.matrix_world
        verts += [M @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    if ground:
        base = len(verts)
        verts += [Vector((-9, -9, -0.01)), Vector((9, -9, -0.01)), Vector((9, 9, -0.01)), Vector((-9, 9, -0.01))]
        polys.append([base, base + 1, base + 2, base + 3])
    bvh = BVHTree.FromPolygons(verts, polys)
    rng = random.Random(5)
    dirs = []
    while len(dirs) < rays:
        d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
        if 0.1 < d.length <= 1:
            dirs.append(d.normalized())
    for o in objects:
        me = o.data
        M = o.matrix_world
        normals = [n.vector.copy() for n in me.vertex_normals]
        cols = []
        for v, n in zip(me.vertices, normals):
            p = M @ v.co + n * 0.004
            hit = 0.0
            for d in dirs:
                dd = d if d.dot(n) > 0 else -d
                h = bvh.ray_cast(p, dd, dist)
                if h[0] is not None:
                    hit += 1 - 0.5 * h[3] / dist
            ao = max(0.25, 1 - strength * hit / rays)
            cols += [ao, ao, ao, 1.0]
        attr = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        attr.data.foreach_set('color', cols)
        me.color_attributes.active_color = attr


# ------------------------------------------------------------------ organic skinning
def remeshed(name, part, voxel, tris, smooth_iter=2, m=None):
    """Fuse overlapping primitives into one continuous surface (returns a Part)."""
    ob = to_object('tmp_' + name, part, auto_smooth=False)
    md = ob.modifiers.new('r', 'REMESH')
    md.mode = 'VOXEL'
    md.voxel_size = voxel
    sm = ob.modifiers.new('s', 'SMOOTH')
    sm.iterations = smooth_iter
    sm.factor = 0.6
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    ob2 = bpy.data.objects.new('tmp2', me)
    bpy.context.scene.collection.objects.link(ob2)
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    if n > tris:
        d = ob2.modifiers.new('d', 'DECIMATE')
        d.ratio = tris / n
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob2.evaluated_get(dg))
    out = Part([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons], m or part.m[0])
    bpy.data.objects.remove(ob2)
    return out


def seg_dist(p, a, b):
    ab = b - a
    t = max(0, min(1, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - a - ab * t).length


class Rig:
    """Armature + single skinned mesh."""

    def __init__(self, bones):
        """bones: list of (name, head, tail, parent)"""
        self.bones = {b[0]: (Vector(b[1]), Vector(b[2]), b[3]) for b in bones}
        arm = bpy.data.armatures.new('rig')
        self.ob = bpy.data.objects.new('Armature', arm)
        bpy.context.scene.collection.objects.link(self.ob)
        bpy.context.view_layer.objects.active = self.ob
        bpy.ops.object.mode_set(mode='EDIT')
        for name, head, tail, parent in bones:
            e = arm.edit_bones.new(name)
            e.head, e.tail = head, tail
            if parent:
                e.parent = arm.edit_bones[parent]
        bpy.ops.object.mode_set(mode='OBJECT')
        self.mesh = Part()
        self.weights = []  # per vertex {bone: w}

    def add(self, part, bone=None):
        """rigid attach (or keep the part's own per-vertex bone)"""
        self.mesh.add(part)
        self.weights += [{(bone or b): 1.0} for b in part.bone]
        return part

    def skin(self, part, bones, radius=None, sharp=4.0):
        """smooth distance-based weights over the listed bones"""
        self.mesh.add(part)
        for p in part.v:
            ds = []
            for b in bones:
                h, t, _ = self.bones[b]
                r = (radius or {}).get(b, 0.08)
                ds.append((seg_dist(p, h, t) / r, b))
            ds.sort()
            top = ds[:3]
            w = {b: (1.0 / max(d, 0.05)) ** sharp for d, b in top}
            s = sum(w.values())
            self.weights.append({b: v / s for b, v in w.items() if v / s > 0.02})

    def finish(self, name, ao_dist=0.18):
        ob = to_object(name, self.mesh, auto_smooth=True)
        bake_ao([ob], ao_dist, 0.7, 12)
        groups = {b: ob.vertex_groups.new(name=b) for b in self.bones}
        for i, w in enumerate(self.weights):
            s = sum(w.values())
            for b, v in w.items():
                groups[b].add([i], v / s, 'REPLACE')
        md = ob.modifiers.new('arm', 'ARMATURE')
        md.object = self.ob
        ob.parent = self.ob
        self.body = ob
        return ob

    # ---- animation: rotations are given about ARMATURE axes, independent of bone roll
    def animate(self, clip, frames, fn, step=2):
        ob = self.ob
        ob.animation_data_create()
        act = bpy.data.actions.new(clip)
        ob.animation_data.action = act
        rest = {n: ob.data.bones[n].matrix_local.to_3x3() for n in self.bones}
        for pb in ob.pose.bones:
            pb.rotation_mode = 'QUATERNION'
        keys = sorted(set(list(range(0, frames + 1, step)) + [frames]))
        sample = [fn(f / frames) for f in keys]
        used_r, used_l = set(), set()
        for s in sample:
            for k in s:
                (used_l if k.startswith('@') else used_r).add(k.lstrip('@'))
        for f, s in zip(keys, sample):
            for b in used_r:
                if b not in self.bones:
                    continue
                e = s.get(b, (0, 0, 0))
                R = Euler(e, 'XYZ').to_matrix()
                q = (rest[b].inverted() @ R @ rest[b]).to_quaternion()
                pb = ob.pose.bones[b]
                pb.rotation_quaternion = q
                pb.keyframe_insert('rotation_quaternion', frame=f)
            for b in used_l:
                if b not in self.bones:
                    continue
                pb = ob.pose.bones[b]
                pb.location = rest[b].inverted() @ Vector(s.get('@' + b, (0, 0, 0)))
                pb.keyframe_insert('location', frame=f)
        tr = ob.animation_data.nla_tracks.new()
        tr.name = clip
        tr.strips.new(clip, 0, act)
        tr.mute = True
        ob.animation_data.action = None
        for pb in ob.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.location = (0, 0, 0)


def animate_objects(clip, frames, fn, step=1):
    """fn(t) -> {object: (dloc, euler)} ; offsets relative to the rest transform."""
    keys = sorted(set(list(range(0, frames + 1, step)) + [frames]))
    sample = [fn(f / frames) for f in keys]
    objs = []
    for s in sample:
        for o in s:
            if o not in objs:
                objs.append(o)
    for o in objs:
        o.animation_data_create()
        rest_l = o.location.copy()
        rest_r = o.rotation_euler.copy()
        act = bpy.data.actions.new(f'{clip}_{o.name}')
        o.animation_data.action = act
        for f, s in zip(keys, sample):
            dl, r = s.get(o, ((0, 0, 0), (0, 0, 0)))
            o.location = rest_l + Vector(dl)
            o.rotation_euler = Euler((rest_r.x + r[0], rest_r.y + r[1], rest_r.z + r[2]))
            o.keyframe_insert('location', frame=f)
            o.keyframe_insert('rotation_euler', frame=f)
        tr = o.animation_data.nla_tracks.new()
        tr.name = clip
        tr.strips.new(clip, 0, act)
        tr.mute = True
        o.animation_data.action = None
        o.location, o.rotation_euler = rest_l, rest_r


# ------------------------------------------------------------------ export
def export(name, category):
    bdir = os.path.join(ROOT, 'models', 'blend', category)
    gdir = os.path.join(ROOT, 'models', 'glb', category)
    for d in (bdir, gdir, WEBGLB):
        os.makedirs(d, exist_ok=True)
    common = dict(export_format='GLB', export_yup=True, export_animations=True, export_animation_mode='NLA_TRACKS',
                  export_vertex_color='ACTIVE', export_apply=False, export_extras=False, export_optimize_animation_size=True)
    _texture_materials(False)
    bpy.ops.export_scene.gltf(filepath=os.path.join(WEBGLB, name + '.glb'), export_image_format='NONE', **common)
    _texture_materials(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(gdir, name + '.glb'), **common)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bdir, name + '.blend'), compress=True)
    # textures are referenced relatively (models/textures) instead of being duplicated in every file
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)
    # leave no .blend1 backups behind
    b1 = os.path.join(bdir, name + '.blend1')
    if os.path.exists(b1):
        os.remove(b1)
