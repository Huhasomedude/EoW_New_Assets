"""Trees, crates, pickups, projectiles, level fixtures, sky bodies and arena landmarks.
Blender space: Z up, -Y is "forward" (+Z in game)."""
import math, sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
from common import *

V = Vector
PI = math.pi


class Model:
    def __init__(self):
        self.parts = {'model': (Part(), V((0, 0, 0)), None)}

    def node(self, name, origin=(0, 0, 0), parent=None):
        if name not in self.parts:
            self.parts[name] = (Part(), V(origin), parent)
        return name

    def add(self, p, node='model'):
        self.parts[node][0].add(p)
        return p

    def build(self, ao=0.3, strength=0.65, ground=False):
        obj = {}
        for n, (p, o, par) in self.parts.items():
            obj[n] = to_object(n, p, obj.get(par), o) if p.v else empty(n, o, obj.get(par))
        bake_ao([o for o in obj.values() if o.type == 'MESH'], ao, strength, 12, ground)
        return obj


def M():
    return dict(
        wood=mat('wood', 0x9a6b36, 0.72), wood2=mat('wood', 0x6e4621, 0.78), iron=mat('metal', 0x44484f, 0.5, 0.85),
        steel=mat('metal', 0x8a929e, 0.35, 0.9), dark=mat('metal', 0x262b35, 0.45, 0.8), olive=mat('paint', 0x55603c, 0.6, 0.35),
        hazard=mat('paint', 0xe8b02a, 0.5, 0.2), black=mat('paint', 0x15161a, 0.6, 0.3), brass=mat('metal', 0xc99a3a, 0.3, 1.0),
        white=mat('paint', 0xe8e8ea, 0.45, 0.1), red=mat('paint', 0xc02820, 0.45, 0.2), rubber=mat('leather', 0x1b1c20, 0.8),
        blue=mat('paint', 0x2a58a8, 0.4, 0.5), rock=mat('rock', 0x6a625a, 0.92), snow=mat('rock', 0xdfe8f2, 0.8))


def glow(c, k=2.2):
    return mat('plain', c, 0.3, 0, k)


def Bx(c, s, m, bev=0.02, rz=0.0):
    p = box(c, s, m, bev, seg=1)
    if rz:
        p.rot(0, 0, rz, about=c)
    return p


def bolts(pts, m, r=0.03, seg=6, rings=4):
    p = Part()
    for c in pts:
        p.add(ball(c, r, m, seg, rings))
    return p


# ------------------------------------------------------------------ crates (4 x 4 x 1.5 footprint)
def wood_crate(m, mm, c, s, rz, rng):
    cx, cy = c
    w, d, h = s
    tmp = Part()
    tmp.add(box((0, 0, h / 2), (w - 0.1, d - 0.1, h - 0.1), mm['wood2'], 0.01))
    nb = 5
    for side in range(4):
        L = w if side % 2 == 0 else d
        off = (d if side % 2 == 0 else w) / 2 - 0.045
        face = Part()
        bh = (h - 0.16) / nb
        for i in range(nb):
            face.add(box((rng.uniform(-0.006, 0.006), -off, 0.08 + bh * (i + 0.5)), (L - 0.2, 0.05 + rng.uniform(-0.006, 0.006), bh - 0.022), mm['wood'], 0.0))
        for x in (-L / 2 + 0.1, L / 2 - 0.1):
            face.add(box((x, -off - 0.012, h / 2), (0.19, 0.07, h - 0.02), mm['wood2'], 0.018))
        for z in (0.09, h - 0.09):
            face.add(box((0, -off - 0.012, z), (L - 0.38, 0.066, 0.17), mm['wood2'], 0.016))
        diag = math.atan2(h - 0.36, L - 0.4)
        br = box((0, -off - 0.02, h / 2), (math.hypot(L - 0.4, h - 0.36) - 0.06, 0.042, 0.14), mm['wood2'], 0.014)
        br.rot(0, -diag if side % 2 else diag, 0, about=(0, -off - 0.02, h / 2))
        face.add(br)
        for x in (-L / 2 + 0.1, L / 2 - 0.1):
            face.add(bolts([(x, -off - 0.05, z) for z in (0.09, h / 2, h - 0.09)], mm['iron'], 0.024, 4, 3))
        face.rot(0, 0, side * PI / 2)
        tmp.add(face)
    for i in range(6):
        pw = (w - 0.16) / 6
        tmp.add(box((-w / 2 + 0.08 + pw * (i + 0.5), 0, h - 0.035), (pw - 0.018, d - 0.18, 0.05), mm['wood'], 0.0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            for z in (0.07, h - 0.07):
                tmp.add(box((sx * (w / 2 - 0.07), sy * (d / 2 - 0.07), z), (0.16, 0.16, 0.14), mm['iron'], 0.0))
    tmp.rot(0, 0, rz).move(cx, cy, 0)
    m.add(tmp)


def metal_crate(m, mm, c, s, rz, rng):
    cx, cy = c
    w, d, h = s
    tmp = Part()
    body = rng.choice([mm['olive'], mm['olive'], mm['dark'], mm['blue']])
    tmp.add(box((0, 0, h / 2), (w - 0.08, d - 0.08, h - 0.04), body, 0.09))
    for side in range(4):
        L = w if side % 2 == 0 else d
        off = (d if side % 2 == 0 else w) / 2 - 0.04
        face = Part()
        for x in [-L * 0.3 + i * L * 0.2 for i in range(4)]:
            face.add(box((x, -off, h / 2), (0.1, 0.06, h - 0.45), body, 0.0))
        for z in (0.13, h - 0.13):
            face.add(box((0, -off - 0.008, z), (L - 0.12, 0.065, 0.14), mm['dark'], 0.02))
        face.add(box((0, -off - 0.035, h * 0.5), (0.5, 0.035, 0.26), mm['hazard'], 0.008))
        for k in range(3):
            face.add(box((-0.15 + k * 0.15, -off - 0.055, h * 0.5), (0.06, 0.012, 0.27), mm['black'], 0.0).rot(0, 0.6, 0, about=(-0.15 + k * 0.15, -off - 0.055, h * 0.5)))
        for x in (-L / 2 + 0.22, L / 2 - 0.22):
            face.add(box((x, -off - 0.035, h - 0.34), (0.15, 0.06, 0.2), mm['steel'], 0.02))
        face.add(bolts([(-L / 2 + 0.15 + i * (L - 0.3) / 3, -off - 0.042, z) for i in range(4) for z in (0.13, h - 0.13)], mm['steel'], 0.024, 4, 3))
        face.rot(0, 0, side * PI / 2)
        tmp.add(face)
    tmp.add(box((0, 0, h - 0.03), (w - 0.45, d - 0.45, 0.05), mm['dark'], 0.02))
    for x in (-0.35, 0, 0.35):
        tmp.add(box((x, 0, h - 0.012), (0.09, d - 0.6, 0.026), mm['steel'], 0.0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            tmp.add(box((sx * (w / 2 - 0.08), sy * (d / 2 - 0.08), h / 2), (0.16, 0.16, h - 0.01), mm['steel'], 0.04))
    tmp.rot(0, 0, rz).move(cx, cy, 0)
    m.add(tmp)


def crate(kind):
    mm = M()
    m = Model()
    rng = random.Random(3 if kind == 'wood' else 8)
    fn = wood_crate if kind == 'wood' else metal_crate
    for x in (-1, 1):
        for y in (-1, 1):
            fn(m, mm, (x * 0.995, y * 0.995), (1.94, 1.94, 1.5), rng.uniform(-0.018, 0.018), rng)
    m.build(0.35, 0.7, True)


# ------------------------------------------------------------------ trees
def card(c, right, up, w, h, m):
    c, r, u = V(c), V(right).normalized() * w / 2, V(up).normalized() * h
    verts = [c - r, c + r, c + r + u, c - r + u]
    return Part(verts, [[0, 1, 2, 3]], m, [[(0, 0), (1, 0), (1, 1), (0, 1)]], smooth=True)


def pine(seed):
    rng = random.Random(seed)
    m = Model()
    bark = mat('bark', 0x8a5a3a if seed == 1 else 0x74503a, 0.95)
    needles = mat('needles', 0xffffff, 0.9)
    H = 7.6
    path = [(0, 0, 0), (0, 0, 0.25), (rng.uniform(-.04, .04), rng.uniform(-.04, .04), 1.6), (rng.uniform(-.08, .08), rng.uniform(-.08, .08), 3.6), (0, 0, 5.6), (0, 0, H - 0.3)]
    m.add(loft(path, [0.46, 0.32, 0.25, 0.18, 0.09, 0.02], bark, 12))
    for i in range(6):
        a = i / 6 * math.tau + rng.random()
        m.add(loft([(math.cos(a) * 0.18, math.sin(a) * 0.18, 0.42), (math.cos(a) * 0.45, math.sin(a) * 0.45, 0.07), (math.cos(a) * 0.72, math.sin(a) * 0.72, -0.06)], [0.13, 0.09, 0.02], bark, 7))
    for k in range(4):  # dead stubs
        a, z = rng.random() * 6.28, 1.2 + rng.random() * 1.4
        m.add(loft([(math.cos(a) * 0.2, math.sin(a) * 0.2, z), (math.cos(a) * 0.62, math.sin(a) * 0.62, z + 0.08)], [0.04, 0.008], bark, 5))
    tiers = 13 if seed == 1 else 11
    z0 = 2.7 if seed == 1 else 3.0
    for t in range(tiers):
        f = t / (tiers - 1)
        z = z0 + (H - 0.9 - z0) * f
        L = (2.25 if seed == 1 else 2.0) * (1 - f) ** 0.8 + 0.42
        n = 6 if f < 0.6 else 5
        for i in range(n):
            a = i / n * math.tau + t * 0.77 + rng.uniform(-0.2, 0.2)
            d = V((math.cos(a), math.sin(a), 0))
            side = V((-d.y, d.x, 0))
            droop = -0.34 + f * 0.62 + rng.uniform(-0.08, 0.08)
            base = V((0, 0, z + rng.uniform(-0.12, 0.12)))
            dirv = (d + V((0, 0, droop))).normalized()
            ln = L * rng.uniform(0.82, 1.1)
            m.add(loft([base, base + dirv * ln * 0.75], [0.045 * (1 - f * 0.6), 0.008], bark, 4, cap=False))
            m.add(card(base + d * 0.08, side, dirv, ln * 0.85, ln, needles))
            m.add(card(base + d * 0.1 - V((0, 0, 0.04)), side + V((0, 0, 0.75)), dirv + V((0, 0, -0.14)), ln * 0.55, ln * 0.92, needles))
    for i in range(4):
        a = i * PI / 4
        m.add(card((0, 0, H - 1.25), (math.cos(a), math.sin(a), 0), (0, 0, 1), 0.85, 1.35, needles))
    m.build(1.1, 0.55)


def cottonwood(seed):
    rng = random.Random(seed)
    m = Model()
    bark = mat('bark', 0x9a8a72, 0.95)
    leaves = mat('leaves', 0xffffff, 0.85)
    m.add(loft([(0, 0, 0), (0, 0, 0.3), (0.06, 0.02, 1.5), (-0.02, 0.05, 2.8)], [0.52, 0.37, 0.28, 0.24], bark, 12))
    for i in range(6):
        a = i / 6 * math.tau
        m.add(loft([(math.cos(a) * 0.2, math.sin(a) * 0.2, 0.45), (math.cos(a) * 0.55, math.sin(a) * 0.55, 0.05), (math.cos(a) * 0.82, math.sin(a) * 0.82, -0.06)], [0.15, 0.1, 0.02], bark, 7))
    tips = []
    for i in range(6):
        a = i / 6 * math.tau + rng.uniform(-0.3, 0.3)
        r = rng.uniform(1.1, 1.8) if i else 0.2
        mid = V((math.cos(a) * r * 0.45, math.sin(a) * r * 0.45, 3.8 + rng.uniform(-0.3, 0.3)))
        tip = V((math.cos(a) * r, math.sin(a) * r, 4.8 + rng.uniform(-0.4, 0.9) + (1.0 if not i else 0)))
        m.add(loft([(0, 0.04, 2.6), mid, tip], [0.17, 0.09, 0.03], bark, 8))
        tips += [tip, mid.lerp(tip, 0.55) + V((rng.uniform(-.4, .4), rng.uniform(-.4, .4), 0.3))]
        for j in range(2):
            t2 = mid + V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0.2, 1.0)))
            m.add(loft([mid, t2], [0.05, 0.012], bark, 5, cap=False))
            tips.append(t2)
    for tip in tips:
        for k in range(9):
            d = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 1))).normalized()
            c = tip + d * rng.uniform(0.15, 0.75)
            if c.z < 3.3:
                c.z = 3.3 + rng.random() * 0.3
            right = d.orthogonal().normalized()
            up = d.cross(right)
            s = rng.uniform(0.8, 1.2)
            m.add(card(c - up * s * 0.5, right, up, s, s, leaves))
    m.build(1.0, 0.5)


# ------------------------------------------------------------------ pickups (centred on origin)
def pickup(kind):
    mm = M()
    m = Model()
    if kind == 'health':
        m.add(Bx((0, 0, 0), (0.72, 0.4, 0.5), mm['white'], 0.07))
        m.add(Bx((0, 0, 0), (0.75, 0.43, 0.035), mm['steel'], 0.008))
        for y in (-0.205, 0.205):
            m.add(Bx((0, y, 0.01), (0.34, 0.025, 0.11), glow(0xe02020, 0.8), 0.008))
            m.add(Bx((0, y, 0.01), (0.11, 0.025, 0.34), glow(0xe02020, 0.8), 0.008))
        for x in (-0.14, 0.14):
            m.add(Bx((x, 0, 0.28), (0.05, 0.09, 0.08), mm['dark'], 0.015))
        m.add(Bx((0, 0, 0.33), (0.34, 0.09, 0.05), mm['dark'], 0.022))
        for x in (-0.22, 0.22):
            m.add(Bx((x, -0.215, 0.19), (0.09, 0.035, 0.09), mm['steel'], 0.012))
        for sx in (-1, 1):
            for sz in (-1, 1):
                m.add(Bx((sx * 0.33, 0, sz * 0.22), (0.1, 0.43, 0.09), mm['red'], 0.025))
    elif kind == 'armor':
        plate = mat('paint', 0x3a7ae0, 0.3, 0.75)
        m.add(loft([(0, 0, -0.45), (0, -0.02, -0.18), (0, -0.04, 0.1), (0, -0.02, 0.3), (0, 0, 0.36)], [(0.21, 0.09), (0.26, 0.13), (0.38, 0.15), (0.34, 0.11), (0.2, 0.07)], plate, 14, smooth=False, up=(1, 0, 0)))
        for s in (-1, 1):
            m.add(loft([(s * 0.2, 0, 0.32), (s * 0.24, 0, 0.5), (s * 0.15, 0.02, 0.58)], [(0.08, 0.05), (0.07, 0.04), (0.05, 0.03)], mm['dark'], 8))
        for k in range(3):
            m.add(Bx((0, -0.11, -0.2 - k * 0.09), (0.34 - k * 0.04, 0.07, 0.065), mm['dark'], 0.015))
        m.add(torus((0, -0.18, 0.1), 0.1, 0.022, mm['brass'], 'Y', 24, 8))
        m.add(ball((0, -0.175, 0.1), (0.075, 0.035, 0.075), glow(0x80d0ff, 2.5), 16, 10))
    else:
        t = kind[5:]
        cols = dict(pellets=0xc0c0c8, shells=0xd04020, bullets=0xe8c040, nails=0xe08030, grenades=0x60c040, cells=0x40e0ff, rockets=0xff6020, slugs=0x90b0ff, vector=0xd050ff)
        col = cols[t]
        band = mat('paint', col, 0.45, 0.4)
        if t == 'vector':
            m.add(cyl((0, 0, -0.24), (0, 0, 0.24), 0.14, mat('crystal', col, 0.05, 0.2, 1.6), 20))
            for z in (-0.28, 0.28):
                m.add(cyl((0, 0, z - 0.06), (0, 0, z + 0.06), 0.19, mm['brass'], 24))
                m.add(torus((0, 0, z), 0.19, 0.022, mm['dark'], 'Z', 28, 8))
            for i in range(4):
                a = i * PI / 2 + PI / 4
                m.add(cyl((math.cos(a) * 0.17, math.sin(a) * 0.17, -0.28), (math.cos(a) * 0.17, math.sin(a) * 0.17, 0.28), 0.014, mm['steel'], 8))
            m.add(torus((0, 0, 0), 0.31, 0.014, glow(0xffffff, 2), 'X', 40, 6))
        else:
            box_m = mm['olive'] if t not in ('cells', 'slugs') else mm['dark']
            h = 0.26 if t in ('grenades', 'rockets', 'shells', 'cells', 'slugs') else 0.36
            zb = -0.2
            m.add(Bx((0, 0, zb + h / 2), (0.62, 0.42, h), box_m, 0.035))
            m.add(Bx((0, 0, zb + h * 0.5), (0.64, 0.44, 0.09), band, 0.008))
            for x in (-0.27, 0.27):
                m.add(Bx((x, 0, zb + h / 2), (0.05, 0.45, h + 0.015), mm['dark'], 0.01))
            m.add(Bx((0, -0.225, zb + h * 0.5), (0.09, 0.025, 0.1), mm['steel'], 0.008))
            top = zb + h
            if t in ('bullets', 'pellets', 'nails'):
                m.add(Bx((0, 0, top + 0.02), (0.6, 0.4, 0.04), box_m, 0.015))
                m.add(torus((0, 0, top + 0.04), 0.12, 0.018, mm['dark'], 'Y', 20, 8, arc=PI))
                for i in range(6):
                    x = -0.22 + i * 0.088
                    if t == 'pellets':
                        m.add(ball((x, -0.14, top + 0.06), 0.032, mm['steel'], 10, 8))
                    else:
                        m.add(cyl((x, -0.15, top + 0.04), (x, -0.15, top + 0.12), 0.02, mm['brass'], 10))
                        m.add(ball((x, -0.15, top + 0.12), (0.019, 0.019, 0.035), band, 8, 6))
            else:
                for i in range(4):
                    for y in (-0.09, 0.09):
                        x = -0.2 + i * 0.133
                        if t == 'shells':
                            m.add(cyl((x, y, top - 0.02), (x, y, top + 0.05), 0.048, mm['brass'], 14))
                            m.add(cyl((x, y, top + 0.05), (x, y, top + 0.19), 0.045, band, 14))
                        elif t == 'grenades':
                            m.add(ball((x, y, top + 0.07), (0.055, 0.055, 0.085), mm['dark'], 14, 10))
                            m.add(torus((x, y, top + 0.075), 0.054, 0.01, glow(col, 1.5), 'Z', 16, 6))
                            m.add(cyl((x, y, top + 0.14), (x, y, top + 0.18), 0.022, mm['steel'], 8))
                        elif t == 'cells':
                            m.add(cyl((x, y, top), (x, y, top + 0.14), 0.042, glow(col, 1.8), 14))
                            m.add(cyl((x, y, top + 0.14), (x, y, top + 0.18), 0.047, mm['steel'], 14))
                        elif t == 'rockets':
                            m.add(cyl((x, y, top), (x, y, top + 0.16), 0.046, mm['steel'], 14))
                            m.add(cyl((x, y, top + 0.16), (x, y, top + 0.27), 0.046, band, 14, r2=0.002))
                        else:
                            m.add(cyl((x, y, top), (x, y, top + 0.17), 0.033, mm['steel'], 12))
                            m.add(cyl((x, y, top + 0.17), (x, y, top + 0.24), 0.033, glow(col, 1.5), 12, r2=0.004))
    m.build(0.2, 0.7)


# ------------------------------------------------------------------ projectiles (nose toward -Y)
def proj(kind):
    mm = M()
    m = Model()
    tint = mat('plain', 0xffffff, 0.3, 0, 2.5, 'tint')
    if kind == 'rocket':
        m.add(cyl((0, 0.24, 0), (0, -0.18, 0), 0.085, mm['white'], 20))
        m.add(loft([(0, -0.18, 0), (0, -0.28, 0), (0, -0.37, 0), (0, -0.42, 0)], [0.085, 0.068, 0.033, 0.001], mm['red'], 20))
        for y in (-0.08, 0.14):
            m.add(cyl((0, y + 0.015, 0), (0, y - 0.015, 0), 0.09, mm['dark'], 20))
        for i in range(4):
            a = i * PI / 2
            fin = prism([(0.08, 0.08), (0.27, 0.08), (0.34, 0.2), (0.24, 0.2)], 0.014, mm['red'], 0.003)
            m.add(fin.rot(0, a, 0))
        m.add(cyl((0, 0.24, 0), (0, 0.3, 0), 0.055, mm['dark'], 16, r2=0.075))
        m.add(crystal((0, 0.3, 0), 0.06, 0.3, glow(0xffa030, 4), (0, 1, 0), sides=10))
    elif kind == 'grenade':
        m.add(ball((0, 0, 0), (0.18, 0.22, 0.18), mat('paint', 0x2e3238, 0.4, 0.8), 24, 16))
        for y in (-0.09, 0.09):
            m.add(torus((0, y, 0), 0.165, 0.016, glow(0x51ff62, 2.5), 'Y', 32, 8))
        for i in range(8):
            a = i / 8 * math.tau
            m.add(loft([(math.cos(a) * r, y, math.sin(a) * r) for y, r in ((-0.17, 0.12), (-0.08, 0.172), (0.08, 0.172), (0.17, 0.12))], 0.012, mm['iron'], 6))
        m.add(cyl((0, 0.2, 0), (0, 0.29, 0), 0.065, mm['steel'], 16, r2=0.05))
        m.add(torus((0, 0.32, 0.01), 0.04, 0.009, mm['brass'], 'X', 16, 6))
    elif kind == 'nail':
        m.add(cyl((0, 0.3, 0), (0, -0.24, 0), 0.02, mm['steel'], 10))
        m.add(cyl((0, -0.24, 0), (0, -0.38, 0), 0.02, glow(0xffa040, 1.8), 10, r2=0.001))
        m.add(cyl((0, 0.3, 0), (0, 0.34, 0), 0.048, mm['brass'], 14))
        for y in (0.14, 0.18, 0.22):
            m.add(torus((0, y, 0), 0.022, 0.006, mm['iron'], 'Y', 12, 6))
    elif kind == 'spike':
        m.add(crystal((0, 0.25, 0), 0.085, 0.75, tint, (0, -1, 0)))
        for i in range(3):
            a = i / 3 * math.tau
            m.add(crystal((math.cos(a) * 0.05, 0.18, math.sin(a) * 0.05), 0.035, 0.32, tint, (math.cos(a) * 0.5, -1, math.sin(a) * 0.5)))
    elif kind == 'ice':
        for d in ((0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0.7, -0.5, 0.7), (-0.7, -0.5, -0.7)):
            m.add(crystal((0, 0, 0), 0.075, 0.27 if d[1] >= 0 else 0.34, tint, d))
    elif kind == 'orb':
        m.add(lumpy_core(0.13, tint))
        for ax in ('X', 'Y', 'Z'):
            m.add(torus((0, 0, 0), 0.2, 0.012, mm['dark'], ax, 32, 6))
    else:  # bolt
        m.add(loft([(0, -0.5, 0), (0, -0.34, 0), (0, 0, 0), (0, 0.45, 0)], [0.002, 0.06, 0.038, 0.002], tint, 10))
        for i in range(3):
            m.add(torus((0, -0.2 + i * 0.18, 0), 0.075 - i * 0.012, 0.008, tint, 'Y', 20, 6))
    m.build(0.15, 0.4)


def lumpy_core(r, m):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    for i, v in enumerate(bm.verts):
        v.co *= 1.0 + (0.22 if i % 3 == 0 else 0)
    p = Part([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], m, smooth=False)
    bm.free()
    return p


# ------------------------------------------------------------------ level fixtures
def door():
    """0.9 thick (X) x 4 wide (Y) x 5.5 tall, centred"""
    mm = M()
    m = Model()
    frame = mat('paint', 0x8f98a8, 0.45, 0.7)
    panel = mat('paint', 0x6c7688, 0.5, 0.65)
    m.add(Bx((0, 0, 0), (0.62, 3.96, 5.46), mm['dark'], 0.03))
    for s in (-1, 1):
        x = s * 0.36
        for y in (-1.86, 1.86):
            m.add(Bx((x, y, 0), (0.18, 0.27, 5.48), frame, 0.05))
        for z in (-2.62, 2.62):
            m.add(Bx((x, 0, z), (0.18, 3.5, 0.25), frame, 0.05))
        for z, h in ((-1.95, 0.95), (-0.05, 2.05), (1.95, 0.95)):
            m.add(Bx((s * 0.35, 0, z), (0.1, 3.28, h), panel, 0.07))
            m.add(bolts([(s * 0.405, y, z + dz) for y in (-1.48, 1.48) for dz in (-h / 2 + 0.14, h / 2 - 0.14)], mm['steel'], 0.055))
        for k in range(7):
            m.add(Bx((s * 0.415, 0, -0.62 + k * 0.19), (0.05, 2.0, 0.08), mm['dark'], 0.015))
        for z in (-1.3, 1.2):
            m.add(Bx((s * 0.43, 0, z), (0.05, 3.5, 0.2), mat('plain', 0xffffff, 0.3, 0, 2, 'tint'), 0.012))
        for k in range(9):
            y = -1.52 + k * 0.38
            m.add(Bx((s * 0.41, y, -2.36), (0.02, 0.18, 0.2), mm['hazard'], 0.003))
            m.add(Bx((s * 0.41, y + 0.19, -2.36), (0.02, 0.18, 0.2), mm['black'], 0.003))
        m.add(cyl((s * 0.38, 0, 1.95), (s * 0.45, 0, 1.95), 0.3, frame, 28))
        m.add(torus((s * 0.45, 0, 1.95), 0.2, 0.03, mm['dark'], 'X', 28, 8))
    m.build(0.3, 0.6)


def lamp():
    mm = M()
    m = Model()
    m.add(Bx((0, 0, 0.04), (1.6, 1.6, 0.14), mm['dark'], 0.04))
    lens = mat('plain', 0xffffff, 0.3, 0, 3, 'tint')
    for x in (-0.33, 0.33):
        for y in (-0.33, 0.33):
            m.add(Bx((x, y, -0.04), (0.56, 0.56, 0.06), lens, 0.02))
    for v in (-0.66, 0, 0.66):
        m.add(Bx((v, 0, -0.075), (0.06, 1.44, 0.04), mm['steel'], 0.008))
        m.add(Bx((0, v, -0.075), (1.44, 0.06, 0.04), mm['steel'], 0.008))
    m.add(bolts([(x, y, -0.04) for x in (-0.73, 0.73) for y in (-0.73, 0.73)], mm['steel'], 0.035))
    m.build(0.1, 0.4)


def ladder():
    """one metre of ladder, stacked at runtime"""
    mm = M()
    m = Model()
    for x in (-0.45, 0.45):
        m.add(cyl((x, 0, 0), (x, 0, 1.0), 0.045, mm['steel'], 10, bevel=False))
        m.add(Bx((x, 0.05, 0.5), (0.09, 0.09, 0.07), mm['dark'], 0.015))
    for z in (0.25, 0.75):
        m.add(cyl((-0.45, 0, z), (0.45, 0, z), 0.03, mm['hazard'], 10))
        for x in (-0.45, 0.45):
            m.add(torus((x, 0, z), 0.05, 0.014, mm['dark'], 'Z', 14, 6))
    m.build(0.1, 0.5)


def antigrav():
    """unit 1x1 footprint, scaled at runtime"""
    mm = M()
    m = Model()
    lit = mat('plain', 0xffffff, 0.3, 0, 2.5, 'tint')
    m.add(Bx((0, 0, 0), (1.0, 1.0, 0.45), mm['dark'], 0.03))
    for v in (-0.5, 0.5):
        m.add(Bx((v, 0, 0.06), (0.025, 1.02, 0.12), lit, 0.006))
        m.add(Bx((0, v, 0.06), (1.02, 0.025, 0.12), lit, 0.006))
    m.add(cyl((0, 0, -0.2), (0, 0, -0.55), 0.3, mm['iron'], 32, r2=0.2))
    for z, r in ((-0.3, 0.33), (-0.45, 0.27)):
        m.add(torus((0, 0, z), r, 0.018, lit, 'Z', 48, 6))
    m.add(cyl((0, 0, -0.55), (0, 0, -0.6), 0.17, lit, 32))
    for i in range(4):
        a = i * PI / 2 + PI / 4
        m.add(Bx((math.cos(a) * 0.42, math.sin(a) * 0.42, -0.34), (0.11, 0.11, 0.3), mm['steel'], 0.02))
        m.add(Bx((math.cos(a) * 0.42, math.sin(a) * 0.42, -0.5), (0.08, 0.08, 0.04), lit, 0.01))
    m.build(0.3, 0.6)


def elevator():
    """game X = blender X; cab mouth faces -X"""
    mm = M()
    m = Model()
    wall = mat('metal', 0x59667a, 0.45, 0.8)
    trim = mat('metal', 0x9aa4b8, 0.3, 0.9)
    lit = glow(0x9ad0ff, 2.5)
    m.add(Bx((3.7, 0, 2.1), (0.3, 7.6, 4.2), wall, 0.03))
    for s in (-1, 1):
        m.add(Bx((0, s * 3.85, 2.1), (7.6, 0.3, 4.2), wall, 0.03))
        for k in range(6):
            x = -3.0 + k * 1.22
            m.add(Bx((x, s * 3.66, 2.1), (0.12, 0.1, 3.9), trim, 0.025))
            if k < 5:
                m.add(Bx((x + 0.61, s * 3.68, 0.65), (0.98, 0.06, 0.9), mm['dark'], 0.02))
                m.add(Bx((x + 0.61, s * 3.68, 2.75), (0.98, 0.06, 1.7), mm['dark'], 0.02))
        m.add(cyl((-3.5, s * 3.55, 1.25), (3.5, s * 3.55, 1.25), 0.055, trim, 12))
        m.add(Bx((0, s * 3.67, 3.85), (6.6, 0.05, 0.08), lit, 0.01))
    for k in range(5):
        m.add(Bx((3.52, -2.8 + k * 1.4, 1.7), (0.06, 1.25, 3.1), mm['dark'], 0.02))
    m.add(Bx((0, 0, 4.2), (7.8, 7.8, 0.3), mm['dark'], 0.03))
    for y in (-1.6, 1.6):
        m.add(Bx((0, y, 4.02), (6.4, 0.55, 0.08), lit, 0.015))
        for x in (-3.2, 0, 3.2):
            m.add(Bx((x, y, 4.0), (0.12, 0.7, 0.12), trim, 0.02))
    m.add(Bx((0, 0, 0.04), (7.6, 7.6, 0.08), mm['iron'], 0.01))
    for i in range(15):
        m.add(Bx((-3.5 + i * 0.5, 0, 0.09), (0.3, 7.1, 0.05), wall, 0.012))
    m.add(Bx((3.46, -2.6, 1.7), (0.12, 0.8, 1.2), trim, 0.03))
    m.add(cyl((3.4, -2.6, 1.9), (3.34, -2.6, 1.9), 0.12, glow(0x40ff90, 3), 20))
    for k in range(3):
        m.add(cyl((3.4, -2.8 + k * 0.2, 1.4), (3.36, -2.8 + k * 0.2, 1.4), 0.05, mm['dark'], 12))
    m.add(Bx((3.5, 0, 3.55), (0.08, 3.0, 0.45), lit, 0.02))
    for k in range(3):
        m.add(prism([(0, 0), (0, 0)], 0.1, lit) if False else Bx((3.44, -0.7 + k * 0.7, 3.55), (0.04, 0.3, 0.3), mm['dark'], 0.01).rot(PI / 4, 0, 0, about=(3.44, -0.7 + k * 0.7, 3.55)))
    for s in (-1, 1):
        m.add(Bx((-3.9, s * 4.0, 2.2), (0.55, 0.55, 4.4), trim, 0.07))
        for k in range(8):
            m.add(Bx((-4.19, s * 4.0, 0.35 + k * 0.52), (0.03, 0.5, 0.25), mm['hazard'] if k % 2 else mm['black'], 0.004))
    m.add(Bx((-3.9, 0, 4.4), (0.6, 8.6, 0.55), trim, 0.08))
    m.add(Bx((-4.22, 0, 4.4), (0.05, 2.4, 0.22), glow(0x40ff90, 2), 0.01))
    m.build(0.9, 0.55)


def elevator_door():
    mm = M()
    m = Model()
    body = mat('metal', 0x7a869c, 0.4, 0.85)
    m.add(Bx((0, 0, 0), (0.22, 3.88, 3.98), body, 0.03))
    for s in (-1, 1):
        for z, h in ((-1.35, 0.95), (1.55, 0.6)):
            m.add(Bx((s * 0.12, 0, z), (0.05, 3.4, h), mm['dark'], 0.015))
        for y in (-1.6, 1.6):
            m.add(Bx((s * 0.13, y, 0), (0.06, 0.22, 3.7), mm['steel'], 0.02))
        m.add(Bx((s * 0.125, 0, 0.55), (0.05, 0.75, 1.15), mm['steel'], 0.02))
        m.add(Bx((s * 0.155, 0, 0.55), (0.02, 0.55, 0.95), glow(0x9ad0ff, 1.8), 0.008))
    m.build(0.2, 0.5)


def portal():
    mm = M()
    m = Model()
    lit = glow(0x66ffcc, 3)
    m.add(cyl((0, 0, 0), (0, 0, 0.12), 2.4, mm['dark'], 48))
    m.add(cyl((0, 0, 0.12), (0, 0, 0.18), 1.9, mm['iron'], 48))
    for r in (2.15, 1.55, 0.7):
        m.add(torus((0, 0, 0.19), r, 0.035, lit, 'Z', 72, 6))
    for i in range(4):
        a = i * PI / 2 + PI / 4
        d = V((math.cos(a), math.sin(a), 0))
        m.add(loft([d * 2.25 + V((0, 0, 0.1)), d * 2.4 + V((0, 0, 0.9)), d * 2.12 + V((0, 0, 1.85))], [(0.24, 0.18), (0.18, 0.13), (0.05, 0.05)], mm['steel'], 8, smooth=False))
        m.add(crystal(d * 2.12 + V((0, 0, 1.95)), 0.09, 0.4, lit))
    for i in range(3):
        R = 1.7 - i * 0.25
        n = m.node(f'ring{i}', (0, 0, 1.9))
        m.add(torus((0, 0, 1.9), R, 0.075 - i * 0.012, mm['steel'], 'Y', 64, 10), n)
        m.add(torus((0, 0, 1.9), R - 0.085, 0.022, lit, 'Y', 64, 6), n)
        for k in range(8):
            a = k / 8 * math.tau
            m.add(Bx((math.cos(a) * R, 0, 1.9 + math.sin(a) * R), (0.17, 0.2, 0.17), mm['dark'], 0.03).rot(0, -a, 0, about=(math.cos(a) * R, 0, 1.9 + math.sin(a) * R)), n)
    m.build(0.5, 0.5)


def mountain(seed):
    """radius 1, height 1, centred like a three.js ConeGeometry(1,1)"""
    mm = M()
    m = Model()
    rng = random.Random(seed)
    seg, rings = 40, 18
    off = V((seed * 5.1, seed * 1.7, seed * 3.3))
    verts = []
    for i in range(rings + 1):
        t = i / rings
        for k in range(seg):
            a = k / seg * math.tau
            d = V((math.cos(a), math.sin(a), 0))
            r = (1 - t) ** 1.18
            rid = 1 - abs(noise.noise(V((math.cos(a) * 2.6, math.sin(a) * 2.6, t * 1.4)) + off))
            r *= 0.66 + rid ** 2 * 0.5 + noise.fractal(d * 3 + V((0, 0, t * 6)) + off, 1.0, 2.0, 4) * 0.13
            z = -0.5 + t + noise.noise(d * 5 + V((0, 0, t * 9)) + off) * 0.035 * (1 if 0 < t < 1 else 0)
            verts.append(V((d.x * r, d.y * r, z)))
    rock, snow, faces, fm = mm['rock'], mm['snow'], [], []
    for i in range(rings):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            faces.append([a, b, b + seg, a + seg])
            zc = (verts[a].z + verts[b + seg].z) / 2
            fm.append(snow if zc > 0.17 + noise.noise(verts[a] * 7 + off) * 0.19 else rock)
    p = Part(verts, faces, rock, smooth=False)
    p.m = fm
    for f in faces:
        pass
    p.uv = [[(verts[i].x * 3 + verts[i].y * 1.5, verts[i].z * 4) for i in f] for f in faces]
    m.add(p)
    m.build(0.3, 0.55)


# ------------------------------------------------------------------ sky bodies (unit radius, unlit vertex colour)
def planet(kind):
    reset()
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6 if kind != 'charon' else 5, radius=1.0)
    verts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    m = mat('plain', 0xffffff, 0.9, tag=kind)
    ob = to_object('model', Part(verts, faces, m, smooth=True), auto_smooth=False)
    cols = []
    sun = V((0.55, -0.7, 0.45)).normalized()

    def L(c):
        return V(lin(c))
    for v in verts:
        n = noise.fractal(v * 2.2 + V((3, 1, 7)), 0.8, 2.0, 6)
        n2 = noise.fractal(v * 4 + V((9, 4, 2)), 0.7, 2.0, 5)
        if kind == 'earth':
            c = L(0x14478f).lerp(L(0x2a6ac0), max(0, min(1, n2 + 0.5)))
            if n > 0.12:
                c = L(0x2f6b34).lerp(L(0x9a7a4a), max(0, min(1, n2 * 1.6 + 0.3)))
            if abs(v.z) > 0.86 + n2 * 0.08:
                c = L(0xf0f4ff)
            cl = max(0, noise.fractal(V((v.x * 3, v.y * 3, v.z * 7)), 0.7, 2.0, 6) * 1.3)
            c = c.lerp(L(0xffffff), min(0.85, cl))
        elif kind == 'saturn':
            b = math.sin((v.z + n2 * 0.05) * 26) * 0.5 + 0.5
            c = L(0xc8a866).lerp(L(0xf0e0b0), b).lerp(L(0x9a7a4a), max(0, noise.noise(V((0, 0, v.z * 9)))))
        elif kind == 'neptune':
            b = noise.fractal(V((v.x * 0.8, v.y * 0.8, v.z * 8)), 0.8, 2.0, 5)
            c = L(0x1c3c9a).lerp(L(0x4a7ae8), max(0, min(1, b + 0.5)))
            if (v - V((0.3, -0.9, -0.2)).normalized()).length < 0.28 + n2 * 0.08:
                c = L(0x101c50)
        else:
            c = L(0x8a8290).lerp(L(0x4a4250), max(0, min(1, n * 1.5 + 0.4)))
            d = noise.voronoi(v * 5)[0][0]
            c *= 0.7 + min(1, d * 1.6) * 0.4
        lit = 0.07 + max(0, v.normalized().dot(sun) + 0.15) * 1.05
        c = c * lit
        cols += [c.x, c.y, c.z, 1.0]
    attr = ob.data.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    attr.data.foreach_set('color', cols)
    ob.data.color_attributes.active_color = attr
    if kind == 'saturn':
        p = Part()
        seg = 120
        radii = [1.35 + i * 0.075 for i in range(16)]
        rings_v, rings_f, rc = [], [], []
        for i, r in enumerate(radii[:-1]):
            if i == 8:
                continue
            r2 = r + 0.066
            base = len(rings_v)
            tone = V(lin([0xe8d69a, 0xc8b074, 0xf4e8c0, 0xa89060][i % 4]))
            for k in range(seg):
                a = k / seg * math.tau
                rings_v += [V((math.cos(a) * r, math.sin(a) * r, 0)), V((math.cos(a) * r2, math.sin(a) * r2, 0))]
                rc += [tone, tone * 0.85]
            for k in range(seg):
                a0, a1 = base + k * 2, base + ((k + 1) % seg) * 2
                rings_f.append([a0, a0 + 1, a1 + 1, a1])
                rings_f.append([a1, a1 + 1, a0 + 1, a0])
        rm = mat('plain', 0xfffffe, 0.9, tag='rings')
        rings_v2 = [v.copy() for v in rings_v]
        rob = to_object('rings', Part(rings_v2, rings_f, rm, smooth=True), auto_smooth=False)
        rob.rotation_euler = (math.radians(24), math.radians(12), 0)
        a2 = rob.data.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        a2.data.foreach_set('color', [x for c in rc for x in (c.x, c.y, c.z, 1.0)])
        rob.data.color_attributes.active_color = a2


def sky_antenna():
    mm = M()
    m = Model()
    for i in range(3):
        a = i / 3 * math.tau
        m.add(loft([(math.cos(a) * 2.2, math.sin(a) * 2.2, 0), (math.cos(a) * 0.35, math.sin(a) * 0.35, 26)], [0.22, 0.12], mm['iron'], 6))
    for k in range(9):
        z = k * 2.9
        r = 2.2 - 1.85 * z / 26
        for i in range(3):
            a, b = i / 3 * math.tau, (i + 1) / 3 * math.tau
            m.add(cyl((math.cos(a) * r, math.sin(a) * r, z), (math.cos(b) * r, math.sin(b) * r, z), 0.08, mm['steel'], 6, bevel=False))
            z2 = z + 2.9
            r2 = 2.2 - 1.85 * min(26, z2) / 26
            m.add(cyl((math.cos(a) * r, math.sin(a) * r, z), (math.cos(b) * r2, math.sin(b) * r2, min(26, z2)), 0.05, mm['steel'], 5, bevel=False))
    for z, a in ((15, 0.3), (19, 2.6), (22, 4.3)):
        c = (math.cos(a) * 1.7, math.sin(a) * 1.7, z)
        m.add(ball(c, (1.1, 0.3, 1.1), mm['white'], 20, 12).rot(0, 0, a + PI / 2, about=c))
    m.add(cyl((0, 0, 26), (0, 0, 31), 0.12, mm['steel'], 8))
    m.add(ball((0, 0, 31), 0.55, glow(0xc050ff, 4), 16, 12))
    m.build(2.0, 0.4)


def sky_dome():
    mm = M()
    m = Model()
    glass = mat('crystal', 0xd89050, 0.1, 0.4, 0.45)
    ribs = mat('metal', 0x6a5048, 0.5, 0.8)
    m.add(ball((0, 0, 0), 0.97, glass, 40, 24))
    for p in m.parts['model'][0].v:
        if p.z < 0:
            p.z *= 0.05
    for i in range(8):
        a = i / 8 * PI
        m.add(torus((0, 0, 0), 0.978, 0.012, ribs, 'Y', 48, 5, arc=PI).rot(PI, 0, a) if False else loft([(math.cos(a) * math.cos(t) * 0.978, math.sin(a) * math.cos(t) * 0.978, math.sin(t) * 0.978) for t in [PI * k / 24 for k in range(25)]], 0.011, ribs, 5))
    for t in (0.35, 0.75, 1.12):
        m.add(torus((0, 0, math.sin(t) * 0.975), math.cos(t) * 0.978, 0.009, ribs, 'Z', 64, 5))
    m.add(torus((0, 0, 0.02), 1.0, 0.045, ribs, 'Z', 72, 8))
    for i in range(14):
        a = i * 2.4
        r = 0.2 + (i % 5) * 0.14
        m.add(Bx((math.cos(a) * r, math.sin(a) * r, 0.1), (0.09, 0.09, 0.2 + (i % 4) * 0.09), mm['dark'], 0.008))
        m.add(Bx((math.cos(a) * r, math.sin(a) * r, 0.2 + (i % 4) * 0.045), (0.094, 0.094, 0.02), glow(0xffd080, 3), 0.002))
    m.build(0.2, 0.4)


# ------------------------------------------------------------------ arena landmarks (ground at z=0)
def spin(m, name, origin, axis, speed):
    """axis given in GAME space; speed rad/s -> read from the node name at runtime"""
    return m.node(f'spin_{axis}_{int(speed * 100)}_{name}', origin)


def landmark(planet_id):
    mm = M()
    m = Model()
    trim = {'earth': 0xc77aff, 'moon': 0xc8ecff, 'mars': 0x42dff5, 'jupiter': 0xffc366, 'saturn': 0xffdf9a, 'uranus': 0x65fff0, 'neptune': 0x70a8ff, 'pluto': 0xf08aff}[planet_id]
    lit = glow(trim, 3)
    if planet_id == 'earth':  # mine headframe
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.add(loft([(sx * 6, sy * 2.6, 9.5), (sx * 2.2, sy * 1.2, 20)], [0.34, 0.28], mm['wood2'], 8, smooth=False))
        for z, k in ((11.5, 0.8), (14.5, 0.55), (17.5, 0.3), (20, 0.05)):
            x, y = 2.2 + 3.8 * k, 1.2 + 1.4 * k
            for s in (-1, 1):
                m.add(Bx((0, s * y, z), (x * 2, 0.3, 0.3), mm['wood'], 0.05))
                m.add(Bx((s * x, 0, z), (0.3, y * 2, 0.3), mm['wood'], 0.05))
        for s in (-1, 1):
            m.add(Bx((s * 6.2, 0, 9.4), (0.7, 5.8, 0.5), mm['iron'], 0.08))
            for sy in (-1, 1):
                m.add(cyl((s * 5.6, sy * 2.4, 11), (s * 2.6, sy * 1.45, 17.8), 0.1, mm['iron'], 8))
        w = spin(m, 'wheel', (0, 0, 22), 'z', 0.9)
        m.add(torus((0, 0, 22), 2.0, 0.2, mm['iron'], 'Y', 40, 10), w)
        for i in range(8):
            a = i / 8 * math.tau
            m.add(cyl((0, 0, 22), (math.cos(a) * 2, 0, 22 + math.sin(a) * 2), 0.09, mm['steel'], 8), w)
        m.add(cyl((0, -0.9, 22), (0, 0.9, 22), 0.3, mm['dark'], 16))
        for s in (-1, 1):
            m.add(Bx((0, s * 0.9, 21), (0.6, 0.3, 2.3), mm['iron'], 0.07))
        m.add(cyl((2.0, 0, 22), (2.0, 0, 10), 0.05, mm['dark'], 6))
        b = spin(m, 'beacon', (0, 0, 25.2), 'y', 0.6)
        m.add(torus((0, 0, 25.2), 1.5, 0.14, lit, 'Z', 40, 8).rot(0.4, 0, 0, about=(0, 0, 25.2)), b)
        m.add(crystal((0, 0, 24.6), 0.4, 1.4, lit), b)
    elif planet_id == 'moon':
        m.add(cyl((0, 0, 8.5), (0, 0, 17), 0.75, mm['steel'], 20, r2=0.45))
        for i in range(4):
            a = i * PI / 2
            m.add(cyl((math.cos(a) * 3, math.sin(a) * 3, 8.6), (0, 0, 14), 0.14, mm['iron'], 8))
        d = spin(m, 'dish', (0, 0, 17.5), 'y', 0.12)
        dish = []
        for i in range(10):
            r = 7.0 * i / 9
            dish.append((r, (r / 7.0) ** 2 * 2.4))
        for side, off in ((0, 0.0), (1, -0.16)):
            verts = [V((math.cos(k / 48 * math.tau) * max(r, 0.01), math.sin(k / 48 * math.tau) * max(r, 0.01), z + off)) for r, z in dish for k in range(48)]
            faces = []
            for i in range(9):
                for k in range(48):
                    a, b = i * 48 + k, i * 48 + (k + 1) % 48
                    f = [a, b, b + 48, a + 48]
                    faces.append(f if side == 0 else f[::-1])
            m.add(Part(verts, faces, mm['white'] if side == 0 else mm['steel']).move(0, 0, 16.6).rot(0.6, 0, 0, about=(0, 0, 17)), d)
        rim = torus((0, 0, 19.0), 7.0, 0.16, lit, 'Z', 72, 8).rot(0.6, 0, 0, about=(0, 0, 17))
        m.add(rim, d)
        tip = V((0, 0, 21.5))
        tip.rotate(Euler((0, 0, 0)))
        focus = Part([V((0, 0, 21.2))], [], None).rot(0.6, 0, 0, about=(0, 0, 17)).v[0]
        for i in range(3):
            a = i / 3 * math.tau
            p = Part([V((math.cos(a) * 5, math.sin(a) * 5, 17.9))], [], None).rot(0.6, 0, 0, about=(0, 0, 17)).v[0]
            m.add(cyl(p, focus, 0.08, mm['steel'], 6), d)
        m.add(ball(focus, 0.55, lit, 14, 10), d)
    elif planet_id == 'mars':
        for sd in (-1, 1):
            for i in range(-2, 3):
                m.add(Bx((sd * 9, i * 2, 10.5), (0.9, 1.3, 7), mm['dark'], 0.15))
                m.add(Bx((sd * 8.5, i * 2, 11), (0.1, 0.55, 5), lit, 0.02))
            m.add(cyl((sd * 9, -5, 14.4), (sd * 9, 5, 14.4), 0.4, mm['iron'], 14))
        c = spin(m, 'core', (0, 0, 12), 'y', 0.18)
        m.add(cyl((0, 0, 8), (0, 0, 16), 2.2, glow(0xff824f, 1.6), 24), c)
        for i in range(8):
            a = i / 8 * math.tau
            m.add(cyl((math.cos(a) * 2.6, math.sin(a) * 2.6, 7.6), (math.cos(a) * 2.5, math.sin(a) * 2.5, 16.4), 0.2, mm['steel'], 10), c)
        for z in (7.6, 12, 16.4):
            m.add(cyl((0, 0, z - 0.3), (0, 0, z + 0.3), 2.95, mm['iron'], 32), c)
        r = spin(m, 'halo', (0, 0, 18.2), 'y', -0.4)
        m.add(torus((0, 0, 18.2), 4.7, 0.2, lit, 'Z', 64, 8).rot(0.35, 0, 0, about=(0, 0, 18.2)), r)
    elif planet_id == 'jupiter':
        m.add(cyl((0, 0, 9), (0, 0, 14), 2.6, mm['dark'], 16, r2=1.5))
        m.add(cyl((0, 0, 14), (0, 0, 22), 0.9, mm['steel'], 16, r2=0.35))
        for z in (10, 11.5, 13):
            m.add(torus((0, 0, z), 2.7 - (z - 9) * 0.2, 0.22, mm['brass'], 'Z', 48, 8))
        for i in range(4):
            h = spin(m, f'h{i}', (0, 0, 13.5 + i * 2.3), 'y', (-1 if i % 2 else 1) * (0.3 + i * 0.1))
            R = 3.6 - i * 0.45
            m.add(torus((0, 0, 13.5 + i * 2.3), R, 0.14, lit, 'Z', 56, 8).rot(0.3, 0, 0, about=(0, 0, 13.5 + i * 2.3)), h)
        m.add(ball((0, 0, 23), 1.3, glow(0xffe0a0, 4), 24, 16))
        for i in range(6):
            a = i / 6 * math.tau
            m.add(loft([(math.cos(a) * 0.5, math.sin(a) * 0.5, 20), (math.cos(a) * 2, math.sin(a) * 2, 22), (math.cos(a) * 1.4, math.sin(a) * 1.4, 24.2)], [0.14, 0.1, 0.02], mm['brass'], 8))
    elif planet_id == 'saturn':
        c = spin(m, 'crystal', (0, 0, 11.5), 'y', 0.3)
        cm = mat('crystal', 0xbfe9fc, 0.05, 0.35, 0.5)
        m.add(crystal((0, 0, 11.5), 2.6, 5.0, cm), c)
        m.add(crystal((0, 0, 11.5), 2.6, 3.6, cm, (0, 0, -1)), c)
        for i in range(7):
            a = i / 7 * math.tau
            m.add(crystal((math.cos(a) * 1.8, math.sin(a) * 1.8, 11), 0.7, 3.2, cm, (math.cos(a), math.sin(a), 0.6)), c)
        gold = mat('metal', 0xd8b868, 0.3, 0.9)
        for i, (r, tilt, ax, sp) in enumerate(((6.5, 0.5, 'y', -0.25), (9, -0.3, 'y', 0.2), (11, 0.18, 'y', 0.12))):
            n = spin(m, f'ring{i}', (0, 0, 12), ax, sp)
            m.add(torus((0, 0, 12), r, 0.2, gold, 'Z', 80, 8).rot(tilt, 0, 0, about=(0, 0, 12)), n)
            m.add(torus((0, 0, 12), r - 0.35, 0.07, lit, 'Z', 80, 6).rot(tilt, 0, 0, about=(0, 0, 12)), n)
    elif planet_id == 'uranus':
        c = spin(m, 'lens', (0, 0, 13), 'y', 0.2)
        m.add(lumpy_core(3.4, mat('crystal', 0x9de9f1, 0.04, 0.4, 0.45)).move(0, 0, 13), c)
        for i, (r, ax, tilt, axis, sp) in enumerate(((6, 'Y', 0.2, 'y', -0.18), (8.5, 'Z', 0.9, 'y', 0.14))):
            n = spin(m, f'r{i}', (0, 0, 13), axis, sp)
            m.add(torus((0, 0, 13), r, 0.22, mm['steel'], ax, 80, 8).rot(tilt, 0, 0, about=(0, 0, 13)), n)
            m.add(torus((0, 0, 13), r - 0.4, 0.08, lit, ax, 80, 6).rot(tilt, 0, 0, about=(0, 0, 13)), n)
        for i in range(10):
            a = i / 10 * math.tau
            m.add(crystal((math.cos(a) * 3.2, math.sin(a) * 3.2, 9), 0.6, 2.5 + (i % 3), mat('ice', 0x97dce7, 0.12, 0.3, 0.2), (math.cos(a) * 0.3, math.sin(a) * 0.3, 1)))
    elif planet_id == 'neptune':
        t = spin(m, 'tank', (0, 0, 12), 'y', 0.07)
        m.add(cyl((0, 0, 8), (0, 0, 15), 3.9, mat('crystal', 0x2a78d0, 0.05, 0.4, 0.5), 32), t)
        m.add(ball((0, 0, 15), (3.9, 3.9, 1.6), mat('crystal', 0x439eff, 0.05, 0.4, 0.55), 32, 16), t)
        for i in range(10):
            a = i / 10 * math.tau
            m.add(cyl((math.cos(a) * 4.1, math.sin(a) * 4.1, 7.5), (math.cos(a) * 4.1, math.sin(a) * 4.1, 15.5), 0.16, mm['iron'], 8), t)
        for z in (8, 11.5, 15):
            m.add(torus((0, 0, z), 4.2, 0.28, mm['brass'], 'Z', 72, 8))
        m.add(cyl((0, 0, 16.4), (0, 0, 19), 0.3, mm['steel'], 12))
        m.add(ball((0, 0, 19.4), 0.8, lit, 18, 12))
    else:
        ob = mat('rock', 0x2a1838, 0.25, 0.6, 0.05)
        m.add(loft([(0, 0, 6), (0, 0, 8), (0, 0, 21), (0, 0, 25)], [2.6, 3.0, 1.9, 0.02], ob, 4, smooth=False, twist=0))
        for i in range(4):
            a = i * PI / 2
            d = V((math.cos(a), math.sin(a), 0))
            for k in range(8):
                m.add(Bx(d * (2.9 - k * 0.14) + V((0, 0, 8.8 + k * 1.5)), (0.22, 0.22, 0.6), lit, 0.03))
            m.add(crystal(d * 4.2 + V((0, 0, 8)), 0.7, 5, ob, d * 0.25 + V((0, 0, 1))))
        for i, (z, sp) in enumerate(((10, 0.32), (16, -0.25), (22, 0.32))):
            n = spin(m, f'h{i}', (0, 0, z), 'y', sp)
            m.add(torus((0, 0, z), 4.6 - i * 0.7, 0.16, lit, 'Z', 56, 8).rot(0.3, 0, 0, about=(0, 0, z)), n)
            for k in range(3):
                a = k / 3 * math.tau
                m.add(crystal(((4.6 - i * 0.7) * math.cos(a), (4.6 - i * 0.7) * math.sin(a), z - 0.6), 0.3, 1.6, ob), n)
    m.build(1.5, 0.55)


def mast():
    mm = M()
    m = Model()
    m.add(Bx((0, 0, 0.2), (1.3, 1.3, 0.4), mm['dark'], 0.08))
    for i in range(4):
        a = i * PI / 2 + PI / 4
        m.add(loft([(math.cos(a) * 0.45, math.sin(a) * 0.45, 0.3), (math.cos(a) * 0.2, math.sin(a) * 0.2, 6)], [0.07, 0.05], mm['steel'], 6))
    for k in range(7):
        z = 0.7 + k * 0.82
        m.add(torus((0, 0, z), 0.44 - 0.24 * z / 6, 0.035, mm['iron'], 'Z', 4, 6))
    m.add(Bx((0, 0, 6.15), (1.7, 0.55, 0.3), mm['dark'], 0.07))
    for x in (-0.55, 0.55):
        m.add(Bx((x, -0.29, 6.15), (0.45, 0.06, 0.18), mat('plain', 0xffffff, 0.3, 0, 3, 'tint'), 0.02))
    m.build(0.4, 0.5)


JOBS = {
    'crate_wood': (lambda: crate('wood'), 'crates'), 'crate_metal': (lambda: crate('metal'), 'crates'),
    'tree_pine_a': (lambda: pine(1), 'trees'), 'tree_pine_b': (lambda: pine(2), 'trees'), 'tree_cottonwood': (lambda: cottonwood(3), 'trees'),
    'pickup_health': (lambda: pickup('health'), 'pickups'), 'pickup_armor': (lambda: pickup('armor'), 'pickups'),
    **{f'pickup_ammo_{t}': ((lambda t=t: pickup('ammo_' + t)), 'pickups') for t in ['pellets', 'shells', 'bullets', 'nails', 'grenades', 'cells', 'rockets', 'slugs', 'vector']},
    **{f'proj_{k}': ((lambda k=k: proj(k)), 'projectiles') for k in ['rocket', 'grenade', 'nail', 'spike', 'ice', 'orb', 'bolt']},
    'door': (door, 'level'), 'lamp': (lamp, 'level'), 'ladder': (ladder, 'level'), 'antigrav': (antigrav, 'level'), 'elevator': (elevator, 'level'),
    'elevator_door': (elevator_door, 'level'), 'portal': (portal, 'level'), 'mountain_a': (lambda: mountain(1), 'level'), 'mountain_b': (lambda: mountain(2), 'level'),
    **{f'planet_{k}': ((lambda k=k: planet(k)), 'sky') for k in ['earth', 'saturn', 'neptune', 'charon']},
    'sky_antenna': (sky_antenna, 'sky'), 'sky_dome': (sky_dome, 'sky'),
    **{f'landmark_{k}': ((lambda k=k: landmark(k)), 'landmarks') for k in ['earth', 'moon', 'mars', 'jupiter', 'saturn', 'uranus', 'neptune', 'pluto']},
    'mast': (mast, 'landmarks'),
}

if __name__ == '__main__':
    for name, (fn, cat) in JOBS.items():
        if sys.argv[1:] and not any(name.startswith(a) for a in sys.argv[1:]):
            continue
        reset()
        fn()
        export(name, cat)
        print('built', name, flush=True)
