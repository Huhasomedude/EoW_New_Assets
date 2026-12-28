"""Every enemy, boss and the multiplayer chassis: sculpted, rigged and animated.
Clips: idle, walk, attack (contact at 50%), die  (player: idle, run, jump, die).
Forward is -Y."""
import json, math, random, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from common import *

V = Vector
PI = math.pi


def ss(a, b, v):
    t = max(0, min(1, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def shade(c, k):
    return sum(min(255, int(((c >> s) & 255) * k)) << s for s in (16, 8, 0))


def mix(a, b, t):
    return sum(int(((a >> s) & 255) * (1 - t) + ((b >> s) & 255) * t) << s for s in (16, 8, 0))


def lumpy_ball(c, r, m, seed=0, rough=0.06, sub=3, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    off = V((seed * 3.7, seed * 1.3, seed * 9.1))
    for v in bm.verts:
        d = v.co.normalized()
        k = 1 + noise.fractal(d * 1.6 + off, 1.0, 2.0, 3) * rough * 6 + noise.noise(d * 4 + off) * rough * 2
        if not smooth:
            k = round(k * 9) / 9  # planar facets
        v.co = V((d.x * r[0], d.y * r[1], d.z * r[2])) * k
    verts = [v.co.copy() + V(c) for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return Part(verts, faces, m, smooth=smooth)


def sheet(rows, m, thickness=0.012, bone=None):
    """rows: list of point lists -> double sided cloth with thickness"""
    nr, nc = len(rows), len(rows[0])
    verts = [V(p) for r in rows for p in r] + [V(p) + V((0, thickness, 0)) for r in rows for p in r]
    faces, uvs = [], []
    for side in (0, 1):
        o = side * nr * nc
        for i in range(nr - 1):
            for j in range(nc - 1):
                f = [o + i * nc + j, o + i * nc + j + 1, o + (i + 1) * nc + j + 1, o + (i + 1) * nc + j]
                faces.append(f if side else f[::-1])
                uv = [(j * 0.25, i * 0.25), ((j + 1) * 0.25, i * 0.25), ((j + 1) * 0.25, (i + 1) * 0.25), (j * 0.25, (i + 1) * 0.25)]
                uvs.append(uv if side else uv[::-1])
    return Part(verts, faces, m, uvs, bone, True)


# ====================================================================== BIPED
def biped_bones(b, w):
    B = [('root', (0, 0, 0), (0, 0, 0.25), None), ('hips', (0, 0, 1.03), (0, 0, 1.18), 'root'),
         ('spine', (0, 0, 1.18), (0, 0, 1.42), 'hips'), ('chest', (0, 0, 1.42), (0, 0, 1.74), 'spine'),
         ('neck', (0, 0, 1.74), (0, 0, 1.86), 'chest'), ('head', (0, 0, 1.86), (0, 0, 2.2), 'neck'),
         ('cape', (0, 0.17, 1.68), (0, 0.24, 0.8), 'chest')]
    for s, n in ((-1, 'R'), (1, 'L')):
        B += [(f'uparm.{n}', (s * 0.27 * b, 0, 1.66), (s * 0.36 * b, 0, 1.33), 'chest'),
              (f'forearm.{n}', (s * 0.36 * b, 0, 1.33), (s * 0.42 * b, -0.02, 1.0), f'uparm.{n}'),
              (f'hand.{n}', (s * 0.42 * b, -0.02, 1.0), (s * 0.44 * b, -0.03, 0.86), f'forearm.{n}'),
              (f'thigh.{n}', (s * 0.12 * w, 0, 1.03), (s * 0.135 * w, -0.012, 0.56), 'hips'),
              (f'shin.{n}', (s * 0.135 * w, -0.012, 0.56), (s * 0.14 * w, 0.012, 0.12), f'thigh.{n}'),
              (f'foot.{n}', (s * 0.14 * w, 0.012, 0.12), (s * 0.15 * w, -0.19, 0.04), f'shin.{n}')]
    return B


def hand_parts(rig, s, b, w, m, n):
    base = V((s * 0.425 * b, -0.022, 0.98))
    p = Part()
    p.add(loft([base, base + V((s * 0.006, -0.004, -0.05)), base + V((s * 0.012, -0.008, -0.095))],
               [(0.028 * w, 0.042 * w), (0.026 * w, 0.055 * w), (0.022 * w, 0.048 * w)], m, 8))
    for k in range(4):
        fy = -0.045 + k * 0.027
        a = base + V((s * 0.012, fy * w, -0.09))
        mid = a + V((s * 0.006, -0.008, -0.05))
        tip = mid + V((-s * 0.016, -0.008, -0.036))
        p.add(loft([a, mid, tip], [0.0145 * w, 0.013 * w, 0.009 * w], m, 6))
    a = base + V((-s * 0.008, -0.04 * w, -0.035))
    p.add(loft([a, a + V((-s * 0.022, -0.035, -0.035)), a + V((-s * 0.028, -0.045, -0.085))],
               [0.018 * w, 0.015 * w, 0.01 * w], m, 6))
    rig.add(p, f'hand.{n}')


def held_weapon(rig, kind, b, mats):
    """oriented along -Y from the right fist"""
    dark, wood, glow, steel = mats['dark'], mats['wood'], mats['glow'], mats['steel']
    o = V((-0.45 * b, -0.04, 0.9))
    F = lambda d, z=0.0, x=0.0: o + V((x, -d, z))
    p = Part()
    if kind == 'pitchfork':
        p.add(cyl(F(-0.45), F(0.95), 0.024, wood, 8))
        p.add(box(F(0.98), (0.3, 0.035, 0.035), steel, 0.008))
        for x in (-0.14, 0, 0.14):
            p.add(loft([F(0.99, 0, x), F(1.14, 0.012, x), F(1.32, 0.05, x)], [0.015, 0.012, 0.002], steel, 6))
        p.add(cyl(F(0.86), F(0.97), 0.033, dark, 8))
    elif kind in ('revolverprop', 'rifle', 'longrifle', 'carbine'):
        L = {'revolverprop': 0.3, 'rifle': 0.72, 'longrifle': 1.0, 'carbine': 0.56}[kind]
        p.add(prism([(-0.08, 0.02), (-0.08, 0.12), (-L * 0.5, 0.12), (-L * 0.52, 0.04), (-0.1, 0.01)], 0.055, dark, 0.008).xf(Matrix.Translation((o.x, o.y, o.z))))
        p.add(cyl(F(L * 0.45, 0.095), F(L, 0.095), 0.017, steel, 8))
        p.add(cyl(F(L * 0.94, 0.095), F(L + 0.04, 0.095), 0.024, dark, 8))
        p.add(prism([(0.035, -0.11), (0.09, -0.1), (0.04, 0.03), (-0.02, 0.03)], 0.04, wood, 0.01).xf(Matrix.Translation((o.x, o.y, o.z))))
        p.add(box(F(L * 0.8, 0.13), (0.012, 0.02, 0.035), glow, 0.003))
        if kind != 'revolverprop':
            p.add(prism([(0.05, 0.11), (0.33, 0.08), (0.34, -0.06), (0.26, -0.06), (0.08, 0.02)], 0.045, wood, 0.012).xf(Matrix.Translation((o.x, o.y, o.z))))
            p.add(box(F(0.19, -0.02), (0.035, 0.07, 0.16), dark, 0.008).rot(0.25, 0, 0, about=F(0.19, -0.02)))
            p.add(box(F(L * 0.55, 0.05), (0.06, 0.2, 0.05), wood, 0.012))
        if kind == 'longrifle':
            p.add(cyl(F(0.0, 0.17), F(0.34, 0.17), 0.028, dark, 10))
            p.add(ball(F(0.34, 0.17), 0.022, glow, 8, 6))
    elif kind == 'wrench':
        p.add(cyl(F(-0.12), F(0.45), 0.026, steel, 8))
        p.add(torus(F(0.53), 0.085, 0.03, steel, 'Z', 16, 8, arc=PI * 1.55).rot(0, 0, -PI * 0.28, about=F(0.53)))
        p.add(cyl(F(-0.14), F(0.06), 0.033, dark, 8))
    elif kind == 'iceaxe':
        p.add(cyl(F(-0.12), F(0.6), 0.022, dark, 8))
        p.add(loft([F(0.56, -0.12), F(0.6, 0), F(0.6, 0.14), F(0.52, 0.27)], [(0.008, 0.03), (0.022, 0.05), (0.016, 0.035), (0.002, 0.004)], glow, 6))
    elif kind in ('shardstaff', 'spear'):
        p.add(cyl(F(-0.55), F(1.05), 0.022, dark, 8))
        for d in (-0.1, 0.1, 0.85, 1.0):
            p.add(cyl(F(d), F(d + 0.04), 0.033, steel, 8))
        if kind == 'spear':
            p.add(loft([F(1.04), F(1.16), F(1.48)], [(0.02, 0.02), (0.018, 0.085), (0.002, 0.002)], glow, 4, smooth=False))
        else:
            p.add(crystal(F(1.14), 0.075, 0.3, glow, (0, -1, 0)))
            p.add(torus(F(1.14), 0.14, 0.014, steel, 'X', 20, 6))
    elif kind == 'harpoon':
        p.add(cyl(F(-0.5), F(1.05), 0.022, wood, 8))
        p.add(loft([F(1.0), F(1.18), F(1.4)], [0.028, 0.034, 0.001], steel, 6, smooth=False))
        for x in (-1, 1):
            p.add(loft([F(1.25, 0, x * 0.02), F(1.12, 0, x * 0.09)], [0.015, 0.001], steel, 5))
        p.add(torus(F(-0.48), 0.05, 0.01, dark, 'X', 14, 6))
    elif kind == 'scythe':
        p.add(cyl(F(-0.6), F(1.05), 0.026, wood, 8))
        blade = [(1.02, 0.02), (1.1, 0.34), (1.0, 0.62), (0.74, 0.8), (0.9, 0.55), (0.96, 0.32), (0.94, 0.02)]
        bm_p = prism([(-d, z) for d, z in blade], 0.014, steel, 0.004, bone=None)
        p.add(bm_p.xf(Matrix.Translation((o.x, o.y, o.z))))
        edge = [(d, z) for d, z in blade[:4]]
        p.add(loft([F(d, z) for d, z in edge], [0.012, 0.014, 0.01, 0.002], glow, 5))
    rig.add(p, 'hand.R')


def build_biped(name, look, boss=False):
    ex = set(look['extras'])
    b = look.get('bulk') or 1
    w = math.sqrt(b)
    col, acc, glow_c = look['color'], look['accent'], look['glow']
    rng = random.Random(hash_s(name))
    rig = Rig(biped_bones(b, w))
    skin_c = 0x8d8a72
    if 'ice' in ex or name in ('sleeper', 'frost', 'crystalhusk'):
        skin_c = 0x9fbcc4
    elif name in ('drowned',):
        skin_c = 0x6d9a8c
    elif name in ('hollowprime', 'knight', 'pluto'):
        skin_c = 0x6a5670
    elif name in ('earth',):
        skin_c = 0xb4826a
    mechanical = name in ('mech', 'mars', 'moon')
    heavy = mechanical or name in ('knight', 'guard', 'pluto')
    skin = mat('skin', skin_c, 0.62)
    shirt = mat('metal' if mechanical else ('paint' if heavy else 'cloth'), col, 0.45 if mechanical or heavy else 0.88, 0.7 if mechanical else (0.35 if heavy else 0))
    pants = mat('metal' if mechanical else 'cloth', shade(col, 0.55) if not heavy else shade(col, 0.45), 0.8, 0.4 if mechanical else 0)
    trim = mat('metal' if (heavy or 'shoulders' in ex) else 'leather', acc, 0.42 if heavy else 0.75, 0.65 if heavy else 0.05)
    boots = mat('leather', 0x241c16, 0.6)
    dark = mat('metal', 0x2b2e35, 0.38, 0.85)
    steel = mat('metal', 0x9aa1ab, 0.3, 0.9)
    wood = mat('wood', 0x7a4c28, 0.65)
    glow = mat('plain', glow_c, 0.3, 0, 3.0)
    black = mat('plain', 0x0a0807, 0.9)
    bone_m = mat('skin', 0xcfc4a8, 0.55)

    # ---- organic torso, arms, legs
    top = Part()
    top.add(loft([(0, 0, 1.04), (0, 0.005, 1.16), (0, 0.0, 1.3), (0, -0.012, 1.45), (0, -0.012, 1.58), (0, 0, 1.69), (0, 0, 1.77)],
                 [(0.188 * w, 0.132 * w), (0.174 * w, 0.12 * w), (0.19 * b, 0.128 * w), (0.238 * b, 0.152 * w), (0.262 * b, 0.155 * w), (0.235 * b, 0.12 * w), (0.092, 0.076)], shirt, 16, up=(1, 0, 0)))
    for s in (-1, 1):
        top.add(ball((s * 0.25 * b, 0, 1.645), (0.1 * w, 0.095 * w, 0.095 * w), shirt))
        top.add(loft([(s * 0.25 * b, 0, 1.66), (s * 0.31 * b, 0, 1.52), (s * 0.36 * b, 0, 1.34), (s * 0.385 * b, -0.008, 1.22), (s * 0.418 * b, -0.02, 1.02)],
                     [0.1 * w, 0.089 * w, 0.064 * w, 0.07 * w, 0.044 * w], shirt, 10))
    rad = {'hips': 0.17, 'spine': 0.17, 'chest': 0.21 * b}
    for n in 'RL':
        rad.update({f'uparm.{n}': 0.075 * w, f'forearm.{n}': 0.055 * w, f'thigh.{n}': 0.09 * w, f'shin.{n}': 0.065 * w, f'foot.{n}': 0.06})
    rig.skin(remeshed(name + 't', top, 0.022, 2600), ['hips', 'spine', 'chest', 'uparm.R', 'uparm.L', 'forearm.R', 'forearm.L'], rad)

    low = Part()
    low.add(ball((0, 0.005, 1.05), (0.175 * w, 0.125 * w, 0.12), pants))
    for s in (-1, 1):
        low.add(loft([(s * 0.095 * w, 0, 1.08), (s * 0.12 * w, -0.004, 0.86), (s * 0.135 * w, -0.012, 0.58), (s * 0.138 * w, 0.012, 0.44), (s * 0.14 * w, 0.012, 0.2)],
                     [0.123 * w, 0.106 * w, 0.072 * w, 0.08 * w, 0.056 * w], pants, 10))
    rig.skin(remeshed(name + 'l', low, 0.022, 1300), ['hips', 'thigh.R', 'thigh.L', 'shin.R', 'shin.L'], rad)

    for s, n in ((-1, 'R'), (1, 'L')):
        x = s * 0.14 * w
        boot = Part()
        boot.add(loft([(x, 0.012, 0.27), (x, 0.012, 0.13), (x, 0.01, 0.07)], [0.064 * w, 0.06 * w, 0.066 * w], boots, 10))
        boot.add(loft([(x, 0.075, 0.062), (x, -0.02, 0.07), (x, -0.13, 0.055), (x, -0.2, 0.042)],
                      [(0.06 * w, 0.055), (0.07 * w, 0.062), (0.066 * w, 0.046), (0.042, 0.028)], boots, 10, up=(1, 0, 0)))
        rig.add(boot, f'foot.{n}')
        rig.add(box((x, -0.055, 0.016), (0.14 * w, 0.29, 0.03), black, 0.012), f'foot.{n}')
        rig.add(torus((x, 0.012, 0.25), 0.066 * w, 0.011, trim, 'Z', 16, 6), f'shin.{n}')
        if mechanical:
            hp = Part()
            hand_parts(Rig_dummy(hp), s, b, w * 1.15, dark, n)
            rig.add(hp, f'hand.{n}')
        else:
            hand_parts(rig, s, b, w, skin, n)
        rig.add(torus((s * 0.414 * b, -0.02, 1.035), 0.045 * w, 0.012, trim, 'Z', 14, 6), f'forearm.{n}')

    # belt + buckle + pouches
    belt = Part().add(torus((0, 0.004, 1.11), 1, 0.12, mat('leather', 0x35271a, 0.6), 'Z', 28, 6))
    belt.xf(Matrix.Translation((0, 0.004, 1.11)) @ Matrix.Diagonal((0.166 * w, 0.114 * w, 0.2, 1)) @ Matrix.Translation((0, -0.004, -1.11)))
    rig.add(belt, 'hips')
    rig.add(box((0, -0.122 * w, 1.11), (0.075, 0.02, 0.05), steel, 0.006), 'hips')
    for sx in (-1, 1):
        rig.add(box((sx * 0.13 * w, -0.09 * w, 1.075), (0.065, 0.05, 0.085), mat('leather', 0x4a3522, 0.7), 0.012), 'hips')

    # ---- head
    helmet, diver = 'helmet' in ex, 'diver' in ex
    head = Part()
    head.add(ball((0, 0.012, 2.035), (0.118, 0.138, 0.148), skin, 16, 12))
    head.add(ball((0, -0.035, 1.968), (0.088, 0.095, 0.075), skin))
    head.add(ball((0, -0.098, 1.935), (0.04, 0.03, 0.03), skin))
    head.add(loft([(0, -0.11, 2.055), (0, -0.138, 2.02), (0, -0.152, 1.995)], [0.012, 0.015, 0.022], skin, 8))
    for s in (-1, 1):
        head.add(loft([(s * 0.012, -0.12, 2.065), (s * 0.05, -0.128, 2.072), (s * 0.095, -0.09, 2.06)], [0.016, 0.018, 0.012], skin, 8))
        head.add(ball((s * 0.072, -0.085, 1.99), (0.03, 0.03, 0.022), skin, 8, 6))
        head.add(ball((s * 0.118, 0.012, 2.01), (0.018, 0.028, 0.038), skin, 8, 6))
    head.add(loft([(0, 0.01, 1.74), (0, 0, 1.86), (0, -0.008, 1.95)], [0.072 * w, 0.058 * w, 0.06], skin, 12))
    rig.skin(remeshed(name + 'h', head, 0.011, 1500, 1), ['neck', 'head'], {'neck': 0.06, 'head': 0.13})
    for s in (-1, 1):
        rig.add(ball((s * 0.046, -0.116, 2.036), (0.026, 0.012, 0.017), black, 10, 6), 'head')
        rig.add(ball((s * 0.046, -0.126, 2.036), 0.0125, glow, 8, 6), 'head')
    rig.add(loft([(-0.04, -0.112, 1.957), (0, -0.128, 1.953), (0.04, -0.112, 1.957)], [0.005, 0.009, 0.005], black, 6), 'head')
    for k in range(5):
        rig.add(box((-0.024 + k * 0.012, -0.124, 1.963), (0.008, 0.006, 0.01 + rng.random() * 0.006), bone_m), 'head')

    hat_m = mat('leather', 0x3a2a1c if name != 'deputy' else 0x6b5a3c, 0.75)
    if helmet and not diver:
        dome = ball((0, 0.012, 2.075), (0.148, 0.168, 0.14), trim, 20, 12)
        for i, p in enumerate(dome.v):
            if p.z < 2.065:
                p.z = 2.065 - (2.065 - p.z) * 0.12
                if p.y > 0:
                    p.z -= 0.075 * min(1, p.y / 0.14)
        rig.add(dome, 'head')
        rig.add(torus((0, 0.012, 2.066), 0.152, 0.013, dark, 'Z', 24, 6).xf(Matrix.Translation((0, .012, 2.066)) @ Matrix.Diagonal((1, 1.12, 1, 1)) @ Matrix.Translation((0, -.012, -2.066))), 'head')
        rig.add(prism([(-0.1, 2.19), (-0.06, 2.245), (0.1, 2.23), (0.14, 2.17), (0.02, 2.2)], 0.024, trim, 0.006), 'head')
        if heavy:
            rig.add(box((0, -0.138, 2.035), (0.21, 0.045, 0.05), dark, 0.014), 'head')
            rig.add(box((0, -0.163, 2.036), (0.165, 0.008, 0.02), glow, 0.003), 'head')
            rig.add(prism([(-0.155, 1.96), (-0.13, 1.91), (-0.04, 1.93), (-0.06, 1.98)], 0.14, dark, 0.012), 'head')
            for s in (-1, 1):
                rig.add(cyl((s * 0.13, 0.0, 2.0), (s * 0.17, 0.0, 2.0), 0.038, dark, 10), 'head')
    elif diver:
        brass = mat('metal', 0xb8863a, 0.35, 0.9)
        rig.add(ball((0, 0.015, 2.03), (0.205, 0.2, 0.2), brass, 20, 14), 'head')
        rig.add(torus((0, -0.182, 2.035), 0.085, 0.022, brass, 'Y', 20, 8), 'head')
        rig.add(ball((0, -0.168, 2.035), (0.078, 0.028, 0.078), mat('plain', 0x123a40, 0.1, 0.5), 16, 8), 'head')
        for s in (-1, 1):
            rig.add(ball((s * 0.033, -0.196, 2.045), 0.012, glow, 8, 6), 'head')
            rig.add(torus((s * 0.198, 0.0, 2.04), 0.045, 0.014, brass, 'X', 14, 6), 'head')
        rig.add(torus((0, 0.01, 1.85), 0.15, 0.035, brass, 'Z', 24, 8), 'chest')
    elif 'hair' in ex:
        hm = mat('cloth', 0xd6d6de, 0.7)
        cap = Part().add(ball((0, 0.03, 2.1), (0.135, 0.15, 0.11), hm)).add(ball((0, -0.06, 2.17), (0.09, 0.085, 0.06), hm))
        cap.add(ball((0, 0.09, 2.04), (0.115, 0.085, 0.1), hm))
        rig.add(remeshed(name + 'hair', cap, 0.013, 500).rough(0.008, 26).rig('head'))
    elif 'crown' not in ex and 'hat' not in ex:
        hm = mat('cloth', rng.choice([0x2a1c12, 0x4a3018, 0x1a1a1a, 0x6a6258]), 0.95)
        cap = Part().add(ball((0, 0.035, 2.095), (0.123, 0.14, 0.1), hm)).add(ball((0, 0.09, 2.03), (0.1, 0.075, 0.09), hm))
        rig.add(remeshed(name + 'hair', cap, 0.013, 420).rough(0.012, 24).rig('head'))
    if 'hat' in ex:
        brim = loft([(0, 0.01, 2.112), (0, 0.01, 2.124)], [(0.25, 0.27), (0.25, 0.27)], hat_m, 24, up=(1, 0, 0))
        for p in brim.v:
            p.z += 0.9 * max(0, abs(p.x) - 0.12) ** 1.6
        rig.add(brim, 'head')
        rig.add(loft([(0, 0.01, 2.11), (0, 0.01, 2.22), (0, 0.01, 2.27), (0, 0.01, 2.258)], [(0.135, 0.155), (0.11, 0.135), (0.085, 0.11), (0.002, 0.002)], hat_m, 20, up=(1, 0, 0)), 'head')
        rig.add(torus((0, 0.01, 2.145), 0.135, 0.012, trim, 'Z', 24, 6).xf(Matrix.Translation((0, .01, 0)) @ Matrix.Diagonal((1, 1.14, 1, 1)) @ Matrix.Translation((0, -.01, 0))), 'head')
    if 'crown' in ex:
        gold = mat('metal', 0xd8aa3c, 0.3, 1.0)
        rig.add(torus((0, 0.012, 2.13), 0.14, 0.022, gold, 'Z', 28, 8), 'head')
        for i in range(8):
            a = i / 8 * math.tau + PI / 8
            rig.add(crystal((0.14 * math.cos(a), 0.012 + 0.14 * math.sin(a), 2.16), 0.026, 0.15 + (i % 2) * 0.08, glow, (math.cos(a) * 0.3, math.sin(a) * 0.3, 1)), 'head')
    if 'scarf' in ex:
        sc = torus((0, -0.005, 1.84), 0.1, 0.038, trim, 'Z', 24, 8).rough(0.012, 20)
        rig.add(sc, 'neck')
        rig.add(sheet([[(0.03, -0.125, 1.82), (0.11, -0.115, 1.82)], [(0.04, -0.17, 1.62), (0.13, -0.162, 1.63)], [(0.05, -0.165, 1.44), (0.13, -0.16, 1.46)]], trim), 'chest')

    # ---- clothing & armour
    chest_y = -0.148 * w
    if 'flannel' in ex:
        stripe = mat('cloth', shade(acc, 0.8), 0.9)
        for z, rx, ry in ((1.3, 0.17 * b, 0.116 * w), (1.44, 0.218 * b, 0.14 * w), (1.57, 0.242 * b, 0.146 * w)):
            t = torus((0, 0, 0), 1, 0.05, stripe, 'Z', 32, 6).xf(Matrix.Translation((0, -0.01, z)) @ Matrix.Diagonal((rx, ry, 0.34, 1)))
            rig.add(t, 'chest' if z > 1.4 else 'spine')
        for x in (-0.09, 0.09):
            rig.add(loft([(x * b, -0.106 * w, 1.16), (x * b, -0.15 * w, 1.45), (x * b, -0.14 * w, 1.6), (x * b, -0.09 * w, 1.72)], (0.02, 0.006), stripe, 6), 'chest')
        for k in range(5):
            rig.add(ball((0, -0.152 * w, 1.24 + k * 0.095), 0.011, bone_m, 8, 4), 'chest')
    if ex & {'flannel', 'hat', 'hollow'}:
        for s in (-1, 1):
            rig.add(prism([(-0.02, 0), (-0.075, -0.075), (-0.04, -0.09), (0.0, -0.02)], 0.075, shirt, 0.008).rot(0.3, s * 0.3, 0).move(s * 0.055, -0.062, 1.79), 'chest')
    if 'hollow' in ex:
        # torn chest revealing the violet-lit hollow inside
        for k, (x, z, h) in enumerate(((0.0, 1.48, 0.2), (-0.045, 1.55, 0.1), (0.05, 1.42, 0.12))):
            rig.add(loft([(x, chest_y - 0.002, z - h / 2), (x + 0.018, chest_y - 0.006, z), (x - 0.008, chest_y + 0.004, z + h / 2)], [0.004, 0.022 if k == 0 else 0.013, 0.003], glow, 6, smooth=False), 'chest')
        for k in range(3):
            for s in (-1, 1):
                rig.add(loft([(s * 0.02, chest_y - 0.004, 1.42 + k * 0.06), (s * 0.085, chest_y - 0.012, 1.44 + k * 0.06), (s * 0.13, chest_y + 0.026, 1.43 + k * 0.06)], [0.008, 0.011, 0.004], bone_m, 6), 'chest')
    if 'tie' in ex:
        white = mat('cloth', 0xe8e6e0, 0.8)
        rig.add(prism([(chest_y - 0.006, 1.76), (chest_y - 0.006, 1.42), (chest_y + 0.02, 1.42), (chest_y + 0.02, 1.76)], 0.11, white, 0.006), 'chest')
        red = mat('cloth', acc, 0.55)
        for dy, z0, z1, wd0, wd1 in ((0.012, 1.67, 1.72, 0.03, 0.05), (0.014, 1.3, 1.67, 0.085, 0.03)):
            rig.add(loft([(0, chest_y - dy, z0), (0, chest_y - dy, z1)], [(wd0 / 2, 0.008), (wd1 / 2, 0.008)], red, 4, up=(1, 0, 0), smooth=False), 'chest')
        for s in (-1, 1):
            rig.add(loft([(s * 0.01, chest_y + 0.02, 1.32), (s * 0.085, chest_y - 0.004, 1.55), (s * 0.1, chest_y + 0.035, 1.72)], (0.035, 0.012), mat('cloth', shade(col, 1.25), 0.8), 8), 'chest')
        rig.add(ball((0.13 * b, chest_y + 0.012, 1.56), 0.017, mat('metal', 0xd8aa3c, 0.3, 1), 8, 6), 'chest')
    if 'armor' in ex or heavy:
        plate = mat('paint' if not mechanical else 'metal', acc if name == 'guard' else shade(col, 1.15), 0.38, 0.6)
        pl = loft([(0, -0.03, 1.36), (0, -0.045, 1.48), (0, -0.045, 1.6), (0, -0.02, 1.71)], [(0.18 * b, 0.12 * w), (0.235 * b, 0.14 * w), (0.25 * b, 0.14 * w), (0.16 * b, 0.1 * w)], plate, 18, up=(1, 0, 0), smooth=False)
        rig.add(pl, 'chest')
        for k in range(3):
            rig.add(box((0, -0.118 * w, 1.31 - k * 0.058), (0.2 * b - k * 0.02, 0.045, 0.048), plate, 0.012), 'spine')
        rig.add(torus((0, -0.19 * w, 1.55), 0.045, 0.012, dark, 'Y', 16, 6), 'chest')
        rig.add(ball((0, -0.182 * w, 1.55), (0.036, 0.018, 0.036), glow, 12, 8), 'chest')
        for s, n in ((-1, 'R'), (1, 'L')):
            rig.add(ball((s * 0.137 * w, -0.065 * w, 0.565), (0.06 * w, 0.042, 0.078), plate, 10, 8), f'shin.{n}')
            rig.add(loft([(s * 0.138 * w, -0.035, 0.47), (s * 0.14 * w, -0.04, 0.25)], [(0.062 * w, 0.045), (0.048 * w, 0.04)], plate, 8, smooth=False), f'shin.{n}')
            rig.add(loft([(s * 0.375 * b, -0.01, 1.28), (s * 0.41 * b, -0.02, 1.07)], [0.07 * w, 0.052 * w], plate, 8, smooth=False), f'forearm.{n}')
    if 'shoulders' in ex:
        for s, n in ((-1, 'R'), (1, 'L')):
            for k in range(3):
                d = ball((s * (0.29 * b + k * 0.022), 0, 1.71 - k * 0.055), (0.135 * w - k * 0.008, 0.14 * w - k * 0.008, 0.085 * w), trim if k != 1 else dark, 16, 10)
                for p in d.v:
                    z0 = 1.71 - k * 0.055
                    if p.z < z0:
                        p.z = z0 - (z0 - p.z) * 0.25
                rig.add(d, f'uparm.{n}')
            if boss or b > 1.4:
                rig.add(crystal((s * 0.33 * b, 0, 1.77), 0.03, 0.17, steel, (s * 0.6, 0, 1)), f'uparm.{n}')
            rig.add(rivets([(s * (0.29 * b + 0.09 * w * math.cos(a)), -0.12 * w * math.sin(a), 1.715) for a in (0.5, 1.2, 1.9, 2.6)], 0.011, steel), f'uparm.{n}')
    if 'spikes' in ex:
        for i in range(5):
            rig.add(loft([((i - 2) * 0.075 * b, 0.11 * w, 1.62 - abs(i - 2) * 0.03), ((i - 2) * 0.11 * b, 0.23 * w, 1.73 - abs(i - 2) * 0.03), ((i - 2) * 0.13 * b, 0.27 * w, 1.87 - abs(i - 2) * 0.04)], [0.036, 0.022, 0.002], bone_m if not heavy else trim, 7), 'chest')
        for k in range(3):
            rig.add(crystal((0, 0.13 * w, 1.46 - k * 0.11), 0.024, 0.15, bone_m, (0, 1, 0.5)), 'spine')
    if ex & {'coat', 'robe'}:
        cm = shirt if 'coat' in ex else trim
        for part_side in (-1, 1):
            rows = []
            for z, rx, ry in ((1.13, 0.172, 0.122), (0.9, 0.22, 0.16), (0.66, 0.25, 0.19), (0.45 if 'coat' in ex else 0.22, 0.28, 0.21)):
                rows.append([(math.sin(a) * rx * w * part_side, -math.cos(a) * ry * w, z + 0.012 * math.sin(a * 7) * (1.1 - z)) for a in [0.22 + k * (PI - 0.22) / 9 for k in range(10)]])
            rig.skin(sheet(rows, cm, 0.007), ['hips', 'thigh.R' if part_side < 0 else 'thigh.L'], {'hips': 0.2, f'thigh.R': 0.13, f'thigh.L': 0.13}, 3.0)
    if ex & {'cape', 'cloak'}:
        cm = mat('cloth', acc if name != 'galegunner' else shade(col, 0.7), 0.85)
        rows = []
        for i in range(8):
            t = i / 7
            z = 1.73 - t * (1.45 if 'cape' in ex else 1.1)
            wd = (0.25 + 0.2 * t) * b
            rows.append([(u * wd, 0.125 * w + 0.1 * t + 0.03 * math.sin(u * 9) * t + (1 - u * u) * 0.04, z + (0.05 * rng.random() if i == 7 else 0)) for u in [k / 5 - 1 for k in range(11)]])
        rig.skin(sheet(rows, cm, 0.012), ['chest', 'cape'], {'chest': 0.13, 'cape': 0.2}, 4.0)
        for s in (-1, 1):
            rig.add(ball((s * 0.21 * b, 0.02, 1.76), 0.032, mat('metal', 0xd8aa3c, 0.3, 1), 10, 8), 'chest')
    if 'jets' in ex:
        rig.add(box((0, 0.22 * w, 1.52), (0.34 * b, 0.14, 0.34), dark, 0.03), 'chest')
        for s in (-1, 1):
            x = s * 0.17 * b
            rig.add(cyl((x, 0.29 * w, 1.34), (x, 0.29 * w, 1.72), 0.075, trim, 14), 'chest')
            rig.add(cyl((x, 0.29 * w, 1.22), (x, 0.29 * w, 1.34), 0.09, dark, 14, r2=0.055), 'chest')
            rig.add(crystal((x, 0.29 * w, 1.22), 0.055, 0.28, mat('plain', 0xffa040, 0.3, 0, 4), (0, 0, -1)), 'chest')
    if 'hazsuit' in ex or 'cryotank' in ex or 'diver' in ex:
        tank = mat('paint', acc if 'hazsuit' in ex else (0x3a6a7a if 'cryotank' in ex else 0x8a6a3a), 0.45, 0.6)
        rig.add(box((0, 0.155 * w, 1.47), (0.3, 0.07, 0.34), dark, 0.02), 'chest')
        for s in (-1, 1):
            rig.add(cyl((s * 0.092, 0.24 * w, 1.27), (s * 0.092, 0.24 * w, 1.68), 0.076, tank, 14), 'chest')
            rig.add(ball((s * 0.092, 0.24 * w, 1.68), (0.074, 0.074, 0.045), tank, 14, 8), 'chest')
            rig.add(cyl((s * 0.092, 0.24 * w, 1.71), (s * 0.092, 0.24 * w, 1.76), 0.022, steel, 8), 'chest')
            rig.add(loft([(s * 0.092, 0.24, 1.75), (s * 0.2, 0.14, 1.82), (s * 0.13, -0.06, 1.84), (s * 0.06, -0.1, 1.92)], 0.017, black, 8), 'chest')
        rig.add(box((0, chest_y - 0.012, 1.55), (0.15, 0.035, 0.09), dark, 0.01), 'chest')
        for k in range(3):
            rig.add(box((-0.04 + k * 0.04, chest_y - 0.032, 1.55), (0.022, 0.006, 0.022), glow, 0.002), 'chest')
    if 'ice' in ex:
        ice = mat('crystal', mix(glow_c, 0xffffff, 0.45), 0.12, 0.25, 0.35)
        for s, n in ((-1, 'R'), (1, 'L')):
            for k in range(5):
                rig.add(crystal((s * (0.25 * b + k * 0.028), rng.uniform(-0.05, 0.08), 1.7), 0.022 + rng.random() * 0.028, 0.14 + rng.random() * 0.24, ice, (s * (0.25 + k * 0.18), rng.uniform(-0.2, 0.4), 1)), 'chest' if k < 2 else f'uparm.{n}')
    if 'crystalarm' in ex:
        ice = mat('crystal', glow_c, 0.12, 0.3, 0.8)
        for s, n in ((-1, 'R'), (1, 'L')):
            for k in range(7):
                z = 1.3 - k * 0.043
                rig.add(crystal((s * (0.37 * b + k * 0.008), rng.uniform(-0.03, 0.03), z), 0.02 + rng.random() * 0.022, 0.1 + rng.random() * 0.14, ice, (s, rng.uniform(-0.5, 0.5), rng.uniform(-0.2, 0.8))), f'forearm.{n}')
    if 'cannon' in ex:
        x = -0.41 * b
        rig.add(cyl((x, -0.02, 1.32), (x, -0.03, 0.92), 0.105 * w, dark, 16), 'forearm.R')
        rig.add(cyl((x, -0.03, 0.95), (x, -0.035, 0.72), 0.085 * w, trim, 16), 'forearm.R')
        for k in range(4):
            rig.add(torus((x, -0.03, 1.24 - k * 0.09), 0.11 * w, 0.014, steel, 'Z', 20, 6), 'forearm.R')
        rig.add(torus((x, -0.035, 0.72), 0.07 * w, 0.022, steel, 'Z', 20, 8), 'forearm.R')
        rig.add(ball((x, -0.035, 0.73), (0.055 * w, 0.055 * w, 0.02), glow, 14, 8), 'forearm.R')
    if 'aura' in ex:
        for i in range(4):
            a = i / 4 * math.tau
            p = (math.cos(a) * 0.85, math.sin(a) * 0.85, 1.25 + 0.22 * (i % 2))
            rig.add(crystal(p, 0.055, 0.2, glow), f'orb{i}')

    prop = next((p for p in ['pitchfork', 'revolverprop', 'rifle', 'longrifle', 'carbine', 'wrench', 'iceaxe', 'shardstaff', 'harpoon', 'scythe', 'spear'] if p in ex), None)
    if prop:
        held_weapon(rig, prop, b, {'dark': dark, 'wood': wood, 'glow': glow, 'steel': steel})
    return rig, prop, 'cannon' in ex


class Rig_dummy:
    """collects parts so a hand can be re-bound"""

    def __init__(self, p):
        self.p = p

    def add(self, part, bone=None):
        self.p.add(part)


def orbit(d, t, r=0.85, z=1.25):
    for i in range(4):
        a0 = i / 4 * math.tau
        a = a0 + t * math.tau * 0.25
        d[f'@orb{i}'] = (math.cos(a) * r - math.cos(a0) * r, math.sin(a) * r - math.sin(a0) * r, math.sin(t * math.tau + i) * 0.07)


def animate_biped(rig, prop, cannon, ranged, aura):
    thrust = prop in ('pitchfork', 'harpoon', 'spear')
    twohand = prop in ('rifle', 'longrifle', 'carbine')

    def base(t):
        br = math.sin(t * math.tau)
        d = {'chest': (0.025 * br, 0, 0), 'head': (0.02 * math.sin(t * math.tau + 1), 0, 0.09 * math.sin(t * math.tau)),
             'uparm.R': (-0.05 - 0.02 * br, 0.04, 0), 'uparm.L': (-0.05 - 0.02 * br, -0.04, 0),
             'forearm.R': (-0.18, 0, 0), 'forearm.L': (-0.2, 0, 0), 'hand.R': (0.23, 0, 0), 'cape': (0.04 * br, 0, 0),
             '@hips': (0, 0, 0.006 * br)}
        if prop in ('spear', 'shardstaff'):
            d.update({'uparm.R': (-0.25, 0.06, 0), 'forearm.R': (-0.5, 0, 0), 'hand.R': (-0.75, 0, 0)})
        if prop == 'scythe':
            d.update({'uparm.R': (-0.4, 0.05, 0), 'forearm.R': (-0.55, 0, 0), 'hand.R': (-0.6, 0, 0)})
        if twohand:
            d.update({'uparm.R': (-0.3, 0.05, 0), 'forearm.R': (-0.75, 0, 0.15), 'hand.R': (1.0, 0, -0.05), 'uparm.L': (-0.6, -0.05, -0.35), 'forearm.L': (-0.9, 0, -0.35)})
        return d

    def idle(t):
        d = base(t)
        if aura:
            orbit(d, t)
        return d

    def walk(t):
        p = t * math.tau
        d = base(t)
        for s, n, ph in ((-1, 'R', 0), (1, 'L', PI)):
            sw = math.sin(p + ph)
            lift = max(0, math.cos(p + ph))
            d[f'thigh.{n}'] = (-0.55 * sw - 0.1 * lift, 0, 0)
            d[f'shin.{n}'] = (1.0 * lift ** 1.4 + 0.08, 0, 0)
            d[f'foot.{n}'] = (0.35 * sw - 0.5 * lift ** 1.4, 0, 0)
        if not twohand and prop not in ('spear', 'shardstaff', 'scythe'):
            d['uparm.L'] = (0.42 * math.sin(p), -0.05, 0)
            d['forearm.L'] = (-0.35 - 0.15 * math.sin(p), 0, 0)
            if not prop and not cannon:
                d['uparm.R'] = (-0.42 * math.sin(p), 0.05, 0)
        d['@hips'] = (0.02 * math.sin(p), 0, 0.035 * abs(math.cos(p)) - 0.03)
        d['hips'] = (0, 0, 0.08 * math.sin(p))
        d['spine'] = (0.07, 0, -0.07 * math.sin(p))
        d['chest'] = (0.04, 0, -0.08 * math.sin(p))
        d['cape'] = (0.3 + 0.08 * math.sin(p * 2), 0, 0)
        if aura:
            orbit(d, t)
        return d

    def attack(t):
        d = base(0)
        if ranged:
            e = ss(0, 0.3, t) * (1 - ss(0.8, 1, t))
            kick = ss(0.48, 0.54, t) * (1 - ss(0.56, 0.75, t))
            L = lambda k, to: tuple(a * (1 - e) + c * e for a, c in zip(d.get(k, (0, 0, 0)), to))
            d['uparm.R'] = L('uparm.R', (-1.38 - 0.18 * kick, 0.03, 0.12))
            d['forearm.R'] = L('forearm.R', (-0.14 - 0.3 * kick, 0, 0))
            d['hand.R'] = L('hand.R', (1.52, 0, -0.12))
            d['uparm.L'] = L('uparm.L', (-1.2, 0, -0.62 if not cannon else 0.1))
            d['forearm.L'] = L('forearm.L', (-0.35, 0, -0.35 if not cannon else 0))
            d['chest'] = (-0.08 * kick, 0, -0.12 * e if twohand else 0)
            d['head'] = (0.06 * e, 0, 0.08 * e)
            d['@hips'] = (0, 0.03 * kick, -0.04 * e)
            d['thigh.L'] = (-0.25 * e, 0, 0)
            d['shin.L'] = (0.3 * e, 0, 0)
            d['thigh.R'] = (0.15 * e, 0, 0)
        else:
            up = ss(0, 0.4, t)
            hit = ss(0.4, 0.52, t)
            back = ss(0.72, 1, t)
            strike = hit * (1 - back)
            wind = up * (1 - hit)
            if thrust:
                d['uparm.R'] = (0.55 * wind - 1.05 * strike - 0.1, 0.08, 0)
                d['forearm.R'] = (-1.15 * wind - 0.25 * strike - 0.2, 0, 0)
                d['hand.R'] = (0.75 * wind + 1.3 * strike + 0.25, 0, 0)
                d['uparm.L'] = (-0.75 * wind - 1.25 * strike, 0, -0.55 * (wind + strike))
                d['forearm.L'] = (-0.6 * wind - 0.2 * strike, 0, -0.3)
                d['chest'] = (-0.12 * wind + 0.3 * strike, 0, -0.45 * wind + 0.15 * strike)
            elif prop == 'scythe':
                d['uparm.R'] = (-1.25 * (wind + strike), 0.6 * wind - 0.2 * strike, -1.0 * wind + 1.0 * strike)
                d['forearm.R'] = (-0.5, 0, 0)
                d['hand.R'] = (1.4 * (wind + strike), 0, -0.5 * wind + 0.5 * strike)
                d['uparm.L'] = (-1.1 * (wind + strike), 0, -0.7)
                d['chest'] = (0.2 * strike, 0, -0.7 * wind + 0.7 * strike)
            else:
                d['uparm.R'] = (-2.75 * wind - 0.75 * strike - 0.05, 0.2 * wind, 0)
                d['forearm.R'] = (-1.0 * wind - 0.2 * strike - 0.2, 0, 0)
                d['hand.R'] = (0.5 * wind + 0.9 * strike + 0.2, 0, 0)
                d['uparm.L'] = (-1.9 * wind - 0.7 * strike, -0.25 * wind, 0)
                d['forearm.L'] = (-0.8 * wind - 0.3, 0, 0)
                d['chest'] = (-0.22 * wind + 0.45 * strike, 0, 0.25 * strike)
            d['spine'] = (0.2 * strike, 0, 0)
            d['head'] = (-0.15 * strike, 0, 0)
            d['thigh.L'] = (-0.5 * strike, 0, 0)
            d['shin.L'] = (0.45 * strike, 0, 0)
            d['thigh.R'] = (0.3 * strike, 0, 0)
            d['@hips'] = (0, -0.1 * strike, -0.07 * strike)
        if aura:
            orbit(d, t * 0.5, 0.85 + 0.3 * math.sin(t * PI))
        return d

    def die(t):
        k = ss(0.12, 0.85, t) ** 1.5
        hitk = ss(0, 0.2, t)
        buckle = ss(0, 0.45, t) * (1 - ss(0.6, 1, t))
        d = {'root': (-1.53 * k, 0, 0.18 * k), '@root': (0, 0, 0.13 * k),
             'chest': (-0.35 * hitk * (1 - k), 0.12 * k, 0.2 * hitk * (1 - k)), 'head': (-0.5 * hitk + 0.65 * ss(0.8, 1, t), 0, 0.5 * k),
             'uparm.R': (-1.6 * hitk * (1 - k * 0.8), 0.9 * k, 0), 'uparm.L': (-1.1 * hitk * (1 - k * 0.8), -1.1 * k, 0),
             'forearm.R': (-0.7 * hitk, 0, 0), 'forearm.L': (-0.5 * hitk, 0, 0),
             'thigh.R': (-0.8 * buckle - 0.1 * k, 0.12 * k, 0), 'thigh.L': (-0.45 * buckle, -0.16 * k, 0),
             'shin.R': (1.4 * buckle + 0.15 * k, 0, 0), 'shin.L': (0.9 * buckle, 0, 0), 'cape': (-0.15 * k, 0, 0)}
        return d

    rig.animate('idle', 60, idle, 4)
    rig.animate('walk', 26, walk, 2)
    rig.animate('attack', 30, attack, 2)
    rig.animate('die', 30, die, 2)


def make_biped(name, look, ranged, boss):
    ex = set(look['extras'])
    b = look.get('bulk') or 1
    if 'aura' in ex:
        orig = biped_bones
        def with_orbs(bb, ww):
            out = orig(bb, ww)
            for i in range(4):
                a = i / 4 * math.tau
                p = (math.cos(a) * 0.85, math.sin(a) * 0.85, 1.25 + 0.22 * (i % 2))
                out.append((f'orb{i}', p, (p[0], p[1], p[2] + 0.15), 'root'))
            return out
        globals()['biped_bones'] = with_orbs
        try:
            rig, prop, cannon = build_biped(name, look, boss)
        finally:
            globals()['biped_bones'] = orig
    else:
        rig, prop, cannon = build_biped(name, look, boss)
    rig.finish(name)
    animate_biped(rig, prop, cannon, ranged, 'aura' in ex)


# ====================================================================== BEASTS
def make_beast(name, look):
    ex = set(look['extras'])
    col, acc, glow_c = look['color'], look['accent'], look['glow']
    rng = random.Random(hash_s(name))
    kind = 'hare' if name in ('jackalope', 'ringhopper') else 'bull' if name == 'bull' else 'canine'
    fur = mat('leather' if kind == 'bull' else 'cloth', col, 0.9)
    belly = mat('cloth', mix(col, 0xe8e0d0, 0.4) if kind != 'bull' else shade(col, 0.75), 0.92)
    hornm = mat('wood' if 'antlers' in ex else 'skin', acc if name != 'voidhound' else 0x5a3a8a, 0.5)
    nose = mat('leather', 0x1c1412, 0.45)
    glow = mat('plain', glow_c, 0.3, 0, 3)
    tooth = mat('skin', 0xe6dcc0, 0.35)

    heavy = kind == 'bull'
    hare = kind == 'hare'
    zb = 0.6 if hare else 0.72 if heavy else 0.68
    head = V((0, -0.62 if not heavy else -0.7, 0.88 if not heavy else 0.82))
    lx = 0.19 if not heavy else 0.26
    fy, ry = (-0.3, 0.34) if not heavy else (-0.34, 0.42)

    bones = [('root', (0, 0, 0), (0, 0, 0.2), None), ('body', (0, 0.2, zb), (0, -0.05, zb), 'root'),
             ('chest', (0, -0.05, zb), (0, -0.36, zb + 0.04), 'body'), ('neck', (0, -0.36, zb + 0.05), tuple(head), 'chest'),
             ('head', tuple(head), (head.x, head.y - 0.32, head.z - 0.06), 'neck'),
             ('jaw', (0, head.y - 0.04, head.z - 0.08), (0, head.y - 0.3, head.z - 0.16), 'head'),
             ('tail1', (0, 0.46, zb + 0.06), (0, 0.68, zb + 0.12), 'body'), ('tail2', (0, 0.68, zb + 0.12), (0, 0.9, zb + 0.08), 'tail1')]
    for nm, x, y, par in (('fr', -lx, fy, 'chest'), ('fl', lx, fy, 'chest'), ('br', -lx, ry, 'body'), ('bl', lx, ry, 'body')):
        back = nm[0] == 'b'
        knee = (x, y + (0.1 if back else 0.0), 0.3)
        bones += [(f'{nm}1', (x, y, zb - 0.02), knee, par), (f'{nm}2', knee, (x, y - (0.02 if back else 0.04), 0.06), f'{nm}1'),
                  (f'{nm}3', (x, y - (0.02 if back else 0.04), 0.06), (x, y - 0.15, 0.03), f'{nm}2')]
    rig = Rig(bones)

    body = Part()
    if heavy:
        body.add(loft([(0, 0.56, zb + 0.02), (0, 0.35, zb + 0.02), (0, 0.08, zb - 0.02), (0, -0.2, zb + 0.06), (0, -0.42, zb + 0.06)],
                      [(0.13, 0.15), (0.29, 0.27), (0.29, 0.29), (0.38, 0.38), (0.2, 0.25)], fur, 16, up=(1, 0, 0)))
        body.add(ball((0, -0.17, zb + 0.29), (0.25, 0.25, 0.2), fur))
        body.add(loft([(0, -0.3, zb + 0.1), tuple(head + V((0, 0.08, 0.02)))], [0.25, 0.15], fur, 12))
    else:
        w = 1.0 if not hare else 1.12
        body.add(loft([(0, 0.48, zb + 0.02), (0, 0.32, zb + 0.04), (0, 0.06, zb), (0, -0.2, zb), (0, -0.4, zb + 0.06)],
                      [(0.09, 0.11), (0.2 * w, 0.22 * w), (0.15 * w, 0.17 * w), (0.21, 0.245), (0.11, 0.14)], fur, 16, up=(1, 0, 0)))
        body.add(loft([(0, -0.3, zb + 0.08), tuple(head + V((0, 0.06, 0.0)))], [0.14, 0.085], fur, 12))
    for nm, x, y in (('fr', -lx, fy), ('fl', lx, fy), ('br', -lx, ry), ('bl', lx, ry)):
        back = nm[0] == 'b'
        s = -1 if x < 0 else 1
        th = (0.15 if hare and back else 0.14 if heavy else 0.105)
        body.add(ball((x * 0.85, y, zb - 0.06), (th * 0.75, th * 1.15 if back else th, th * 1.35), fur))
        body.add(loft([(x * 0.85, y, zb - 0.02), (x, y + (0.07 if back else 0), 0.46), (x, y + (0.1 if back else 0), 0.3), (x, y - (0.02 if back else 0.035), 0.09)],
                      [th * 0.8, th * 0.55, 0.05 if not heavy else 0.072, 0.036 if not heavy else 0.06], fur, 9))
    rad = {'body': 0.24, 'chest': 0.27, 'neck': 0.14, 'tail1': 0.06, 'tail2': 0.05}
    for nm in ('fr', 'fl', 'br', 'bl'):
        rad.update({f'{nm}1': 0.085, f'{nm}2': 0.055, f'{nm}3': 0.05})
    rig.skin(remeshed(name + 'b', body, 0.024, 3200), [b for b in rad], rad, 4.5)

    hp = Part()
    hy, hz = head.y, head.z
    if heavy:
        hp.add(ball((0, hy, hz), (0.17, 0.17, 0.165), fur))
        hp.add(loft([(0, hy - 0.04, hz), (0, hy - 0.2, hz - 0.06), (0, hy - 0.3, hz - 0.11)], [(0.12, 0.11), (0.085, 0.08), (0.095, 0.072)], fur, 12, up=(1, 0, 0)))
    else:
        hp.add(ball((0, hy, hz), (0.125, 0.135, 0.12), fur))
        mz = 0.2 if hare else 0.33
        hp.add(loft([(0, hy - 0.04, hz - 0.01), (0, hy - mz * 0.66, hz - 0.035), (0, hy - mz, hz - 0.045)], [(0.085, 0.08), (0.056, 0.05), (0.036, 0.03)], fur, 12, up=(1, 0, 0)))
    rig.skin(remeshed(name + 'h', hp, 0.015, 1100, 1), ['head'], {'head': 0.15})
    tip = hy - (0.31 if heavy else 0.2 if hare else 0.33)
    tz = hz - (0.11 if heavy else 0.045)
    rig.add(ball((0, tip - 0.015, tz + 0.012), (0.07 if heavy else 0.03, 0.028, 0.045 if heavy else 0.022), nose, 10, 8), 'head')
    if heavy:
        for s in (-1, 1):
            rig.add(ball((s * 0.04, tip - 0.035, tz + 0.015), 0.018, glow, 8, 6), 'head')
        rig.add(torus((0, tip - 0.015, tz - 0.035), 0.05, 0.01, mat('metal', 0xd8aa3c, 0.3, 1), 'Y', 18, 6), 'head')
    rig.add(loft([(0, hy - 0.06, hz - 0.085), (0, tip + 0.04, tz - 0.055)], [(0.07, 0.03), (0.028, 0.018)], belly, 8, up=(1, 0, 0)), 'jaw')
    for s in (-1, 1):
        ex_ = 0.115 if heavy else 0.078
        rig.add(ball((s * ex_, hy - (0.11 if heavy else 0.095), hz + 0.045), 0.024 if heavy else 0.02, glow, 10, 8), 'head')
        rig.add(loft([(s * ex_ * 0.5, hy - 0.14, hz + 0.075), (s * ex_ * 1.25, hy - 0.08, hz + 0.085)], [0.02, 0.014], fur, 6), 'head')
        if not heavy and not hare:
            for k in range(3):
                rig.add(crystal((s * (0.032 - k * 0.004), tip + 0.04 + k * 0.035, tz - 0.022), 0.01, 0.05, tooth, (0, 0, -1)), 'head')
    if hare:
        rig.add(box((0, tip + 0.015, tz - 0.045), (0.035, 0.012, 0.045), tooth, 0.004), 'head')

    if 'ears' in ex or kind != 'hare':
        long = hare
        for s in (-1, 1):
            if long:
                path = [(s * 0.06, hy + 0.03, hz + 0.09), (s * 0.09, hy + 0.09, hz + 0.25), (s * 0.12, hy + 0.19, hz + 0.45)]
                rig.add(loft(path, [(0.03, 0.015), (0.055, 0.018), (0.008, 0.004)], fur, 10, up=(1, 0, 0)), 'head')
                rig.add(loft([(p[0], p[1] - 0.014, p[2]) for p in path], [(0.012, 0.004), (0.033, 0.006), (0.004, 0.002)], mat('skin', 0xc08878, 0.7), 8, up=(1, 0, 0)), 'head')
            else:
                rig.add(loft([(s * 0.085, hy + 0.03, hz + 0.09), (s * 0.115, hy + 0.05, hz + 0.19), (s * 0.14, hy + 0.08, hz + 0.27)], [(0.05, 0.02), (0.03, 0.013), (0.002, 0.002)], fur, 8, up=(1, 0, 0)), 'head')
    if 'antlers' in ex:
        for s in (-1, 1):
            main = [(s * 0.075, hy - 0.02, hz + 0.1), (s * 0.15, hy - 0.01, hz + 0.24), (s * 0.27, hy + 0.04, hz + 0.34), (s * 0.3, hy - 0.04, hz + 0.47)]
            rig.add(loft(main, [0.027, 0.022, 0.016, 0.003], hornm, 8), 'head')
            rig.add(loft([main[1], (s * 0.16, hy - 0.11, hz + 0.33), (s * 0.15, hy - 0.14, hz + 0.41)], [0.016, 0.011, 0.002], hornm, 6), 'head')
            rig.add(loft([main[2], (s * 0.37, hy + 0.08, hz + 0.45)], [0.013, 0.002], hornm, 6), 'head')
    if 'horns' in ex:
        for s in (-1, 1):
            if heavy:
                path = [(s * 0.12, hy + 0.0, hz + 0.1), (s * 0.3, hy + 0.01, hz + 0.14), (s * 0.43, hy - 0.08, hz + 0.21), (s * 0.45, hy - 0.2, hz + 0.33)]
                rig.add(loft(path, [0.06, 0.047, 0.03, 0.003], hornm, 10), 'head')
            else:
                path = [(s * 0.07, hy + 0.03, hz + 0.1), (s * 0.13, hy + 0.12, hz + 0.2), (s * 0.15, hy + 0.25, hz + 0.2), (s * 0.14, hy + 0.3, hz + 0.12)]
                rig.add(loft(path, [0.038, 0.028, 0.017, 0.002], hornm, 8), 'head')
    spik = mat('crystal', glow_c if name in ('ringhopper', 'voidhound') else mix(acc, 0x606060, 0.3), 0.3, 0.2, 0.5 if name in ('ringhopper', 'voidhound') else 0)
    if 'spikes' in ex:
        for i in range(8):
            y = -0.3 + i * 0.105
            z = zb + (0.4 if heavy and i < 3 else 0.29 if heavy else 0.2 - abs(i - 2) * 0.012)
            rig.add(crystal((0, y, z), 0.028 if not heavy else 0.04, 0.17 - i * 0.008, spik, (0, 0.55, 1), sides=5), 'chest' if i < 4 else 'body')
    # fur mane / ruff
    if not heavy or True:
        for i in range(90 if not heavy else 60):
            u = rng.uniform(-1, 1)
            y = rng.uniform(-0.42, -0.1 if heavy else 0.35)
            rr = (0.36 if y < -0.1 else 0.28) if heavy else (0.19 if y < -0.1 else 0.16)
            a = u * 1.3
            p = V((math.sin(a) * rr * 0.93, y, zb + math.cos(a) * rr * 0.98 + (0.08 if heavy else 0.0)))
            rig.add(loft([p - V((0, 0.02, 0.01)), p + V((math.sin(a) * 0.035, 0.085, math.cos(a) * 0.02))], [0.016, 0.001], fur if i % 4 else belly, 3, cap=False), 'chest' if y < -0.02 else 'body')
    if hare:
        rig.add(lumpy_ball((0, 0.55, zb + 0.09), (0.1, 0.1, 0.1), mat('cloth', 0xf0ece4, 0.95), 3, 0.05, 2, True), 'tail1')
    elif heavy:
        rig.add(loft([(0, 0.54, zb + 0.14), (0, 0.66, zb - 0.05), (0, 0.69, zb - 0.3)], [0.036, 0.022, 0.018], fur, 8), 'tail1')
        rig.add(lumpy_ball((0, 0.69, zb - 0.37), (0.045, 0.045, 0.1), nose, 4, 0.08, 2), 'tail1')
    else:
        rig.skin(remeshed(name + 't', loft([(0, 0.44, zb + 0.05), (0, 0.6, zb + 0.11), (0, 0.75, zb + 0.12), (0, 0.92, zb + 0.06)], [0.05, 0.085, 0.07, 0.008], fur, 12), 0.02, 420), ['tail1', 'tail2'], {'tail1': 0.07, 'tail2': 0.07})
    for nm, x, y in (('fr', -lx, fy), ('fl', lx, fy), ('br', -lx, ry), ('bl', lx, ry)):
        back = nm[0] == 'b'
        py = y - (0.06 if back else 0.075)
        if heavy:
            rig.add(cyl((x, py + 0.025, 0.11), (x, py, 0.0), 0.068, mat('skin', 0x2a211c, 0.35), 12, r2=0.088), f'{nm}3')
            rig.add(box((x, py - 0.08, 0.035), (0.012, 0.035, 0.07), nose), f'{nm}3')
        else:
            rig.add(ball((x, py, 0.042), (0.058, 0.085, 0.042), fur, 10, 8), f'{nm}3')
            for k in (-1, 0, 1):
                rig.add(crystal((x + k * 0.03, py - 0.075, 0.03), 0.009, 0.05, tooth, (0, -1, -0.4)), f'{nm}3')
    rig.finish(name)

    def idle(t):
        p = t * math.tau
        return {'chest': (0.02 * math.sin(p), 0, 0), 'neck': (0.05 * math.sin(p), 0, 0), 'head': (0.04 * math.sin(p * 2), 0, 0.2 * math.sin(p)),
                'jaw': (0.08 + 0.06 * math.sin(p * 2), 0, 0), 'tail1': (0, 0, 0.3 * math.sin(p)), 'tail2': (0, 0, 0.35 * math.sin(p - 0.8))}

    def walk(t):
        p = t * math.tau
        d = {}
        phases = {'fr': 0, 'fl': 0.35, 'br': PI, 'bl': PI + 0.35} if hare else {'fr': 0, 'fl': PI, 'br': PI, 'bl': 0}
        for nm, ph in phases.items():
            sw, lift = math.sin(p + ph), max(0, math.cos(p + ph))
            back = nm[0] == 'b'
            d[f'{nm}1'] = (-(0.75 if hare else 0.55) * sw - 0.15 * lift, 0, 0)
            d[f'{nm}2'] = ((-0.7 if back else 1.15) * lift, 0, 0)
            d[f'{nm}3'] = (0.5 * lift, 0, 0)
        d['@body'] = (0, 0, (0.09 * abs(math.sin(p)) if hare else 0.028 * abs(math.cos(p))))
        d['body'] = (0.09 * math.sin(p + 0.6) if hare else 0.02 * math.sin(p * 2), 0, 0)
        d['neck'] = (0.07 * math.sin(p * 2), 0, 0)
        d['tail1'] = (0.2 * math.sin(p * 2), 0, 0.2 * math.sin(p))
        d['tail2'] = (0.25 * math.sin(p * 2 - 1), 0, 0)
        d['jaw'] = (0.15, 0, 0)
        return d

    def attack(t):
        crouch = ss(0, 0.38, t) * (1 - ss(0.4, 0.52, t))
        lunge = ss(0.4, 0.54, t) * (1 - ss(0.72, 1, t))
        d = {'@body': (0, -0.16 * lunge, -0.11 * crouch + 0.13 * lunge * (0 if heavy else 1)),
             'body': (0.14 * crouch - 0.3 * lunge * (-0.5 if heavy else 1), 0, 0), 'neck': (0.35 * crouch - 0.15 * lunge + (0.45 * lunge if heavy else 0), 0, 0),
             'head': (0.3 * crouch - 0.25 * lunge + (0.35 * lunge if heavy else 0), 0, 0), 'jaw': (0.65 * lunge + 0.2 * crouch, 0, 0),
             'tail1': (-0.4 * lunge, 0, 0)}
        for nm in ('fr', 'fl'):
            d[f'{nm}1'] = (0.35 * crouch - 1.0 * lunge, 0, 0)
            d[f'{nm}2'] = (0.65 * crouch + 0.2 * lunge, 0, 0)
        for nm in ('br', 'bl'):
            d[f'{nm}1'] = (-0.45 * crouch + 0.85 * lunge, 0, 0)
            d[f'{nm}2'] = (-0.55 * crouch + 0.35 * lunge, 0, 0)
        return d

    def die(t):
        k = ss(0.1, 0.8, t)
        twitch = math.sin(t * 40) * (1 - t) * k
        d = {'root': (0, 1.5 * k, 0), '@root': (0, 0, (0.3 if heavy else 0.2) * k), 'neck': (-0.4 * k, 0, 0), 'head': (-0.3 * k, 0.2 * k, 0), 'jaw': (0.6 * k, 0, 0),
             'tail1': (-0.3 * k, 0, 0)}
        for i, nm in enumerate(('fr', 'fl', 'br', 'bl')):
            d[f'{nm}1'] = ((0.6 if i > 1 else -0.6) * k + 0.2 * twitch, 0, 0)
            d[f'{nm}2'] = (0.5 * k * (1 if i < 2 else -1), 0, 0)
        return d

    rig.animate('idle', 60, idle, 4)
    rig.animate('walk', 18, walk, 1)
    rig.animate('attack', 30, attack, 2)
    rig.animate('die', 30, die, 2)


# ====================================================================== CRAWLERS
def make_crawler(name, look):
    col, acc, glow_c = look['color'], look['accent'], look['glow']
    rng = random.Random(hash_s(name))
    crab = name == 'brinecrab'
    lurk = name == 'lurker'
    ice = name == 'icemite'
    shell = mat('ice' if ice else 'chitin', col, 0.18 if ice or lurk else 0.36, 0.25)
    shell2 = mat('chitin', acc if not (lurk or crab) else shade(col, 1.5), 0.45, 0.15)
    joint = mat('skin', shade(col, 0.65) if not ice else 0x7fb0bc, 0.55)
    glow = mat('plain', glow_c, 0.3, 0, 3)
    fang = mat('skin', 0xd8ccb0, 0.3)
    bones = [('root', (0, 0, 0), (0, 0, 0.15), None), ('body', (0, 0.08, 0.3), (0, -0.14, 0.3), 'root'),
             ('abdomen', (0, 0.1, 0.32), (0, 0.56, 0.4), 'body'), ('head', (0, -0.16, 0.3), (0, -0.38, 0.26), 'body'),
             ('mandR', (-0.07, -0.34, 0.22), (-0.04, -0.5, 0.16), 'head'), ('mandL', (0.07, -0.34, 0.22), (0.04, -0.5, 0.16), 'head')]
    legs = []
    nl = 3 if crab else 4
    for s, side in ((-1, 'R'), (1, 'L')):
        for i in range(nl):
            ang = -0.75 + i * (1.6 / (nl - 1))
            hip = V((s * 0.15, -0.12 + i * (0.27 / (nl - 1)), 0.27))
            d = V((s * math.cos(ang), math.sin(ang), 0))
            knee = hip + d * 0.27 + V((0, 0, 0.23))
            foot = hip + d * 0.56 + V((0, 0, -0.27))
            bones += [(f'leg{side}{i}a', tuple(hip), tuple(knee), 'body'), (f'leg{side}{i}b', tuple(knee), tuple(foot), f'leg{side}{i}a')]
            legs.append((side, s, i, hip, knee, foot, d))
    if crab:
        for s, side in ((-1, 'R'), (1, 'L')):
            a, b, c = V((s * 0.18, -0.2, 0.28)), V((s * 0.4, -0.38, 0.38)), V((s * 0.3, -0.64, 0.34))
            bones += [(f'claw{side}a', tuple(a), tuple(b), 'body'), (f'claw{side}b', tuple(b), tuple(c), f'claw{side}a'), (f'pin{side}', tuple(c), tuple(c + V((0, -0.18, 0))), f'claw{side}b')]
    rig = Rig(bones)
    thor = Part()
    if crab:
        thor.add(lumpy_ball((0, 0.06, 0.34), (0.34, 0.3, 0.15), shell, 2, 0.025, 3, True))
    else:
        thor.add(ball((0, 0, 0.31), (0.19, 0.21, 0.14), shell, 18, 12))
    rig.add(thor, 'body')
    if not crab:
        rig.add(lumpy_ball((0, 0.42, 0.39), (0.23, 0.31, 0.2), shell2, 5, 0.012 if not lurk else 0.04, 3, True), 'abdomen')
        for k in range(5):
            y = 0.22 + k * 0.1
            zz = 0.39 + 0.2 * math.sqrt(max(0, 1 - ((y - 0.42) / 0.31) ** 2))
            rig.add(loft([(-0.11 + abs(k - 2) * 0.02, y, zz - 0.04), (0, y + 0.02, zz + 0.004), (0.11 - abs(k - 2) * 0.02, y, zz - 0.04)], [0.004, 0.016, 0.004], glow if name in ('cinder', 'crawler') else shell, 6), 'abdomen')
    for k in range(4):
        rig.add(loft([(-0.16, -0.1 + k * 0.07, 0.36), (0, -0.09 + k * 0.07, 0.455 - abs(k - 1) * 0.01), (0.16, -0.1 + k * 0.07, 0.36)], [0.008, 0.028, 0.008], shell if k % 2 else shell2, 6), 'body')
    rig.add(lumpy_ball((0, -0.26, 0.29), (0.13, 0.13, 0.095), shell, 9, 0.012, 3, True), 'head')
    for x, z, r in ((-0.045, 0.335, 0.027), (0.045, 0.335, 0.027), (-0.095, 0.31, 0.017), (0.095, 0.31, 0.017), (-0.02, 0.37, 0.012), (0.02, 0.37, 0.012)):
        rig.add(ball((x, -0.37 + abs(x) * 0.35, z), r, glow, 10, 8), 'head')
    for s, side in ((-1, 'R'), (1, 'L')):
        rig.add(loft([(s * 0.07, -0.34, 0.24), (s * 0.1, -0.45, 0.21), (s * 0.055, -0.52, 0.16), (s * 0.012, -0.53, 0.12)], [0.035, 0.028, 0.017, 0.001], fang if lurk else shell2, 8), f'mand{side}')
    if lurk or name == 'cinder' or ice:
        sp = mat('crystal', glow_c, 0.2, 0.3, 1.2)
        for i in range(14 if lurk else 8):
            x, y = rng.uniform(-0.17, 0.17), rng.uniform(0.2, 0.62)
            z = 0.39 + 0.19 * math.sqrt(max(0.05, 1 - ((y - 0.42) / 0.33) ** 2 - (x / 0.25) ** 2))
            rig.add(crystal((x, y, z - 0.02), 0.022, 0.07 + rng.random() * 0.1, sp, (x * 2, 0.4, 1)), 'abdomen')
    if lurk:
        for s in (-1, 1):
            rig.add(loft([(s * 0.05, -0.36, 0.36), (s * 0.12, -0.52, 0.58), (s * 0.07, -0.68, 0.55)], [0.012, 0.008, 0.004], joint, 6), 'head')
            rig.add(ball((s * 0.07, -0.68, 0.55), 0.03, glow, 10, 8), 'head')
        for k in range(6):
            x = -0.075 + k * 0.03
            rig.add(crystal((x, -0.37, 0.235), 0.009, 0.06, fang, (0, -0.3, -1)), 'head')
    for side, s, i, hip, knee, foot, d in legs:
        rig.add(ball(hip, 0.05, joint, 10, 8), f'leg{side}{i}a')
        rig.add(loft([hip, hip.lerp(knee, 0.45) + V((0, 0, 0.025)), knee], [0.033, 0.047, 0.027], shell, 8), f'leg{side}{i}a')
        rig.add(ball(knee, 0.033, joint, 8, 6), f'leg{side}{i}b')
        rig.add(loft([knee, knee.lerp(foot, 0.3) + d * 0.05, knee.lerp(foot, 0.75) + d * 0.02, foot], [0.029, 0.034, 0.018, 0.002], shell2 if i % 2 else shell, 8), f'leg{side}{i}b')
        for k in range(4):
            p = knee.lerp(foot, 0.2 + k * 0.17) + d * 0.04
            rig.add(crystal(p, 0.006, 0.055, joint, (d.x, d.y, 0.3)), f'leg{side}{i}b')
    if crab:
        for s, side in ((-1, 'R'), (1, 'L')):
            a, b, c = V((s * 0.18, -0.2, 0.28)), V((s * 0.4, -0.38, 0.38)), V((s * 0.3, -0.64, 0.34))
            rig.add(loft([a, a.lerp(b, 0.5), b], [0.05, 0.065, 0.045], shell, 10), f'claw{side}a')
            rig.add(loft([b, b.lerp(c, 0.6), c], [0.045, 0.1, 0.08], shell, 10), f'claw{side}b')
            rig.add(loft([c, c + V((s * 0.05, -0.12, -0.01)), c + V((-s * 0.02, -0.24, -0.02))], [0.07, 0.042, 0.002], shell2, 8), f'claw{side}b')
            rig.add(loft([c + V((-s * 0.05, 0, 0)), c + V((-s * 0.11, -0.12, 0)), c + V((-s * 0.05, -0.22, -0.01))], [0.038, 0.03, 0.002], shell2, 8), f'pin{side}')
    rig.finish(name, 0.12)

    def pose(t, moving):
        p = t * math.tau
        d = {}
        for side, s, i, hip, knee, foot, dr in legs:
            ph = p * (2 if moving else 1) + (i % 2) * PI + (PI if s > 0 else 0)
            if moving:
                sw, lift = math.sin(ph), max(0, math.cos(ph))
                d[f'leg{side}{i}a'] = (0, -s * 0.32 * lift, -s * 0.33 * sw)
                d[f'leg{side}{i}b'] = (0, s * 0.2 * lift, 0)
            else:
                d[f'leg{side}{i}a'] = (0, s * 0.03 * math.sin(ph), 0)
        d['abdomen'] = (0.07 * math.sin(p * (4 if moving else 1)), 0, 0.05 * math.sin(p))
        d['mandR'] = (0, 0, -0.2 - 0.18 * math.sin(p * 3))
        d['mandL'] = (0, 0, 0.2 + 0.18 * math.sin(p * 3))
        d['@body'] = (0, 0, 0.018 * abs(math.sin(p * 2)) if moving else 0.008 * math.sin(p))
        if crab:
            for s, side in ((-1, 'R'), (1, 'L')):
                d[f'claw{side}a'] = (0.08 * math.sin(p + s), 0, 0)
                d[f'pin{side}'] = (0, 0, s * 0.25 * max(0, math.sin(p * 2)))
        return d

    def attack(t):
        rear = ss(0, 0.4, t) * (1 - ss(0.42, 0.53, t))
        hit = ss(0.42, 0.53, t) * (1 - ss(0.72, 1, t))
        d = {'body': (-0.55 * rear + 0.2 * hit, 0, 0), '@body': (0, -0.2 * hit, 0.1 * rear),
             'mandR': (0, 0, -0.8 * rear + 0.25 * hit), 'mandL': (0, 0, 0.8 * rear - 0.25 * hit), 'head': (-0.3 * rear + 0.3 * hit, 0, 0),
             'abdomen': (0.3 * rear, 0, 0)}
        for side, s, i, hip, knee, foot, dr in legs:
            if i == 0:
                d[f'leg{side}{i}a'] = (0, -s * (0.8 * rear), -s * 0.4 * hit)
            elif i == nl - 1:
                d[f'leg{side}{i}a'] = (0.5 * rear, 0, 0)
        if crab:
            for s, side in ((-1, 'R'), (1, 'L')):
                d[f'claw{side}a'] = (-0.6 * rear - 0.1 * hit, 0, s * 0.4 * rear - s * 0.2 * hit)
                d[f'pin{side}'] = (0, 0, s * (0.7 * rear - 0.2 * hit))
        return d

    def die(t):
        k = ss(0.05, 0.6, t)
        tw = math.sin(t * 45) * (1 - t)
        d = {'root': (0, PI * k, 0), '@root': (0, 0, 0.56 * k + 0.25 * math.sin(k * PI)), 'abdomen': (-0.3 * k, 0, 0)}
        for side, s, i, hip, knee, foot, dr in legs:
            d[f'leg{side}{i}a'] = (0, -s * (0.55 * k + 0.15 * tw), 0)
            d[f'leg{side}{i}b'] = (0, s * (1.1 * k + 0.2 * tw * ((i % 2) * 2 - 1)), 0)
        return d

    rig.animate('idle', 60, lambda t: pose(t, False), 4)
    rig.animate('walk', 18, lambda t: pose(t, True), 1)
    rig.animate('attack', 30, attack, 2)
    rig.animate('die', 30, die, 2)


# ====================================================================== FLOATERS
def make_floater(name, look, boss):
    ex = set(look['extras'])
    col, acc, glow_c = look['color'], look['accent'], look['glow']
    rng = random.Random(hash_s(name))
    style = ('drone' if 'fins' in ex else 'gas' if name == 'gasbag' else 'jelly' if 'tentacles' in ex else 'eye')
    glow = mat('plain', glow_c, 0.25, 0, 3)
    black = mat('plain', 0x050505, 0.15, 0.2)
    c = V((0, 0, 0.5))
    bones = [('root', (0, 0, 0), (0, 0, 0.2), None), ('body', (0, 0, 0.5), (0, 0, 0.75), 'root')]
    for i in range(3):
        bones.append((f'ring{i}', (0, 0, 0.5), (0, 0, 0.66), 'body'))
    for i in range(4):
        a = i / 4 * math.tau
        p = (math.cos(a) * 0.78, math.sin(a) * 0.78, 0.5)
        bones.append((f'orb{i}', p, (p[0], p[1], 0.62), 'root'))
    bones += [('finR', (-0.3, 0, 0.52), (-0.7, 0, 0.52), 'body'), ('finL', (0.3, 0, 0.52), (0.7, 0, 0.52), 'body'), ('lid', (0, -0.1, 0.55), (0, -0.4, 0.55), 'body')]
    NT, NS = (7 if style == 'jelly' else 6 if style == 'gas' else 0), 4
    tents = []
    for i in range(NT):
        a = i / NT * math.tau + 0.2
        r0 = 0.25 if style == 'jelly' else 0.18
        z0 = 0.36 if style == 'jelly' else 0.18
        seg = 0.2 if style == 'jelly' else 0.1
        pts = [V((math.cos(a) * r0 * (1 + 0.14 * k), math.sin(a) * r0 * (1 + 0.14 * k), z0 - seg * k)) for k in range(NS + 1)]
        for k in range(NS):
            bones.append((f't{i}_{k}', tuple(pts[k]), tuple(pts[k + 1]), f't{i}_{k - 1}' if k else 'body'))
        tents.append((a, pts))
    rig = Rig(bones)

    if style == 'drone':
        hull = mat('paint', col, 0.34, 0.75)
        dark = mat('metal', acc, 0.38, 0.85)
        rig.add(ball(c, (0.31, 0.34, 0.25), hull, 28, 18), 'body')
        rig.add(torus(c, 0.318, 0.022, dark, 'Z', 40, 8).xf(Matrix.Diagonal((1, 1.08, 1, 1))), 'body')
        for a in (-0.9, 0.9, PI - 0.6, PI + 0.6):
            rig.add(box((math.sin(a) * 0.23, -math.cos(a) * 0.25, 0.66), (0.14, 0.14, 0.035), dark, 0.012).rot(math.cos(a) * 0.45, math.sin(a) * 0.45, 0, about=(math.sin(a) * 0.23, -math.cos(a) * 0.25, 0.66)), 'body')
        rig.add(cyl((0, -0.27, 0.5), (0, -0.39, 0.5), 0.15, dark, 24, r2=0.125), 'body')
        rig.add(torus((0, -0.39, 0.5), 0.108, 0.02, hull, 'Y', 28, 8), 'body')
        rig.add(ball((0, -0.375, 0.5), (0.092, 0.05, 0.092), black, 20, 12), 'body')
        rig.add(ball((0, -0.424, 0.5), 0.036, glow, 14, 10), 'body')
        rig.add(cyl((0.09, 0.05, 0.72), (0.14, 0.1, 0.96), 0.009, dark, 8), 'body')
        rig.add(ball((0.14, 0.1, 0.96), 0.022, glow, 8, 6), 'body')
        rig.add(box((0, -0.14, 0.24), (0.12, 0.2, 0.09), dark, 0.02), 'body')
        for x in (-0.035, 0.035):
            rig.add(cyl((x, -0.2, 0.235), (x, -0.42, 0.235), 0.019, dark, 10), 'body')
            rig.add(torus((x, -0.42, 0.235), 0.016, 0.006, glow, 'Y', 12, 6), 'body')
        for s, n in ((-1, 'R'), (1, 'L')):
            rig.add(cyl((s * 0.29, 0, 0.52), (s * 0.45, 0, 0.52), 0.04, dark, 10), f'fin{n}')
            wing = prism([(-0.11, 0.5), (0.16, 0.5), (0.22, 0.525), (-0.04, 0.54)], 0.22, hull, 0.008, x=s * 0.55)
            rig.add(wing, f'fin{n}')
            rig.add(cyl((s * 0.69, -0.06, 0.52), (s * 0.69, 0.17, 0.52), 0.065, hull, 18, r2=0.085), f'fin{n}')
            rig.add(torus((s * 0.69, 0.17, 0.52), 0.062, 0.012, dark, 'Y', 20, 6), f'fin{n}')
            rig.add(ball((s * 0.69, 0.165, 0.52), (0.055, 0.02, 0.055), glow, 12, 8), f'fin{n}')
            rig.add(box((s * 0.69, -0.02, 0.59), (0.015, 0.11, 0.015), glow, 0.003), f'fin{n}')
        rig.add(rivets([(math.sin(a) * 0.32, -math.cos(a) * 0.345, 0.53) for a in [k * 0.52 for k in range(12) if k not in (0, 1, 11)]], 0.012, dark), 'body')
    elif style == 'eye':
        daemon = name == 'daemon'
        if daemon:
            core = mat('crystal', col, 0.12, 0.35, 0.6)
            frame = mat('metal', acc, 0.3, 0.9)
            rig.add(lumpy_ball(c, (0.25, 0.25, 0.25), core, 3, 0.012, 2), 'body')
            for i in range(10):
                d = V((rng.uniform(-1, 1), rng.uniform(-0.3, 1), rng.uniform(-1, 1))).normalized()
                rig.add(crystal(c + d * 0.2, 0.055, 0.2, core, d), 'body')
        else:
            sclera = mat('skin', mix(col, 0xb8a898, 0.55) if name == 'eyeofhades' else col, 0.25)
            frame = mat('metal', acc if name == 'eyeofhades' else 0x2a3a52, 0.32, 0.9)
            rig.add(ball(c, 0.32, sclera, 32, 22), 'body')
            vein = mat('skin', 0x7a1428, 0.4)
            for i in range(16):
                a = i / 16 * math.tau
                pts = []
                for k in range(5):
                    th = 1.5 - k * 0.24 + rng.uniform(-0.08, 0.08)
                    aa = a + rng.uniform(-0.16, 0.16)
                    pts.append(c + V((math.sin(th) * math.cos(aa), -math.cos(th), math.sin(th) * math.sin(aa))) * 0.322)
                rig.add(loft(pts, [0.009 - k * 0.0018 for k in range(5)], vein, 4, cap=False), 'body')
            # fleshy lids
            for s in (-1, 1):
                pts = [c + V((math.cos(a) * 0.25, -0.24, s * math.sin(a) * 0.2)) for a in [PI * k / 12 for k in range(13)]]
                rig.add(loft(pts, [0.02 + 0.035 * math.sin(PI * k / 12) for k in range(13)], mat('skin', shade(acc, 0.45), 0.6), 8), 'lid')
        rig.add(ball(c + V((0, -0.27, 0)), (0.15, 0.075, 0.15), mat('crystal', glow_c, 0.1, 0.3, 1.5), 24, 14), 'body')
        rig.add(ball(c + V((0, -0.337, 0)), (0.04 if not daemon else 0.075, 0.022, 0.1 if not daemon else 0.075), black, 16, 10), 'body')
        rig.add(ball(c + V((0.035, -0.355, 0.045)), 0.015, mat('plain', 0xffffff, 0.2, 0, 3), 8, 6), 'body')
        for i, (R, r, ax, m) in enumerate(((0.56, 0.026, 'Y', frame), (0.48, 0.02, 'X', frame))):
            rig.add(torus(c, R, r, m, ax, 48, 8), f'ring{i}')
            for k in range(6):
                a = k / 6 * math.tau
                p = V((math.cos(a) * R, 0, math.sin(a) * R)) if ax == 'Y' else V((0, math.sin(a) * R, math.cos(a) * R))
                rig.add(ball(c + p, r * 1.55, glow if k % 2 else frame, 10, 8), f'ring{i}')
        rig.add(crystal((0, 0, 0.83), 0.045, 0.2, frame), 'body')
        rig.add(crystal((0, 0, 0.17), 0.045, 0.2, frame, (0, 0, -1)), 'body')
    elif style == 'gas':
        hide = mat('skin', col, 0.42)
        sore = mat('skin', acc, 0.3)
        sac = Part()
        sac.add(ball((0, 0, 0.55), (0.4, 0.4, 0.38), hide, 24, 16))
        for i in range(9):
            d = V((rng.uniform(-1, 1), rng.uniform(-0.6, 1), rng.uniform(-0.8, 1))).normalized()
            sac.add(ball(c + V((0, 0, 0.05)) + d * 0.32, rng.uniform(0.11, 0.2), hide))
        sac.add(loft([(0, 0, 0.3), (0, 0, 0.12)], [0.2, 0.09], hide, 14))
        rig.add(remeshed(name, sac, 0.028, 3200).rough(0.012, 9).rig('body'))
        for i in range(34):
            d = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 1))).normalized()
            if d.y < -0.6 and abs(d.z) < 0.5:
                continue
            r = rng.uniform(0.022, 0.07)
            rig.add(ball(c + V((0, 0, 0.04)) + d * 0.45, r, sore if i % 3 else mat('skin', glow_c, 0.2, 0, 1.2), 10, 8), 'body')
        rig.add(ball((0, -0.41, 0.46), (0.17, 0.07, 0.11), black, 16, 10), 'lid')
        lipm = mat('skin', shade(acc, 0.7), 0.35)
        rig.add(torus((0, -0.455, 0.46), 0.145, 0.032, lipm, 'Y', 24, 8).xf(Matrix.Translation((0, 0, .46)) @ Matrix.Diagonal((1, 1, .68, 1)) @ Matrix.Translation((0, 0, -.46))), 'lid')
        for k in range(8):
            x = -0.11 + k * 0.031
            for s in (-1, 1):
                rig.add(crystal((x, -0.47, 0.46 + s * 0.08 * (1 - (x / 0.16) ** 2)), 0.012, 0.045, mat('skin', 0xd8c89a, 0.4), (0, 0, -s)), 'lid')
        for s in (-1, 1):
            rig.add(ball((s * 0.13, -0.39, 0.66), 0.038, glow, 12, 10), 'body')
        for i, (a, pts) in enumerate(tents):
            for k in range(NS):
                rig.add(loft([pts[k], pts[k + 1]], [0.035 - k * 0.007, 0.028 - k * 0.0065], sore, 8, cap=False), f't{i}_{k}')
    else:  # jelly / wraith
        spectral = name in ('stormwraith',)
        flesh = mat('skin', col, 0.2, 0.15, 0.22)
        inner = mat('skin', acc, 0.35, 0, 0.35)
        dome = loft([(0, 0, 0.34), (0, 0, 0.42), (0, 0, 0.56), (0, 0, 0.72), (0, 0, 0.84), (0, 0, 0.9)], [0.3, 0.42, 0.44, 0.35, 0.2, 0.01], flesh, 36)
        for p in dome.v:
            a = math.atan2(p.y, p.x)
            k = 1 + 0.045 * math.sin(a * 14) * max(0, 0.7 - p.z) * 3
            p.x *= k
            p.y *= k
            if p.z < 0.36:
                p.z += 0.035 * math.sin(a * 7)
        rig.add(dome, 'body')
        for i in range(14):
            a = i / 14 * math.tau
            rig.add(loft([(math.cos(a) * 0.09, math.sin(a) * 0.09, 0.892), (math.cos(a) * 0.36, math.sin(a) * 0.36, 0.73), (math.cos(a) * 0.448, math.sin(a) * 0.448, 0.54), (math.cos(a) * 0.43, math.sin(a) * 0.43, 0.42)], [0.008, 0.018, 0.016, 0.01], inner, 6), 'body')
        rig.add(ball((0, 0, 0.34), (0.3, 0.3, 0.07), mat('skin', shade(col, 0.45), 0.5), 24, 10), 'body')
        # face
        rig.add(ball((0, -0.39, 0.56), (0.15, 0.08, 0.13), black, 18, 12), 'body')
        for s in (-1, 1):
            rig.add(ball((s * 0.07, -0.465, 0.59), (0.04, 0.022, 0.024 if spectral else 0.035), glow, 12, 8).rot(0, s * 0.3, 0, about=(s * 0.07, -0.465, 0.59)), 'body')
        if name in ('siren', 'neptune'):
            rig.add(torus((0, -0.465, 0.51), 0.04, 0.013, mat('skin', 0xd07888, 0.3), 'Y', 18, 8), 'lid')
        if name == 'neptune':
            for i in range(12):
                a = i / 12 * math.tau
                p = V((math.cos(a) * 0.38, math.sin(a) * 0.38, 0.68))
                if p.y < -0.28:
                    continue
                rig.add(ball(p, 0.062, inner, 12, 10), 'body')
                rig.add(ball(p + V((math.cos(a) * 0.052, math.sin(a) * 0.052, 0.012)), 0.023, black, 8, 6), 'body')
        if name == 'jupiter':
            gold = mat('metal', 0xd8aa3c, 0.3, 1)
            rig.add(torus((0, 0, 0.8), 0.27, 0.032, gold, 'Z', 40, 8), 'body')
            for i in range(10):
                a = i / 10 * math.tau
                rig.add(crystal((math.cos(a) * 0.27, math.sin(a) * 0.27, 0.82), 0.033, 0.21 if i % 2 else 0.3, gold, (math.cos(a) * 0.4, math.sin(a) * 0.4, 1)), 'body')
        for i, (a, pts) in enumerate(tents):
            curl = [p + V((math.sin(k * 2.1 + i) * 0.035, math.cos(k * 1.7 + i) * 0.035, 0)) for k, p in enumerate(pts)]
            for k in range(NS):
                r0, r1 = 0.052 - k * 0.011, 0.041 - k * 0.0098
                rig.skin(loft([curl[k], curl[k].lerp(curl[k + 1], 0.5), curl[k + 1]], [r0, (r0 + r1) / 2 * 1.06, r1], flesh, 8, cap=False), [f't{i}_{k}'] + ([f't{i}_{k - 1}'] if k else []), {f't{i}_{k}': 0.05, f't{i}_{k - 1}': 0.05})
                rig.add(ball(curl[k].lerp(curl[k + 1], 0.5) * 1.0 + V((-math.cos(a) * r0 * 0.9, -math.sin(a) * r0 * 0.9, 0)), 0.019 - k * 0.003, glow, 8, 6), f't{i}_{k}')
        for i in range(5):
            a = i / 5 * math.tau
            path = [(math.cos(a) * 0.1, math.sin(a) * 0.1, 0.33), (math.cos(a + .8) * 0.14, math.sin(a + .8) * 0.14, 0.14), (math.cos(a + 1.6) * 0.08, math.sin(a + 1.6) * 0.08, -0.04), (math.cos(a + 2.4) * 0.12, math.sin(a + 2.4) * 0.12, -0.18)]
            rig.add(loft(path, [(0.055, 0.008), (0.05, 0.008), (0.033, 0.006), (0.002, 0.002)], inner, 8), 'body')

    if 'rings' in ex and style == 'jelly':
        rm = mat('metal', acc, 0.28, 0.85, 0.2)
        rig.add(torus(c, 0.64, 0.018, glow, 'Z', 56, 8).rot(0.28, 0, 0, about=c), 'ring0')
        rig.add(torus(c, 0.56, 0.022, rm, 'Z', 56, 8).rot(-0.4, 0.3, 0, about=c), 'ring1')
    if 'aura' in ex:
        for i in range(4):
            a = i / 4 * math.tau
            rig.add(crystal((math.cos(a) * 0.78, math.sin(a) * 0.78, 0.5), 0.045, 0.18, glow), f'orb{i}')
    rig.finish(name, 0.14)

    def pose(t, move=0.0, atk=0.0, fire=0.0):
        p = t * math.tau
        d = {'@body': (0, 0, 0.045 * math.sin(p)), 'body': (0.24 * move + 0.03 * math.sin(p), 0.05 * math.sin(p + 1), 0),
             'ring0': (0, 0, p), 'ring1': (0, 0, -p), 'finR': (0, 0.14 * math.sin(p * 4) - 0.12 * atk, 0), 'finL': (0, -0.14 * math.sin(p * 4) + 0.12 * atk, 0)}
        if style == 'eye':
            d['ring0'] = (0, p, 0)
            d['ring1'] = (p, 0, 0)
        for i, (a, pts) in enumerate(tents):
            for k in range(NS):
                sw = math.sin(p * 2 - k * 0.9 + i * 1.3) * (0.17 + 0.05 * k)
                out = -0.55 * atk + 0.18 * fire
                lag = 0.22 * move
                d[f't{i}_{k}'] = (math.sin(a) * (sw * 0.6 - out * 0.5) + lag, -math.cos(a) * (sw * 0.6 - out * 0.5), 0)
        orbit(d, t, 0.78 + 0.25 * atk, 0.5)
        return d

    def attack(t):
        charge = ss(0, 0.45, t) * (1 - ss(0.47, 0.56, t))
        kick = ss(0.47, 0.56, t) * (1 - ss(0.65, 1, t))
        d = pose(t * 0.5, 0, charge, kick)
        d['body'] = (-0.3 * charge + 0.22 * kick, 0, 0)
        d['@body'] = (0, 0.14 * kick - 0.05 * charge, 0.06 * charge)
        d['lid'] = (0, 0, 0)
        d['@lid'] = (0, -0.035 * (charge + kick), 0)
        return d

    def die(t):
        k = ss(0, 0.85, t)
        d = {'root': (0.5 * k, 2.3 * k, 1.5 * k), '@root': (0, 0, -0.32 * k ** 2), 'finR': (0, -1.0 * k, 0), 'finL': (0, 0.6 * k, 0), 'ring0': (1.4 * k, 0, 0), 'ring1': (0, 1.7 * k, 0)}
        for i, (a, pts) in enumerate(tents):
            for kk in range(NS):
                d[f't{i}_{kk}'] = (math.sin(a) * 0.5 * k, -math.cos(a) * 0.5 * k, 0.3 * k)
        for i in range(4):
            d[f'@orb{i}'] = (0, 0, -0.6 * k)
        return d

    rig.animate('idle', 60, lambda t: pose(t), 3)
    rig.animate('walk', 48, lambda t: pose(t, 1.0), 3)
    rig.animate('attack', 30, attack, 2)
    rig.animate('die', 30, die, 2)


# ====================================================================== GOLEMS
def make_golem(name, look, boss):
    ex = set(look['extras'])
    col, acc, glow_c = look['color'], look['accent'], look['glow']
    rng = random.Random(hash_s(name))
    rock = mat('rock' if name != 'glacierbrute' else 'ice', col, 0.72 if name != 'glacierbrute' else 0.22, 0.15)
    rock2 = mat('rock', shade(col, 0.62), 0.85, 0.1)
    cry = mat('crystal', glow_c, 0.08, 0.35, 0.9)
    cry2 = mat('crystal', acc, 0.1, 0.4, 0.15)
    glow = mat('plain', glow_c, 0.3, 0, 3.5)
    bones = [('root', (0, 0, 0), (0, 0, 0.25), None), ('hips', (0, 0, 1.0), (0, 0, 1.2), 'root'), ('chest', (0, 0, 1.25), (0, 0, 1.95), 'hips'),
             ('head', (0, -0.05, 1.98), (0, -0.05, 2.4), 'chest'), ('core', (0, -0.3, 1.55), (0, -0.3, 1.75), 'chest'), ('ring', (0, 0, 1.45), (0, 0, 1.7), 'root')]
    for s, n in ((-1, 'R'), (1, 'L')):
        bones += [(f'uparm.{n}', (s * 0.55, 0, 1.8), (s * 0.72, 0, 1.25), 'chest'), (f'forearm.{n}', (s * 0.72, 0, 1.25), (s * 0.76, -0.08, 0.6), f'uparm.{n}'),
                  (f'thigh.{n}', (s * 0.24, 0, 1.02), (s * 0.31, -0.02, 0.56), 'hips'), (f'shin.{n}', (s * 0.31, -0.02, 0.56), (s * 0.34, 0, 0.06), f'thigh.{n}')]
    for i in range(4):
        a = i / 4 * math.tau
        p = (math.cos(a) * 1.15, math.sin(a) * 1.15, 1.3)
        bones.append((f'orb{i}', p, (p[0], p[1], 1.5), 'root'))
    rig = Rig(bones)
    R = lambda c, r, m, seed, bone, rough=0.035: rig.add(lumpy_ball(c, r, m, seed, rough, 3 if max(r) > 0.3 else 2, False), bone)
    s0 = hash_s(name) % 50
    R((0, 0.04, 1.62), (0.45, 0.33, 0.38), rock, s0, 'chest')
    R((-0.22, -0.16, 1.72), (0.24, 0.17, 0.19), rock, s0 + 1, 'chest')
    R((0.22, -0.16, 1.72), (0.24, 0.17, 0.19), rock, s0 + 2, 'chest')
    R((0, -0.02, 1.28), (0.27, 0.22, 0.2), rock2, s0 + 3, 'chest')
    R((0, 0.0, 1.05), (0.33, 0.23, 0.18), rock, s0 + 4, 'hips')
    R((0, -0.06, 2.12), (0.19, 0.19, 0.2), rock, s0 + 5, 'head', 0.025)
    R((0, -0.19, 2.02), (0.13, 0.09, 0.08), rock2, s0 + 6, 'head')
    rig.add(loft([(-0.15, -0.21, 2.21), (0, -0.25, 2.185), (0.15, -0.21, 2.21)], [0.035, 0.055, 0.035], rock2, 6, smooth=False), 'head')
    for x in (-0.075, 0.075):
        rig.add(ball((x, -0.245, 2.13), (0.038, 0.022, 0.02), glow, 10, 6), 'head')
    rig.add(crystal((0, -0.3, 1.52), 0.13, 0.22, cry, (0, -0.15, 1)), 'core')
    for k in range(6):
        a = k / 6 * math.tau
        rig.add(crystal((math.cos(a) * 0.15, -0.29, 1.54 + math.sin(a) * 0.17), 0.028, 0.13, cry, (math.cos(a), -0.6, math.sin(a))), 'chest')
    for s, n in ((-1, 'R'), (1, 'L')):
        R((s * 0.62, 0, 1.83), (0.27, 0.26, 0.24), rock2, s0 + 7 + s, f'uparm.{n}')
        R((s * 0.66, 0, 1.48), (0.15, 0.15, 0.26), rock, s0 + 9 + s, f'uparm.{n}')
        R((s * 0.73, -0.02, 1.08), (0.17, 0.17, 0.24), rock, s0 + 11 + s, f'forearm.{n}')
        R((s * 0.77, -0.08, 0.7), (0.25, 0.26, 0.26), rock2, s0 + 13 + s, f'forearm.{n}', 0.04)
        for k in range(3):
            R((s * 0.77 + (k - 1) * 0.12, -0.25, 0.53), (0.065, 0.09, 0.12), rock, s0 + k + 20, f'forearm.{n}', 0.025)
        rig.add(ball((s * 0.72, 0, 1.27), 0.095, glow, 10, 8), f'forearm.{n}')
        R((s * 0.27, 0, 0.79), (0.18, 0.19, 0.27), rock, s0 + 30 + s, f'thigh.{n}')
        R((s * 0.32, -0.02, 0.33), (0.2, 0.22, 0.27), rock2, s0 + 33 + s, f'shin.{n}')
        R((s * 0.34, -0.09, 0.08), (0.22, 0.31, 0.1), rock, s0 + 36 + s, f'shin.{n}', 0.025)
        rig.add(ball((s * 0.31, -0.02, 0.57), 0.085, glow, 10, 8), f'shin.{n}')
        for k in range(5):
            rig.add(crystal((s * (0.55 + rng.random() * 0.2), rng.uniform(-0.1, 0.15), 1.95), 0.045 + rng.random() * 0.05, 0.25 + rng.random() * 0.4, cry2 if k % 2 else cry, (s * rng.uniform(0.2, 0.9), rng.uniform(-0.3, 0.5), 1)), f'uparm.{n}')
    for k in range(12):
        x, z = rng.uniform(-0.3, 0.3), rng.uniform(1.4, 1.95)
        rig.add(crystal((x, 0.28, z), 0.05 + rng.random() * 0.06, 0.25 + rng.random() * 0.4, cry2 if k % 3 else cry, (x * 1.5, 1, (z - 1.5) * 1.6)), 'chest')
    if name == 'saturn':
        gold = mat('metal', 0xd8c07a, 0.3, 0.9)
        for k in range(7):
            a = k / 7 * math.tau
            rig.add(crystal((math.cos(a) * 0.19, -0.06 + math.sin(a) * 0.19, 2.25), 0.04, 0.34, cry, (math.cos(a) * 0.45, math.sin(a) * 0.45, 1)), 'head')
    if 'ring' in ex:
        rm = mat('rock', acc, 0.6, 0.3, 0.1)
        rig.add(torus((0, 0, 1.45), 1.4, 0.035, mat('metal', 0xd8c07a, 0.3, 0.9), 'Z', 72, 8).rot(0.3, 0, 0, about=(0, 0, 1.45)), 'ring')
        for k in range(40):
            a = k / 40 * math.tau
            p = V((math.cos(a) * 1.4, math.sin(a) * 1.4, 0))
            p.rotate(Euler((0.3, 0, 0)))
            rig.add(lumpy_ball(p + V((0, 0, 1.45)), (0.08, 0.08, 0.05), rm, k, 0.06, 1, False), 'ring')
    if 'aura' in ex:
        for i in range(4):
            a = i / 4 * math.tau
            rig.add(crystal((math.cos(a) * 1.15, math.sin(a) * 1.15, 1.3), 0.09, 0.36, cry), f'orb{i}')
    rig.finish(name, 0.25)

    def base(t):
        p = t * math.tau
        d = {'chest': (0.035 * math.sin(p), 0, 0), 'head': (0, 0, 0.18 * math.sin(p)), '@chest': (0, 0, 0.018 * math.sin(p)), '@head': (0, 0, 0.028 * math.sin(p - 1)),
             'uparm.R': (-0.05, 0.04 * math.sin(p), 0), 'uparm.L': (-0.05, -0.04 * math.sin(p), 0), 'forearm.R': (-0.18, 0, 0), 'forearm.L': (-0.18, 0, 0), 'ring': (0, 0, p * 0.25), '@core': (0, -0.02 * max(0, math.sin(p * 2)), 0)}
        for i in range(4):
            a0 = i / 4 * math.tau
            a = a0 + p * 0.25
            d[f'@orb{i}'] = (1.15 * (math.cos(a) - math.cos(a0)), 1.15 * (math.sin(a) - math.sin(a0)), 0.1 * math.sin(p + i))
        return d

    def walk(t):
        p = t * math.tau
        d = base(t)
        for s, n, ph in ((-1, 'R', 0), (1, 'L', PI)):
            sw, lift = math.sin(p + ph), max(0, math.cos(p + ph))
            d[f'thigh.{n}'] = (-0.45 * sw - 0.15 * lift, 0, 0)
            d[f'shin.{n}'] = (0.7 * lift, 0, 0)
            d[f'uparm.{n}'] = (0.35 * sw, -s * 0.05, 0)
        d['@hips'] = (0.05 * math.sin(p), 0, 0.07 * abs(math.cos(p)) - 0.06)
        d['hips'] = (0.05, 0.05 * math.sin(p), 0.1 * math.sin(p))
        d['chest'] = (0.1, 0, -0.14 * math.sin(p))
        return d

    def attack(t):
        d = base(0)
        up = ss(0, 0.42, t)
        hit = ss(0.42, 0.52, t)
        back = ss(0.72, 1, t)
        wind, strike = up * (1 - hit), hit * (1 - back)
        for s, n in ((-1, 'R'), (1, 'L')):
            d[f'uparm.{n}'] = (-2.7 * wind - 0.95 * strike, -s * 0.15 * wind, 0)
            d[f'forearm.{n}'] = (-0.75 * wind - 0.15 * strike - 0.1, 0, 0)
            d[f'thigh.{n}'] = (-0.45 * strike, 0, 0)
            d[f'shin.{n}'] = (0.7 * strike, 0, 0)
        d['chest'] = (-0.3 * wind + 0.6 * strike, 0, 0)
        d['@hips'] = (0, -0.1 * strike, -0.16 * strike)
        d['@core'] = (0, -0.12 * wind, 0)
        return d

    def die(t):
        k = ss(0.1, 0.8, t) ** 2
        sh = math.sin(t * 50) * (1 - t) * 0.08
        d = {'@hips': (0, 0, -0.72 * k), 'hips': (0.2 * k, sh, 0), 'chest': (0.75 * k + sh, 0.2 * k, 0), '@chest': (0, -0.1 * k, -0.14 * k),
             '@head': (0.45 * k, -0.45 * k, -0.95 * k), 'head': (1.6 * k, 0.7 * k, 0), '@core': (0, -0.55 * k, -0.9 * k), 'ring': (0.25 * k, 0, 0), '@ring': (0, 0, -1.3 * k)}
        for s, n in ((-1, 'R'), (1, 'L')):
            d[f'@uparm.{n}'] = (s * 0.3 * k, 0, -0.5 * k)
            d[f'uparm.{n}'] = (-0.3 * k, s * -0.7 * k, 0)
            d[f'@forearm.{n}'] = (s * 0.16 * k, -0.2 * k, 0.1 * k)
            d[f'thigh.{n}'] = (-1.1 * k, s * -0.4 * k, 0)
            d[f'shin.{n}'] = (1.2 * k, 0, 0)
        for i in range(4):
            d[f'@orb{i}'] = (0, 0, -1.2 * k)
        return d

    rig.animate('idle', 60, base, 4)
    rig.animate('walk', 34, walk, 2)
    rig.animate('attack', 30, attack, 2)
    rig.animate('die', 30, die, 2)


# ====================================================================== PLAYER CHASSIS
def make_player():
    b, w = 1.02, 1.0
    rig = Rig(biped_bones(b, w))
    sic = mat('metal', 0x2a3140, 0.34, 0.8)
    plate = mat('paint', 0x4e5b6e, 0.32, 0.7)
    team = mat('paint', 0xffffff, 0.3, 0.45, 0, 'team')
    tglow = mat('plain', 0xfffffe, 0.3, 0, 2.5, 'team')
    joint = mat('leather', 0x14171d, 0.55, 0.3)
    steel = mat('metal', 0x9aa4b4, 0.25, 0.95)
    # flexible under-suit
    suit = Part()
    suit.add(loft([(0, 0, 1.03), (0, 0, 1.2), (0, -0.01, 1.45), (0, 0, 1.66), (0, 0, 1.76)], [(0.14, 0.1), (0.11, 0.085), (0.17, 0.11), (0.19, 0.1), (0.07, 0.06)], joint, 14, up=(1, 0, 0)))
    suit.add(loft([(0, 0, 1.74), (0, 0, 1.95)], [0.055, 0.05], joint, 12))
    for s in (-1, 1):
        suit.add(loft([(s * 0.23, 0, 1.66), (s * 0.367, 0, 1.33), (s * 0.43, -0.02, 1.0)], [0.062, 0.042, 0.033], joint, 9))
        suit.add(loft([(s * 0.1, 0, 1.06), (s * 0.135, -0.012, 0.56), (s * 0.14, 0.012, 0.13)], [0.078, 0.05, 0.038], joint, 9))
    rad = {'hips': 0.15, 'spine': 0.13, 'chest': 0.18, 'neck': 0.06}
    for n in 'RL':
        rad.update({f'uparm.{n}': 0.06, f'forearm.{n}': 0.045, f'thigh.{n}': 0.075, f'shin.{n}': 0.05})
    rig.skin(remeshed('suit', suit, 0.021, 2600), list(rad), rad, 5)
    # chest / back armour
    rig.add(loft([(0, -0.02, 1.38), (0, -0.04, 1.5), (0, -0.035, 1.63), (0, -0.01, 1.73)], [(0.15, 0.11), (0.225, 0.14), (0.235, 0.135), (0.12, 0.09)], plate, 12, up=(1, 0, 0), smooth=False), 'chest')
    for s in (-1, 1):
        rig.add(prism([(-0.19, 1.52), (-0.205, 1.62), (-0.16, 1.69), (-0.13, 1.62), (-0.14, 1.52)], 0.13, team, 0.012, x=s * 0.082), 'chest')
    rig.add(prism([(-0.2, 1.43), (-0.21, 1.5), (-0.15, 1.5), (-0.14, 1.43)], 0.11, tglow, 0.006), 'chest')
    for k in range(3):
        rig.add(box((0, -0.086, 1.33 - k * 0.062), (0.19 - k * 0.012, 0.055, 0.05), plate, 0.012), 'spine')
    rig.add(box((0, -0.01, 1.08), (0.29, 0.2, 0.11), plate, 0.035), 'hips')
    rig.add(box((0, -0.116, 1.085), (0.09, 0.025, 0.07), steel, 0.008), 'hips')
    rig.add(box((0, 0.17, 1.5), (0.3, 0.15, 0.4), sic, 0.045, seg=2), 'chest')
    rig.add(box((0, 0.253, 1.54), (0.14, 0.02, 0.18), team, 0.008), 'chest')
    for s in (-1, 1):
        rig.add(cyl((s * 0.1, 0.23, 1.28), (s * 0.1, 0.23, 1.45), 0.045, plate, 14, r2=0.045), 'chest')
        rig.add(ball((s * 0.1, 0.23, 1.278), (0.033, 0.033, 0.012), tglow, 12, 8), 'chest')
        rig.add(loft([(s * 0.11, 0.21, 1.69), (s * 0.15, 0.09, 1.79), (s * 0.08, -0.02, 1.84)], 0.015, joint, 8), 'chest')
    # helmet
    rig.add(ball((0, 0.005, 2.02), (0.135, 0.155, 0.15), plate, 26, 18), 'head')
    rig.add(prism([(-0.158, 1.99), (-0.166, 2.055), (-0.12, 2.085), (-0.09, 2.04), (-0.12, 1.985)], 0.19, tglow, 0.02), 'head')
    rig.add(prism([(-0.165, 1.975), (-0.13, 1.89), (-0.02, 1.9), (-0.04, 1.985)], 0.17, sic, 0.018), 'head')
    rig.add(prism([(-0.14, 2.1), (-0.09, 2.18), (0.08, 2.185), (0.155, 2.09), (0.04, 2.13)], 0.06, team, 0.012), 'head')
    for s in (-1, 1):
        rig.add(cyl((s * 0.12, 0.01, 2.0), (s * 0.165, 0.01, 2.0), 0.05, sic, 16), 'head')
        rig.add(torus((s * 0.167, 0.01, 2.0), 0.028, 0.007, tglow, 'X', 16, 6), 'head')
    rig.add(cyl((0.15, 0.05, 2.03), (0.17, 0.08, 2.26), 0.007, steel, 8), 'head')
    for s, n in ((-1, 'R'), (1, 'L')):
        d = ball((s * 0.3, 0, 1.69), (0.12, 0.125, 0.095), team, 20, 12)
        for p in d.v:
            if p.z < 1.69:
                p.z = 1.69 - (1.69 - p.z) * 0.35
        rig.add(d, f'uparm.{n}')
        rig.add(torus((s * 0.3, 0, 1.675), 0.11, 0.012, sic, 'Z', 24, 6), f'uparm.{n}')
        rig.add(loft([(s * 0.29, 0, 1.6), (s * 0.35, 0, 1.4)], [0.077, 0.058], plate, 10, smooth=False), f'uparm.{n}')
        rig.add(ball((s * 0.366, 0, 1.33), 0.048, steel, 12, 8), f'forearm.{n}')
        rig.add(loft([(s * 0.374, -0.004, 1.28), (s * 0.4, -0.012, 1.17), (s * 0.424, -0.02, 1.04)], [0.055, 0.067, 0.044], plate, 10, smooth=False), f'forearm.{n}')
        rig.add(box((s * 0.462, -0.016, 1.16), (0.012, 0.022, 0.13), tglow, 0.004).rot(0, -s * 0.18, 0, about=(s * 0.462, -0.016, 1.16)), f'forearm.{n}')
        hp = Part()
        hand_parts(Rig_dummy(hp), s, b, 1.05, sic, n)
        rig.add(hp, f'hand.{n}')
        x = s * 0.135
        rig.add(loft([(x * 0.9, -0.005, 0.98), (x, -0.02, 0.8), (x, -0.015, 0.63)], [0.092, 0.092, 0.058], plate, 10, smooth=False), f'thigh.{n}')
        rig.add(box((x + s * 0.082, -0.01, 0.83), (0.02, 0.07, 0.17), team, 0.008), f'thigh.{n}')
        rig.add(ball((x, -0.055, 0.565), (0.062, 0.042, 0.078), steel, 12, 10), f'shin.{n}')
        rig.add(loft([(x, -0.002, 0.49), (x * 1.02, -0.01, 0.35), (x * 1.03, 0.008, 0.16)], [0.064, 0.072, 0.048], plate, 10, smooth=False), f'shin.{n}')
        rig.add(box((x, -0.075, 0.36), (0.022, 0.012, 0.16), tglow, 0.004), f'shin.{n}')
        rig.add(box((x * 1.05, -0.05, 0.072), (0.14, 0.27, 0.095), sic, 0.04, seg=2), f'foot.{n}')
        rig.add(box((x * 1.05, -0.055, 0.018), (0.15, 0.29, 0.032), joint, 0.01), f'foot.{n}')
    rig.finish('player')

    aim = {'uparm.R': (-0.8, 0.1, 0.08), 'forearm.R': (-0.85, 0, 0.12), 'hand.R': (1.65, 0, -0.15), 'uparm.L': (-1.2, 0, -0.5), 'forearm.L': (-0.45, 0, -0.4)}

    def idle(t):
        p = t * math.tau
        return {**aim, 'chest': (0.02 * math.sin(p), 0, 0), 'head': (0, 0, 0.06 * math.sin(p)), '@hips': (0, 0, 0.005 * math.sin(p)),
                'thigh.L': (-0.12, 0, 0), 'shin.L': (0.14, 0, 0), 'thigh.R': (0.06, 0, 0), 'shin.R': (0.06, 0, 0)}

    def run(t):
        p = t * math.tau
        d = {**aim, '@hips': (0, 0, 0.075 * abs(math.cos(p)) - 0.065), 'spine': (0.16, 0, -0.06 * math.sin(p)), 'chest': (0.05, 0, -0.06 * math.sin(p))}
        for n, ph in (('R', 0), ('L', PI)):
            sw, lift = math.sin(p + ph), max(0, math.cos(p + ph))
            d[f'thigh.{n}'] = (-0.85 * sw - 0.2 * lift, 0, 0)
            d[f'shin.{n}'] = (1.55 * lift ** 1.2 + 0.15, 0, 0)
            d[f'foot.{n}'] = (0.35 * sw - 0.5 * lift, 0, 0)
        return d

    def jump(t):
        return {**aim, 'thigh.R': (-0.85, 0, 0), 'shin.R': (1.25, 0, 0), 'thigh.L': (-0.25, 0, 0), 'shin.L': (0.65, 0, 0), 'spine': (0.08, 0, 0), 'foot.L': (0.3, 0, 0)}

    def die(t):
        k = ss(0.12, 0.9, t) ** 1.5
        h = ss(0, 0.2, t)
        buckle = ss(0, 0.45, t) * (1 - ss(0.6, 1, t))
        return {'root': (-1.53 * k, 0, 0), '@root': (0, 0, 0.17 * k), 'chest': (-0.3 * h * (1 - k), 0, 0), 'head': (-0.4 * h + 0.55 * k, 0, 0.4 * k),
                'uparm.R': (-0.8 * (1 - k), 0.8 * k, 0), 'uparm.L': (-1.2 * (1 - k), -0.9 * k, 0), 'forearm.R': (-0.85 * (1 - k), 0, 0), 'forearm.L': (-0.45 * (1 - k), 0, 0),
                'thigh.R': (-0.8 * buckle, 0.1 * k, 0), 'shin.R': (1.3 * buckle, 0, 0), 'thigh.L': (-0.3 * buckle, -0.14 * k, 0), 'shin.L': (0.7 * buckle, 0, 0)}

    rig.animate('idle', 60, idle, 4)
    rig.animate('run', 20, run, 1)
    rig.animate('jump', 4, jump, 2)
    rig.animate('die', 30, die, 2)


# ====================================================================== main
def main(only):
    data = json.load(open(os.path.join(ROOT, 'models', 'scripts', 'enemies.json')))
    todo = [('player', None)] + [(d['id'], d) for d in data]
    for name, d in todo:
        if only and name not in only:
            continue
        reset()
        if name == 'player':
            make_player()
        else:
            look, boss = d['look'], d['boss']
            ranged = d['ranged']
            k = look['kind']
            if k == 'biped':
                make_biped(name, look, ranged, boss)
            elif k == 'beast':
                make_beast(name, look)
            elif k == 'crawler':
                make_crawler(name, look)
            elif k == 'floater':
                make_floater(name, look, boss)
            else:
                make_golem(name, look, boss)
        export(name if name == 'player' else ('boss_' if d['boss'] else 'enemy_') + name, 'player' if name == 'player' else 'bosses' if d['boss'] else 'enemies')
        print('built', name, flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
