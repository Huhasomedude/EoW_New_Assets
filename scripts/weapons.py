"""First-person arsenal with articulated SiC hands.
Coordinates below are written in GAME space (x right, y up, -z forward) and converted."""
import math, sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
from common import *

V = Vector
PI = math.pi


def T(x, y, z):
    return V((x, -z, y))


class W:
    def __init__(self):
        self.root = empty('weapon')
        self.groups = {}   # name -> [Part, origin, parent]
        self.order = []
        self.group('body', (0, 0, 0))

    def group(self, name, origin, parent=None):
        self.groups[name] = [Part(), T(*origin), parent]
        self.order.append(name)
        return name

    def add(self, part, g='body'):
        self.groups[g][0].add(part)
        return part

    def build(self):
        self.obj = {}
        for n in self.order:
            part, origin, parent = self.groups[n]
            par = self.obj[parent] if parent else self.root
            if part.v:
                self.obj[n] = to_object(n, part, par, origin)
            else:
                self.obj[n] = empty(n, origin, par)
        bake_ao([o for o in self.obj.values() if o.type == 'MESH'], 0.05, 0.65, 12)
        return self.obj


# ---- primitives in game coordinates
def B(w, h, d, x, y, z, m, bev=0.005, rx=0.0):
    p = box(T(x, y, z), (w, d, h), m, bev, seg=2)
    if rx:
        p.rot(rx, 0, 0, about=T(x, y, z))
    return p


def C(r, ln, x, y, z, m, seg=18, rf=None):
    """cylinder along the barrel axis centred at (x,y,z); rf = front radius"""
    return cyl(T(x, y, z + ln / 2), T(x, y, z - ln / 2), r, m, seg, r2=rf)


def Cy(r, a, b, m, seg=16, r2=None):
    return cyl(T(*a), T(*b), r, m, seg, r2=r2)


def Pr(profile, width, m, bev=0.006, x=0.0):
    """profile in game (z, y) pairs"""
    return prism([(-z, y) for z, y in profile], width, m, bev, x)


def Tr(x, y, z, R, r, m, seg=28, axis='Y'):
    return torus(T(x, y, z), R, r, m, axis, seg, 8)


def S(x, y, z, r, m, seg=12):
    return ball(T(x, y, z), r, m, seg, max(6, seg - 3))


def screws(pts, m, r=0.0045):
    p = Part()
    for x, y, z in pts:
        d = 1 if x >= 0 else -1
        p.add(cyl(T(x - d * 0.002, y, z), T(x + d * 0.003, y, z), r, m, 8))
    return p


def mats():
    return dict(
        steel=mat('metal', 0x8b919b, 0.28, 0.95), blued=mat('metal', 0x2a3140, 0.3, 0.95), dark=mat('metal', 0x23262d, 0.42, 0.85),
        black=mat('paint', 0x14151a, 0.55, 0.5), wood=mat('wood', 0x7a4520, 0.42), wood2=mat('wood', 0x4e2a12, 0.48),
        brass=mat('metal', 0xc99a3a, 0.3, 1.0), copper=mat('metal', 0xb8693a, 0.34, 1.0), rubber=mat('leather', 0x17181c, 0.8),
        sic=mat('metal', 0x2a303c, 0.38, 0.8), plate=mat('paint', 0x49566a, 0.34, 0.7), joint=mat('leather', 0x14171c, 0.6, 0.3),
        neon=mat('plain', 0x28e8ff, 0.3, 0, 2.2))


# ------------------------------------------------------------------ hands
def hand(w, name, side, M, kind='grip'):
    """side +1 = right. Origin = palm centre."""
    w.group(name, (0, 0, 0))
    g = name
    sic, plate, joint, neon = M['sic'], M['plate'], M['joint'], M['neon']

    def finger(path, r):
        for i in range(len(path) - 1):
            a, b = V(T(*path[i])), V(T(*path[i + 1]))
            d = b - a
            w.add(loft([a + d * 0.06, a + d * 0.5, b - d * 0.06], [r * (1 - i * 0.12), r * (1.12 - i * 0.12), r * (0.92 - i * 0.12)], plate if i % 2 == 0 else sic, 10), g)
            w.add(ball(a, r * (0.98 - i * 0.1), joint, 8, 6), g)
        w.add(ball(V(T(*path[-1])), r * 0.62, joint, 8, 6), g)

    s = side
    if kind == 'grip':      # palm beside a pistol grip, fingers wrapping the front
        w.add(B(0.026, 0.078, 0.064, s * 0.04, 0.0, 0.004, sic, 0.011), g)
        w.add(B(0.012, 0.064, 0.05, s * 0.056, 0.002, 0.004, plate, 0.005), g)
        w.add(B(0.004, 0.006, 0.046, s * 0.063, 0.012, 0.004, neon, 0.001), g)
        for k in range(3):
            y = 0.008 - k * 0.024
            finger([(s * 0.04, y, -0.026), (s * 0.018, y - 0.003, -0.054), (-s * 0.018, y - 0.006, -0.054), (-s * 0.036, y - 0.008, -0.032)], 0.0112)
        finger([(s * 0.036, 0.034, -0.02), (s * 0.02, 0.044, -0.056), (s * 0.008, 0.042, -0.086)], 0.0105)
        finger([(s * 0.03, 0.028, 0.026), (-s * 0.01, 0.048, 0.022), (-s * 0.036, 0.04, -0.008)], 0.0125)
        wrist = (s * 0.046, -0.012, 0.052)
    else:                   # palm underneath a fore-end
        w.add(B(0.078, 0.026, 0.078, s * 0.004, -0.04, 0.0, sic, 0.011), g)
        w.add(B(0.06, 0.01, 0.062, s * 0.004, -0.056, 0.0, plate, 0.004), g)
        for k in range(4):
            z = -0.032 + k * 0.022
            finger([(s * 0.034, -0.04, z), (s * 0.058, -0.012, z), (s * 0.052, 0.022, z - 0.002)], 0.0102)
        finger([(-s * 0.036, -0.034, 0.018), (-s * 0.057, -0.006, -0.004), (-s * 0.052, 0.018, -0.034)], 0.0122)
        wrist = (-s * 0.012, -0.05, 0.05)
    wx, wy, wz = wrist
    end = (wx + s * 0.11, wy - 0.15, wz + 0.34)

    def along(t):
        return (wx + (end[0] - wx) * t, wy + (end[1] - wy) * t, wz + (end[2] - wz) * t)
    w.add(S(*wrist, 0.033, joint, 14), g)
    w.add(Cy(0.03, along(0.03), along(0.12), M['steel'], 18), g)
    w.add(Cy(0.035, along(0.11), along(0.17), joint, 18), g)
    w.add(loft([T(*along(t)) for t in (0.17, 0.32, 0.62, 0.8)], [0.037, 0.047, 0.051, 0.046], sic, 12, smooth=False), g)
    w.add(loft([T(*along(t)) for t in (0.82, 1.0, 1.25)], [0.04, 0.048, 0.056], joint, 14), g)
    for t in (0.2, 0.77):
        a, b = along(t), along(t + 0.035)
        w.add(Cy(0.0505, a, b, plate, 12), g)
    for off in (-0.022, 0.022):
        a, b = along(0.02), along(0.3)
        w.add(Cy(0.005, (a[0] + off, a[1] + 0.028, a[2]), (b[0] + off, b[1] + 0.046, b[2]), M['steel'], 8), g)
    a, b = along(0.3), along(0.7)
    w.add(Cy(0.0042, (a[0], a[1] + 0.052, a[2]), (b[0], b[1] + 0.054, b[2]), neon, 8), g)


def place(o, game_pos, rx=0.0, ry=0.0, rz=0.0):
    o.location = T(*game_pos)
    o.rotation_euler = (rx, -rz, ry)


def K(x, y, z):
    """offset in game space -> blender delta"""
    return tuple(T(x, y, z))


def ss(a, b, v):
    t = max(0, min(1, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


Z3 = (0, 0, 0)


def muzzle_at(w, pos):
    w.group('muzzle', pos)


def grip_wood(w, M, top=(0.02, -0.04), m=None, z=0.045):
    """ergonomic pistol grip"""
    m = m or M['wood']
    prof = [(z - 0.03, -0.035), (z + 0.035, -0.035), (z + 0.055, -0.08), (z + 0.085, -0.17), (z + 0.078, -0.19), (z + 0.022, -0.186), (z + 0.012, -0.15), (z - 0.015, -0.085)]
    w.add(Pr(prof, 0.046, m, 0.014))
    w.add(screws([(0.024, -0.09, z + 0.028), (0.024, -0.15, z + 0.05), (-0.024, -0.09, z + 0.028), (-0.024, -0.15, z + 0.05)], M['brass'], 0.006))


def trigger(w, M, z=-0.005, y=-0.055):
    w.add(Pr([(z - 0.045, y + 0.02), (z - 0.05, y - 0.028), (z - 0.035, y - 0.045), (z + 0.035, y - 0.045), (z + 0.045, y - 0.02), (z + 0.035, y - 0.02), (z + 0.028, y - 0.035), (z - 0.03, y - 0.035), (z - 0.038, y - 0.022), (z - 0.034, y + 0.02)], 0.014, M['blued'], 0.002))
    w.add(Pr([(z + 0.004, y + 0.012), (z + 0.016, y + 0.012), (z + 0.006, y - 0.008), (z + 0.01, y - 0.028), (z - 0.002, y - 0.024), (z - 0.006, y - 0.006)], 0.007, M['steel'], 0.0015))


# ------------------------------------------------------------------ weapons
def revolver(w, M):
    steel, blued, brass = M['steel'], M['blued'], M['brass']
    # frame: top strap, standing breech, lower
    w.add(Pr([(0.07, -0.055), (0.085, -0.01), (0.07, 0.045), (0.035, 0.072), (0.02, 0.072), (0.02, 0.052), (-0.19, 0.052), (-0.19, 0.072), (-0.21, 0.072), (-0.235, 0.05), (-0.235, -0.03), (-0.2, -0.045), (-0.15, -0.05), (-0.05, -0.062), (0.02, -0.068)], 0.042, blued, 0.006))
    # remove the look of a solid block: cylinder window liners
    w.add(B(0.046, 0.012, 0.19, 0, 0.066, -0.085, blued, 0.004))
    grip_wood(w, M, z=0.045)
    w.add(Cy(0.013, (-0.024, -0.105, 0.085), (0.024, -0.105, 0.085), M['brass'], 16))
    trigger(w, M, -0.02, -0.062)
    # octagonal barrel, rib, ejector rod
    w.add(cyl(T(0, 0.036, -0.21), T(0, 0.036, -0.63), 0.028, blued, 8))
    w.add(Tr(0, 0.036, -0.632, 0.019, 0.006, steel, 24))
    w.add(C(0.0135, 0.004, 0, 0.036, -0.632, M['black'], 20))
    w.add(B(0.016, 0.012, 0.4, 0, 0.068, -0.42, blued, 0.002))
    for k in range(14):
        w.add(B(0.017, 0.003, 0.011, 0, 0.0755, -0.26 - k * 0.025, M['dark'], 0.0006))
    w.add(Pr([(-0.615, 0.072), (-0.575, 0.072), (-0.6, 0.102), (-0.612, 0.102)], 0.007, brass, 0.0015))
    w.add(S(0, 0.098, -0.612, 0.0055, mat('plain', 0xffb040, 0.3, 0, 2)))
    w.add(C(0.0115, 0.3, 0, -0.002, -0.39, steel, 14))
    w.add(C(0.0145, 0.03, 0, -0.002, -0.54, blued, 14))
    w.add(B(0.02, 0.024, 0.035, 0, 0.008, -0.55, blued, 0.003))
    w.add(screws([(0.022, 0.01, -0.21), (0.022, -0.035, 0.03), (-0.022, 0.01, -0.21), (-0.022, -0.035, 0.03), (0.022, 0.035, 0.04)], steel))
    # engraved brass medallion: the twin peaks
    w.add(Pr([(0.0, -0.04), (0.018, -0.008), (0.028, -0.024), (0.045, -0.002), (0.062, -0.04)], 0.002, brass, 0.0, x=0.0222))
    # rear sight
    for x in (-0.011, 0.011):
        w.add(B(0.008, 0.012, 0.014, x, 0.079, 0.012, blued, 0.001))
    # hammer
    w.group('hammer', (0, 0.035, 0.055))
    w.add(Pr([(0.045, 0.03), (0.062, 0.07), (0.082, 0.096), (0.1, 0.1), (0.098, 0.088), (0.085, 0.082), (0.078, 0.055), (0.07, 0.025)], 0.016, steel, 0.003), 'hammer')
    # swing-out cylinder
    w.group('crane', (-0.0, -0.038, -0.09))
    w.group('drum', (0, 0.012, -0.09), 'crane')
    d = w.add(C(0.05, 0.142, 0, 0.012, -0.09, blued, 36), 'drum')
    for i in range(6):
        a = i / 6 * math.tau + PI / 6
        fx, fy = math.cos(a) * 0.0505, 0.012 + math.sin(a) * 0.0505
        w.add(cyl(T(fx, fy, -0.115), T(fx, fy, -0.158), 0.0085, M['black'], 10), 'drum')
    for i in range(6):
        a = i / 6 * math.tau + PI / 2
        cx, cy = math.cos(a) * 0.031, 0.012 + math.sin(a) * 0.031
        w.add(Tr(cx, cy, -0.162, 0.0125, 0.0022, steel, 20), 'drum')
        w.add(C(0.0108, 0.003, cx, cy, -0.161, M['black'], 16), 'drum')
        w.group(f'shell{i}', (cx, cy, -0.09), 'drum')
        w.add(C(0.0105, 0.12, cx, cy, -0.085, brass, 16), f'shell{i}')
        w.add(C(0.0135, 0.008, cx, cy, -0.018, brass, 18), f'shell{i}')
        w.add(C(0.0042, 0.004, cx, cy, -0.013, steel, 10), f'shell{i}')
        w.add(C(0.0098, 0.022, cx, cy, -0.151, M['copper'], 16, 0.004), f'shell{i}')
    muzzle_at(w, (0, 0.036, -0.645))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M, 'under')
    o = w.build()
    place(o['hand_R'], (0, -0.11, 0.095), -0.35)
    place(o['hand_L'], (-0.028, -0.165, 0.125), -0.3, 0.45, 0.3)
    base_l = o['hand_L'].location.copy()

    def fire(t):
        cock = ss(0.08, 0.55, t) - ss(0.93, 1.0, t)
        return {o['hammer']: (Z3, (0.75 * cock, 0, 0)), o['hand_L']: (Z3, Z3)}

    def reload(t):
        sw = ss(0.0, 0.16, t) * (1 - ss(0.84, 0.98, t))
        d = {o['crane']: (K(-0.06 * sw, -0.012 * sw, 0), (0, -0.55 * sw, 0))}
        ins = ss(0.60, 0.82, t)
        for i in range(6):
            z = 0.0
            if 0.14 <= t < 0.22:
                z = ss(0.14, 0.22, t) * 0.07
            elif 0.22 <= t < 0.6:
                z = 0.6      # ejected and falling
            elif t >= 0.6:
                z = (1 - ins) * 0.14
            fall = ss(0.22, 0.42, t) * (1 if t < 0.6 else 0)
            d[o[f'shell{i}']] = (K((i % 3 - 1) * 0.04 * fall, -0.5 * fall * fall, min(z, 0.14) + 0.09 * fall), (fall * (3 + i), 0, fall * (2 - i * 0.3)))
        d[o['hand_L']] = (K(0.17 * sw, 0.13 * sw, -0.2 * sw + 0.1 * sw * math.sin(ss(0.55, 0.85, t) * PI)), (0, 0, -0.4 * sw))
        return d

    animate_objects('fire', 12, fire)
    animate_objects('reload', 33, reload)


def powerline(w, M):
    steel, blued, brass, dark = M['steel'], M['blued'], M['brass'], M['dark']
    frame = mat('paint', 0x1d2230, 0.42, 0.65)
    red, white = mat('paint', 0xd02828, 0.4, 0.2), mat('paint', 0xeeeeee, 0.4, 0.2)
    w.add(Pr([(0.14, -0.04), (0.145, 0.04), (0.11, 0.055), (-0.19, 0.055), (-0.22, 0.035), (-0.22, -0.03), (-0.12, -0.045), (0.05, -0.052)], 0.062, frame, 0.012))
    w.add(B(0.04, 0.008, 0.28, 0, 0.058, -0.04, blued, 0.002))
    w.add(C(0.0185, 0.82, 0, 0.036, -0.6, blued, 24))
    w.add(C(0.024, 0.05, 0, 0.036, -0.985, dark, 24))
    w.add(C(0.011, 0.006, 0, 0.036, -1.012, M['black'], 18))
    tube = mat('paint', 0x2a70c0, 0.18, 0.8, 0.25)
    w.add(C(0.026, 0.52, 0, -0.018, -0.45, tube, 24))
    for i, z in enumerate((-0.28, -0.44, -0.6)):
        w.add(C(0.031, 0.02, 0, -0.018, z, steel, 24))
        w.add(Tr(0, -0.018, z, 0.031, 0.0035, mat('plain', 0x40d0ff, 0.3, 0, 1.5), 28))
    for z in (-0.19, -0.71):
        w.add(C(0.029, 0.034, 0, -0.018, z, brass, 24))
    w.add(B(0.03, 0.07, 0.022, 0, 0.012, -0.71, frame, 0.006))
    trigger(w, M, 0.015, -0.048)
    # rear notch + front bead
    w.add(B(0.032, 0.008, 0.036, 0, 0.065, -0.14, dark, 0.002))
    for x in (-0.012, 0.012):
        w.add(B(0.009, 0.022, 0.009, x, 0.078, -0.152, dark, 0.0015))
        w.add(S(x * 0.95, 0.083, -0.146, 0.0026, mat('plain', 0xdff8ff, 0.3, 0, 2)))
    w.add(B(0.016, 0.01, 0.04, 0, 0.058, -0.97, dark, 0.002))
    w.add(B(0.005, 0.024, 0.014, 0, 0.071, -0.975, dark, 0.001))
    w.add(S(0, 0.0835, -0.971, 0.0045, mat('plain', 0xff7a22, 0.3, 0, 3)))
    # monte-carlo stock with checkered grip, racing stripe and butt pad
    w.add(Pr([(0.12, 0.028), (0.2, 0.004), (0.3, 0.012), (0.54, -0.006), (0.555, -0.14), (0.46, -0.13), (0.27, -0.075), (0.2, -0.095), (0.17, -0.165), (0.105, -0.17), (0.095, -0.075), (0.1, -0.035)], 0.052, M['wood'], 0.016))
    w.add(Pr([(0.545, 0.0), (0.585, -0.005), (0.592, -0.142), (0.556, -0.146)], 0.058, M['rubber'], 0.008))
    for z, m in ((0.36, red), (0.338, white)):
        w.add(B(0.054, 0.075, 0.013 if m == white else 0.026, 0, -0.046, z, m, 0.003))
    # side pressure gauge
    w.add(B(0.009, 0.034, 0.155, -0.036, 0.02, -0.05, dark, 0.003))
    for i in range(10):
        w.group(f'press{i}', (-0.042, 0.02, -0.11 + i * 0.013))
        w.add(B(0.004, 0.019, 0.009, -0.042, 0.02, -0.11 + i * 0.013, mat('plain', 0x40e8ff, 0.3, 0, 2), 0.001), f'press{i}')
    w.group('led', (-0.038, 0.047, -0.14))
    w.add(S(-0.036, 0.047, -0.14, 0.007, mat('plain', 0x44ff66, 0.3, 0, 3)), 'led')
    w.add(screws([(0.033, 0.0, -0.18), (0.033, -0.02, 0.09), (0.033, 0.028, 0.1), (-0.033, -0.022, -0.18), (-0.033, -0.022, 0.09)], steel))
    # bolt
    w.group('bolt', (0.042, 0.026, -0.04))
    w.add(C(0.012, 0.14, 0.03, 0.026, -0.04, steel, 16), 'bolt')
    w.add(Cy(0.0065, (0.035, 0.026, 0.0), (0.082, 0.014, 0.012), steel, 10), 'bolt')
    w.add(S(0.088, 0.012, 0.013, 0.016, brass, 16), 'bolt')
    w.group('pellet', (0, 0.03, -0.04))
    w.add(loft([T(0, 0.03, z) for z in (-0.02, -0.027, -0.038, -0.046, -0.053)], [0.009, 0.008, 0.0095, 0.008, 0.001], mat('metal', 0xa8a8b4, 0.4, 0.9), 14), 'pellet')
    # under-lever pump
    w.group('lever', (0, -0.035, -0.69))
    w.add(Pr([(-0.66, -0.036), (-0.66, -0.078), (-0.62, -0.09), (-0.3, -0.086), (-0.26, -0.07), (-0.27, -0.042), (-0.3, -0.036)], 0.064, M['wood'], 0.016), 'lever')
    for k in range(9):
        w.add(B(0.068, 0.03, 0.008, 0, -0.064, -0.58 + k * 0.032, M['wood2'], 0.002), 'lever')
    w.add(B(0.02, 0.012, 0.36, 0, -0.04, -0.49, steel, 0.003), 'lever')
    w.add(Cy(0.012, (-0.036, -0.04, -0.685), (0.036, -0.04, -0.685), steel, 14), 'lever')
    muzzle_at(w, (0, 0.036, -1.03))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M, 'under')
    o = w.build()
    place(o['hand_R'], (0, -0.092, 0.145), -0.3)
    place(o['hand_L'], (0, -0.058, -0.4), -0.05)

    def pump(t):
        a = math.sin(t * PI) * 1.15
        rz = 0.29
        return {o['lever']: (Z3, (-a, 0, 0)), o['hand_L']: (K(0, -math.sin(a) * rz, -(1 - math.cos(a)) * rz), (-a * 0.45, 0, 0))}

    def reload(t):
        pull = ss(0, 0.08, t) * (1 - ss(0.82, 0.92, t))
        hk = ss(0.05, 0.2, t) * (1 - ss(0.78, 0.92, t))
        pk, ins = ss(0.12, 0.35, t), ss(0.7, 0.8, t)
        start = V((0.0, -0.3, 0.2))
        mid = V((0.02, 0.085, -0.005))
        end = V((0.0, 0.0, 0.0))
        p = start.lerp(mid, pk).lerp(end, ins)
        if t <= 0.1 or t >= 0.82:
            p = V((0, 0, 0))
        hp = V((0.075, 0.06, 0.4)) * hk + V((p.x * 0.3, (p.y) * 0.5, 0)) * hk
        return {o['bolt']: (K(0, 0, pull * 0.11), Z3), o['pellet']: (K(*p), Z3), o['hand_L']: (K(*hp), (0, -0.5 * hk, -0.5 * hk))}

    animate_objects('pump', 13, pump)
    animate_objects('reload', 60, reload)


def scatter(w, M):
    steel, blued, brass, dark = M['steel'], M['blued'], M['brass'], M['dark']
    orange = mat('paint', 0xe87a3a, 0.4, 0.5)
    recv = mat('metal', 0x4a3a34, 0.34, 0.9)
    w.add(Pr([(0.16, -0.045), (0.15, 0.035), (0.11, 0.058), (-0.15, 0.058), (-0.16, -0.055), (-0.09, -0.06), (0.09, -0.06)], 0.08, recv, 0.012))
    w.add(B(0.03, 0.016, 0.2, 0, 0.063, -0.01, orange, 0.005))
    w.add(B(0.004, 0.045, 0.11, 0.041, 0.018, -0.02, M['black'], 0.001))
    w.add(B(0.004, 0.026, 0.09, 0.0425, 0.02, -0.005, steel, 0.0015))
    w.add(screws([(0.042, -0.035, 0.09), (0.042, -0.035, -0.1), (-0.042, -0.035, 0.09), (-0.042, -0.035, -0.1), (0.042, 0.035, 0.11), (-0.042, 0.035, 0.11)], steel, 0.006))
    w.add(C(0.033, 0.62, 0, 0.032, -0.46, blued, 28))
    w.add(C(0.02, 0.006, 0, 0.032, -0.797, M['black'], 20))
    w.add(C(0.024, 0.5, 0, -0.032, -0.41, dark, 22))
    w.add(C(0.028, 0.03, 0, -0.032, -0.675, brass, 22))
    # ventilated heat rib + choke
    w.add(B(0.022, 0.008, 0.56, 0, 0.075, -0.44, dark, 0.002))
    for k in range(12):
        w.add(B(0.012, 0.012, 0.016, 0, 0.066, -0.19 - k * 0.047, dark, 0.002))
    w.add(S(0, 0.087, -0.715, 0.006, mat('plain', 0xffc070, 0.3, 0, 2)))
    w.add(C(0.0395, 0.045, 0, 0.032, -0.77, orange, 28))
    for i in range(8):
        a = i / 8 * math.tau
        w.add(B(0.006, 0.006, 0.026, math.cos(a) * 0.04, 0.032 + math.sin(a) * 0.04, -0.77, M['black'], 0.001))
    w.add(B(0.02, 0.08, 0.018, 0, 0.0, -0.66, dark, 0.004))
    trigger(w, M, 0.05, -0.064)
    w.add(Pr([(0.15, 0.03), (0.22, -0.005), (0.3, -0.005), (0.47, -0.035), (0.49, -0.155), (0.41, -0.15), (0.26, -0.09), (0.19, -0.12), (0.165, -0.19), (0.1, -0.185), (0.1, -0.08), (0.12, -0.04)], 0.055, M['wood'], 0.018))
    w.add(Pr([(0.482, -0.03), (0.516, -0.035), (0.53, -0.156), (0.492, -0.158)], 0.06, M['rubber'], 0.008))
    # shell carrier on the receiver
    red = mat('paint', 0xc82818, 0.5, 0.1)
    w.add(B(0.008, 0.028, 0.17, 0.044, -0.022, 0.03, M['rubber'], 0.002))
    for i in range(4):
        z = -0.035 + i * 0.043
        w.add(Cy(0.0145, (0.062, -0.055, z), (0.062, 0.012, z), red, 14), 'body')
        w.add(Cy(0.0155, (0.062, -0.07, z), (0.062, -0.053, z), brass, 14), 'body')
    w.group('forend', (0, -0.04, -0.38))
    w.add(C(0.044, 0.2, 0, -0.04, -0.38, M['wood'], 28), 'forend')
    for i in range(6):
        w.add(Tr(0, -0.04, -0.45 + i * 0.028, 0.044, 0.005, M['wood2'], 32), 'forend')
    w.add(C(0.047, 0.014, 0, -0.04, -0.48, blued, 28), 'forend')
    w.add(B(0.01, 0.01, 0.22, 0.03, -0.022, -0.24, steel, 0.002), 'forend')
    w.group('shell', (0.06, 0.03, 0.0))
    w.add(C(0.0145, 0.052, 0.06, 0.03, 0.0, red, 14), 'shell')
    w.add(C(0.0155, 0.018, 0.06, 0.03, 0.034, brass, 14), 'shell')
    muzzle_at(w, (0, 0.035, -0.81))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M, 'under')
    o = w.build()
    place(o['hand_R'], (0, -0.108, 0.14), -0.3)
    place(o['hand_L'], (0, -0.044, -0.38), -0.05)

    def fire(t):
        pk = ss(0.12, 0.45, t) * (1 - ss(0.5, 0.88, t))
        sl = pk * 0.14
        e = max(0, min(1, (t - 0.25) / 0.45))
        return {o['forend']: (K(0, 0, sl), Z3), o['hand_L']: (K(0, 0, sl), Z3),
                o['shell']: (K(e * 0.3, math.sin(e * PI) * 0.14 - e * 0.1, e * 0.2), (e * 9, e * 4, 0))}

    animate_objects('fire', 24, fire)


def chaingun(w, M):
    steel, blued, brass, dark = M['steel'], M['blued'], M['brass'], M['dark']
    hull = mat('paint', 0x30343c, 0.45, 0.65)
    gold = mat('paint', 0xf0c850, 0.4, 0.6)
    olive = mat('paint', 0x46583a, 0.55, 0.35)
    w.add(Pr([(0.14, -0.055), (0.135, 0.045), (0.09, 0.07), (-0.14, 0.07), (-0.185, 0.04), (-0.185, -0.045), (-0.12, -0.065), (0.07, -0.07)], 0.12, hull, 0.016))
    w.add(B(0.05, 0.022, 0.2, 0, 0.076, -0.03, gold, 0.006))
    for k in range(5):
        w.add(B(0.095, 0.012, 0.014, 0, 0.074, -0.11 + k * 0.038, dark, 0.002))
    for sx in (-1, 1):
        w.add(Tr(sx * 0.063, 0.0, -0.05, 0.038, 0.008, steel, 28, 'X'))
        w.add(cyl(T(sx * 0.058, 0, -0.05), T(sx * 0.068, 0, -0.05), 0.022, brass, 18))
    w.add(screws([(x * 0.062, y, z) for x in (-1, 1) for y, z in ((0.04, 0.09), (-0.045, 0.09), (0.04, -0.14), (-0.045, -0.14))], steel, 0.007))
    # carry handle
    w.add(Cy(0.009, (0, 0.07, 0.085), (0, 0.13, 0.065), dark))
    w.add(Cy(0.009, (0, 0.07, -0.105), (0, 0.13, -0.085), dark))
    w.add(C(0.015, 0.17, 0, 0.133, -0.01, M['rubber'], 18))
    # motor + housing collar
    w.add(C(0.075, 0.05, 0, 0.0, -0.2, dark, 32))
    w.add(C(0.045, 0.09, -0.02, -0.075, -0.11, blued, 24))
    w.group('barrels', (0, 0, -0.45))
    for i in range(6):
        a = i / 6 * math.tau
        x, y = math.cos(a) * 0.043, math.sin(a) * 0.043
        w.add(C(0.0135, 0.55, x, y, -0.49, steel, 16), 'barrels')
        w.add(C(0.0165, 0.03, x, y, -0.755, blued, 16), 'barrels')
        w.add(C(0.0085, 0.004, x, y, -0.772, M['black'], 12), 'barrels')
    w.add(C(0.018, 0.56, 0, 0, -0.49, dark, 14), 'barrels')
    for z in (-0.27, -0.5, -0.72):
        w.add(C(0.066, 0.022, 0, 0, z, blued, 36), 'barrels')
        w.add(Tr(0, 0, z, 0.066, 0.004, brass, 40), 'barrels')
    # ammo box + belt
    w.add(B(0.11, 0.12, 0.14, -0.13, -0.075, -0.03, olive, 0.014))
    w.add(B(0.116, 0.016, 0.146, -0.13, -0.01, -0.03, mat('paint', 0x37452d, 0.55, 0.35), 0.004))
    for y in (-0.045, -0.11):
        w.add(B(0.114, 0.008, 0.144, -0.13, y, -0.03, dark, 0.002))
    w.add(B(0.003, 0.04, 0.09, -0.187, -0.078, -0.03, gold, 0.001))
    w.add(Pr([(-0.07, -0.098), (-0.05, -0.065), (-0.035, -0.08), (-0.01, -0.06), (0.012, -0.098)], 0.003, mat('paint', 0x1a2a48, 0.5, 0.3), 0.0, x=-0.1895))
    for i in range(9):
        t = i / 8
        x = -0.118 + 0.07 * t
        y = -0.005 + math.sin(t * PI) * 0.05 + 0.012 * t
        w.add(cyl(T(x, y, 0.0), T(x, y, -0.062), 0.0085, brass, 10))
        w.add(cyl(T(x, y, -0.062), T(x, y, -0.085), 0.0075, M['copper'], 10, r2=0.002))
        w.add(B(0.011, 0.005, 0.02, x, y - 0.009, -0.03, dark, 0.001))
    grip_wood(w, M, m=M['rubber'], z=0.08)
    trigger(w, M, 0.045, -0.068)
    w.add(Cy(0.016, (0, -0.07, -0.16), (0, -0.19, -0.19), M['rubber'], 18))
    muzzle_at(w, (0, 0, -0.8))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M)
    o = w.build()
    place(o['hand_R'], (0, -0.108, 0.125), -0.3)
    place(o['hand_L'], (0, -0.14, -0.165), 0.2, 0, 0)


def rivet(w, M):
    steel, blued, brass, dark = M['steel'], M['blued'], M['brass'], M['dark']
    orange = mat('paint', 0xe0801c, 0.42, 0.45)
    w.add(Pr([(0.15, -0.055), (0.155, 0.035), (0.11, 0.062), (-0.16, 0.062), (-0.19, 0.035), (-0.19, -0.045), (-0.1, -0.065), (0.08, -0.065)], 0.1, orange, 0.02))
    for i in range(4):
        w.add(B(0.106, 0.118, 0.014, 0, -0.001, -0.11 + i * 0.055, dark, 0.004))
    for k in range(7):
        w.add(B(0.104, 0.018, 0.012, 0, -0.045, -0.155 + k * 0.012, M['black'], 0.001))
    # hopper: caged glass with rivets
    for x in (-0.04, 0.04):
        for z in (-0.155, 0.055):
            w.add(B(0.008, 0.09, 0.008, x, 0.106, z, steel, 0.0015))
    w.add(B(0.094, 0.012, 0.222, 0, 0.152, -0.05, dark, 0.004))
    w.add(B(0.09, 0.008, 0.218, 0, 0.065, -0.05, dark, 0.002))
    for x in (-0.04, 0.04):
        w.add(B(0.006, 0.006, 0.21, x, 0.11, -0.05, steel, 0.001))
    w.add(C(0.016, 0.014, 0, 0.162, -0.05, brass, 18))
    rng = random.Random(4)
    for i in range(18):
        x, y, z = rng.uniform(-0.028, 0.028), 0.105 + rng.uniform(-0.028, 0.03), -0.05 + rng.uniform(-0.085, 0.085)
        w.group(f'rv{i}', (x, y, z))
        d = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized() * 0.009
        m = mat('metal', [0xffd070, 0xff9a28, 0xc8c8d0][i % 3], 0.3, 0.9, 0.3)
        w.add(cyl(T(x, y, z) - d, T(x, y, z) + d, 0.0032, m, 8), f'rv{i}')
        w.add(ball(T(x, y, z) + d, 0.0062, m, 8, 6), f'rv{i}')
    # air tank, hose, pistons, twin barrels
    w.add(C(0.04, 0.2, 0, -0.09, -0.15, steel, 28))
    for z in (-0.25, -0.05):
        w.add(S(0, -0.09, z, 0.039, steel, 20))
    for z in (-0.21, -0.09):
        w.add(Tr(0, -0.09, z, 0.042, 0.006, brass, 32))
    w.add(loft([T(*p) for p in ((0, -0.09, -0.04), (-0.05, -0.11, 0.02), (-0.075, -0.06, 0.07), (-0.05, -0.02, 0.1))], 0.011, M['rubber'], 12))
    w.add(cyl(T(0.04, -0.09, -0.15), T(0.058, -0.09, -0.15), 0.02, brass, 18))
    w.add(B(0.002, 0.02, 0.003, 0.059, -0.085, -0.15, mat('plain', 0xff3020, 0.3, 0, 2), 0.0005))
    for i, s in enumerate((-1, 1)):
        w.group(f'piston{i}', (s * 0.028, 0.025, -0.15))
        w.add(C(0.012, 0.22, s * 0.028, 0.025, -0.23, steel, 16), f'piston{i}')
        w.add(C(0.0165, 0.04, s * 0.028, 0.025, -0.3, brass, 18), f'piston{i}')
        w.add(C(0.019, 0.34, s * 0.028, 0.025, -0.46, blued, 22))
        w.add(C(0.01, 0.004, s * 0.028, 0.025, -0.633, M['black'], 14))
        w.add(Tr(s * 0.028, 0.025, -0.625, 0.018, 0.0045, mat('plain', 0xff9020, 0.3, 0, 2), 24))
    w.add(B(0.11, 0.065, 0.05, 0, 0.022, -0.55, dark, 0.012))
    w.add(screws([(0.056, 0.022, -0.54), (-0.056, 0.022, -0.54), (0.052, 0.03, 0.1), (-0.052, 0.03, 0.1)], steel, 0.007))
    grip_wood(w, M, m=M['rubber'], z=0.07)
    trigger(w, M, 0.035, -0.068)
    w.add(Pr([(-0.3, -0.035), (-0.25, -0.035), (-0.245, -0.17), (-0.295, -0.17)], 0.038, dark, 0.012))
    muzzle_at(w, (0, 0.025, -0.65))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M)
    o = w.build()
    place(o['hand_R'], (0, -0.108, 0.115), -0.3)
    place(o['hand_L'], (0, -0.12, -0.27), 0.05)

    def fire(t):
        k = math.sin(min(1, t * 2) * PI)
        return {o['piston0']: (K(0, 0, k * 0.06), Z3), o['piston1']: (K(0, 0, k * 0.02), Z3)}

    animate_objects('fire', 6, fire)


def thumper(w, M):
    steel, blued, brass, dark = M['steel'], M['blued'], M['brass'], M['dark']
    olive = mat('paint', 0x4a5040, 0.55, 0.45)
    lime = mat('plain', 0x51ff62, 0.3, 0, 2)
    w.group('tube', (0, 0.035, -0.3))
    w.add(C(0.056, 0.44, 0, 0.035, -0.36, mat('paint', 0x3a3e32, 0.5, 0.65), 32), 'tube')
    w.add(C(0.07, 0.05, 0, 0.035, -0.59, brass, 32), 'tube')
    w.add(C(0.045, 0.006, 0, 0.035, -0.617, M['black'], 28), 'tube')
    w.add(Tr(0, 0.035, -0.618, 0.055, 0.008, steel, 36), 'tube')
    for i in range(6):
        w.add(Tr(0, 0.035, -0.2 - i * 0.045, 0.061, 0.0075, steel, 36), 'tube')
    w.add(B(0.012, 0.028, 0.016, 0, 0.11, -0.58, steel, 0.002), 'tube')
    w.add(Pr([(0.2, -0.05), (0.2, 0.06), (0.15, 0.085), (0.03, 0.085), (0.02, 0.06), (0.02, -0.02), (0.06, -0.075), (0.16, -0.075)], 0.11, olive, 0.018))
    w.add(B(0.04, 0.026, 0.13, 0, 0.09, 0.1, mat('paint', 0x7ad050, 0.45, 0.4), 0.006))
    w.add(B(0.022, 0.02, 0.33, 0, 0.098, -0.1, dark, 0.005))
    w.add(screws([(x * 0.056, y, z) for x in (-1, 1) for y, z in ((0.04, 0.16), (-0.03, 0.16), (0.04, 0.06))], steel, 0.007))
    w.group('drum', (0, -0.055, -0.05))
    w.add(C(0.1, 0.012, 0, -0.055, 0.012, dark, 40), 'drum')
    w.add(C(0.028, 0.14, 0, -0.055, -0.05, blued, 20), 'drum')
    w.add(Tr(0, -0.055, -0.04, 0.094, 0.006, brass, 48), 'drum')
    for i in range(6):
        a = i / 6 * math.tau + PI / 2
        cx, cy = math.cos(a) * 0.064, -0.055 + math.sin(a) * 0.064
        w.group(f'round{i}', (cx, cy, -0.05), 'drum')
        g = f'round{i}'
        w.add(C(0.027, 0.11, cx, cy, -0.048, mat('paint', 0x2c3138, 0.4, 0.8), 18), g)
        w.add(C(0.0285, 0.014, cx, cy, -0.085, lime, 18), g)
        w.add(C(0.0285, 0.01, cx, cy, -0.02, lime, 18), g)
        w.add(loft([T(cx, cy, z) for z in (-0.1, -0.12, -0.133, -0.14)], [0.026, 0.022, 0.013, 0.002], mat('paint', 0x39543a, 0.45, 0.4), 18), g)
        w.add(C(0.025, 0.016, cx, cy, 0.016, brass, 18), g)
    # warning lamp
    w.add(C(0.026, 0.045, 0, 0.125, 0.06, dark, 18))
    w.add(S(0, 0.128, 0.035, 0.022, mat('plain', 0xffd060, 0.3, 0, 2.5)))
    for k in range(3):
        a = -0.9 + k * 0.9
        w.add(Tr(0, 0.128, 0.035, 0.024, 0.002, steel, 20, 'X' if k == 0 else 'Y' if k == 1 else 'Z'))
    for x in (-0.04, 0.04):
        w.add(Cy(0.01, (x, -0.04, 0.19), (x, -0.07, 0.4), steel))
    w.add(Pr([(0.38, 0.015), (0.42, 0.01), (0.43, -0.13), (0.39, -0.13)], 0.11, M['rubber'], 0.012))
    grip_wood(w, M, m=M['wood2'], z=0.1)
    trigger(w, M, 0.075, -0.082)
    w.add(Pr([(-0.27, -0.02), (-0.22, -0.02), (-0.215, -0.17), (-0.265, -0.17)], 0.042, M['wood2'], 0.014))
    w.add(B(0.03, 0.03, 0.1, 0, -0.012, -0.24, dark, 0.006))
    muzzle_at(w, (0, 0.035, -0.64))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M)
    o = w.build()
    place(o['hand_R'], (0, -0.108, 0.145), -0.3)
    place(o['hand_L'], (0, -0.115, -0.245), 0.05)

    def fire(t):
        k = (1 - t) ** 2 * min(1, t * 6)
        return {o['tube']: (K(0, 0, 0.09 * k), Z3), o['hand_L']: (Z3, (0.08 * k, 0, 0))}

    animate_objects('fire', 14, fire)


def arc(w, M):
    steel, blued, copper, dark = M['steel'], M['blued'], M['copper'], M['dark']
    hull = mat('paint', 0x20262c, 0.45, 0.7)
    cyan = mat('plain', 0x50e8ff, 0.2, 0, 2.5)
    w.add(Pr([(0.2, -0.085), (0.21, 0.0), (0.15, 0.03), (0.04, 0.035), (-0.08, 0.02), (-0.09, -0.07), (-0.04, -0.095), (0.12, -0.095)], 0.095, hull, 0.02))
    w.add(B(0.036, 0.022, 0.17, 0, 0.038, 0.07, mat('paint', 0x2a7a90, 0.35, 0.7), 0.006))
    w.add(C(0.052, 0.06, 0, 0.03, -0.09, dark, 30))
    w.add(C(0.009, 0.62, 0, 0.03, -0.39, cyan, 14))
    # coil wrapped around the core
    pts = []
    for i in range(150):
        a = i / 10 * math.tau
        pts.append(T(math.cos(a) * 0.024, 0.03 + math.sin(a) * 0.024, -0.13 - i * 0.0034))
    w.add(loft(pts, 0.0028, copper, 5, cap=False))
    for i, z in enumerate((-0.16, -0.3, -0.44, -0.58)):
        w.group(f'ring{i}', (0, 0.03, z))
        w.add(Tr(0, 0.03, z, 0.058, 0.01, copper, 36), f'ring{i}')
        for k in range(4):
            a = k / 4 * math.tau + 0.4
            w.add(B(0.018, 0.018, 0.024, math.cos(a) * 0.058, 0.03 + math.sin(a) * 0.058, z, blued, 0.004), f'ring{i}')
            w.add(S(math.cos(a) * 0.072, 0.03 + math.sin(a) * 0.072, z, 0.005, cyan, 8), f'ring{i}')
    for i in range(3):
        a = i / 3 * math.tau + 0.5
        x, y = math.cos(a), math.sin(a)
        w.add(loft([T(x * 0.045, 0.03 + y * 0.045, -0.11), T(x * 0.078, 0.03 + y * 0.078, -0.16), T(x * 0.078, 0.03 + y * 0.078, -0.6)], 0.0065, dark, 10))
        w.add(loft([T(x * 0.078, 0.03 + y * 0.078, -0.6), T(x * 0.07, 0.03 + y * 0.07, -0.68), T(x * 0.042, 0.03 + y * 0.042, -0.76)], [0.012, 0.009, 0.002], copper, 10))
        w.add(S(x * 0.042, 0.03 + y * 0.042, -0.76, 0.006, cyan, 8))
    for i in range(5):
        w.add(B(0.02, 0.036, 0.028, 0.056, -0.04, 0.14 - i * 0.045, dark, 0.004))
        w.group(f'cell{i}', (0.068, -0.04, 0.14 - i * 0.045))
        w.add(B(0.008, 0.028, 0.02, 0.068, -0.04, 0.14 - i * 0.045, cyan, 0.003), f'cell{i}')
    for s in (-1, 1):
        w.add(loft([T(s * 0.046, -0.06, 0.16), T(s * 0.075, -0.075, 0.03), T(s * 0.052, 0.0, -0.085)], 0.009, M['rubber'], 10))
    w.add(screws([(x * 0.049, y, z) for x in (-1, 1) for y, z in ((0.0, 0.17), (-0.07, 0.16), (0.005, -0.04))], steel, 0.006))
    grip_wood(w, M, m=M['rubber'], z=0.09)
    trigger(w, M, 0.055, -0.098)
    w.add(Pr([(-0.18, -0.05), (-0.12, -0.05), (-0.115, -0.15), (-0.175, -0.15)], 0.04, M['rubber'], 0.014))
    w.add(B(0.026, 0.02, 0.12, 0, -0.058, -0.13, dark, 0.005))
    muzzle_at(w, (0, 0.03, -0.78))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M)
    o = w.build()
    place(o['hand_R'], (0, -0.12, 0.135), -0.3)
    place(o['hand_L'], (0, -0.1, -0.15), 0.05)


def rocket(w, M):
    steel, blued, brass, dark = M['steel'], M['blued'], M['brass'], M['dark']
    hull = mat('paint', 0x3a3a42, 0.45, 0.65)
    orange = mat('paint', 0xff6a30, 0.4, 0.4)
    tube = mat('paint', 0x585e68, 0.38, 0.8)
    w.add(Pr([(0.2, -0.08), (0.21, 0.055), (0.15, 0.09), (-0.05, 0.09), (-0.07, -0.085), (0.02, -0.095), (0.14, -0.095)], 0.14, hull, 0.022))
    w.add(B(0.05, 0.028, 0.15, 0, 0.096, 0.06, orange, 0.007))
    w.add(screws([(x * 0.071, y, z) for x in (-1, 1) for y, z in ((0.05, 0.17), (-0.06, 0.17), (0.05, -0.03), (-0.06, -0.03))], steel, 0.008))
    w.group('tubes', (0, 0, -0.36))
    for i in range(4):
        an = i / 4 * math.tau + PI / 4
        x, y = math.cos(an) * 0.06, math.sin(an) * 0.06
        w.add(C(0.042, 0.6, x, y, -0.36, tube, 28), 'tubes')
        w.add(Tr(x, y, -0.66, 0.038, 0.007, brass, 30), 'tubes')
        w.add(C(0.033, 0.006, x, y, -0.66, M['black'], 24), 'tubes')
        w.add(loft([T(x, y, z) for z in (-0.64, -0.668, -0.69, -0.712)], [0.029, 0.027, 0.016, 0.001], mat('paint', 0xfff2cc if i == 0 else 0xff6a20, 0.35, 0.4, 0.3), 20), 'tubes')
        w.add(C(0.028, 0.03, x, y, -0.05, M['black'], 20), 'tubes')
    w.add(C(0.032, 0.52, 0, 0, -0.36, dark, 18), 'tubes')
    for z in (-0.54, -0.36, -0.16):
        w.add(C(0.104, 0.024, 0, 0, z, dark, 40), 'tubes')
        w.add(Tr(0, 0, z, 0.104, 0.005, steel, 48), 'tubes')
    # sunburst crest
    w.add(cyl(T(0.07, 0.008, 0.05), T(0.078, 0.008, 0.05), 0.033, mat('plain', 0xff9a30, 0.3, 0, 1.5), 28))
    for i in range(10):
        a = i / 10 * math.tau
        w.add(crystal(T(0.074, 0.008 + math.sin(a) * 0.042, 0.05 + math.cos(a) * 0.042), 0.006, 0.022, mat('plain', 0xffd060, 0.3, 0, 1.5), T(0, math.sin(a), math.cos(a))))
    w.add(B(0.012, 0.042, 0.012, 0, 0.122, -0.03, dark, 0.002))
    w.add(S(0, 0.145, -0.03, 0.0055, mat('plain', 0xff5030, 0.3, 0, 3)))
    w.group('slide', (0, -0.12, -0.26))
    w.add(Pr([(-0.43, -0.105), (-0.1, -0.105), (-0.09, -0.135), (-0.42, -0.14)], 0.095, mat('paint', 0x484e5a, 0.45, 0.6), 0.012), 'slide')
    for i in range(5):
        w.add(B(0.1, 0.018, 0.022, 0, -0.127, -0.39 + i * 0.062, M['rubber'], 0.003), 'slide')
    w.add(B(0.11, 0.03, 0.05, 0, -0.108, -0.12, brass, 0.006), 'slide')
    grip_wood(w, M, m=M['rubber'], z=0.1)
    trigger(w, M, 0.07, -0.098)
    w.add(Pr([(0.2, 0.03), (0.34, 0.02), (0.36, -0.1), (0.32, -0.105), (0.2, -0.04)], 0.09, dark, 0.014))
    muzzle_at(w, (0, 0, -0.73))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M, 'under')
    o = w.build()
    place(o['hand_R'], (0, -0.118, 0.148), -0.3)
    place(o['hand_L'], (0, -0.125, -0.25), 0.0)

    def fire(t):
        sl = math.sin(min(1, t / 0.6) * PI)
        return {o['slide']: (K(0, -0.02 * sl, 0.15 * sl), Z3), o['hand_L']: (K(0, -0.02 * sl, 0.15 * sl), Z3)}

    animate_objects('fire', 16, fire)


def rail(w, M):
    steel, blued, brass, dark = M['steel'], M['blued'], M['brass'], M['dark']
    hull = mat('paint', 0x2a3040, 0.4, 0.75)
    pale = mat('metal', 0x9aa4b8, 0.24, 0.95)
    blue = mat('plain', 0x6090ff, 0.2, 0, 2.5)
    w.add(Pr([(0.22, -0.06), (0.23, 0.035), (0.17, 0.07), (-0.05, 0.07), (-0.11, 0.045), (-0.11, -0.05), (-0.03, -0.072), (0.15, -0.072)], 0.11, hull, 0.02))
    w.add(B(0.042, 0.018, 0.2, 0, 0.076, 0.07, mat('paint', 0x5a78c8, 0.35, 0.6), 0.005))
    for i, s in enumerate((-1, 1)):
        g = f'rail{i}'
        w.group(g, (s * 0.04, 0.02, -0.4))
        w.add(Pr([(-0.11, 0.048), (-0.7, 0.042), (-0.79, 0.022), (-0.7, -0.004), (-0.11, -0.008)], 0.022, pale, 0.005, x=s * 0.042), g)
        w.add(B(0.004, 0.008, 0.55, s * 0.0295, 0.02, -0.4, blue, 0.001), g)
        for k in range(7):
            w.add(B(0.006, 0.03, 0.02, s * 0.055, 0.02, -0.17 - k * 0.078, dark, 0.002), g)
    w.group('core', (0, 0.02, -0.4))
    w.add(C(0.0085, 0.62, 0, 0.02, -0.42, mat('plain', 0xc0e0ff, 0.2, 0, 2), 14), 'core')
    for i in range(5):
        z = -0.15 - i * 0.12
        w.group(f'cap{i}', (0, 0.02, z))
        w.add(Tr(0, 0.02, z, 0.068, 0.008, blued, 40), f'cap{i}')
        w.add(Tr(0, 0.02, z - 0.009, 0.066, 0.003, blue, 40), f'cap{i}')
        for k in range(3):
            a = k / 3 * math.tau - PI / 2
            w.add(B(0.022, 0.016, 0.026, math.cos(a) * 0.072, 0.02 + math.sin(a) * 0.072, z, dark, 0.004), f'cap{i}')
    for s in (-1, 1):
        w.add(C(0.03, 0.19, s * 0.075, -0.015, 0.045, mat('metal', 0x3a4260, 0.3, 0.9), 24))
        w.add(Tr(s * 0.075, -0.015, -0.02, 0.031, 0.004, blue, 30))
        w.add(S(s * 0.075, -0.015, -0.05, 0.022, blue, 14))
    # scope
    w.add(C(0.026, 0.2, 0, 0.125, 0.04, M['black'], 28))
    w.add(C(0.036, 0.055, 0, 0.125, -0.085, dark, 28, 0.036))
    w.add(C(0.031, 0.045, 0, 0.125, 0.155, dark, 28))
    w.add(C(0.027, 0.003, 0, 0.125, -0.113, mat('plain', 0x60c0ff, 0.08, 0.4, 0.8), 28))
    w.add(C(0.022, 0.003, 0, 0.125, 0.179, mat('plain', 0x103048, 0.05, 0.6), 24))
    for z in (-0.02, 0.1):
        w.add(B(0.022, 0.035, 0.022, 0, 0.088, z, steel, 0.004))
    w.add(cyl(T(0, 0.155, 0.04), T(0, 0.172, 0.04), 0.012, steel, 16))
    for i in range(5):
        w.add(B(0.116, 0.006, 0.07, 0, -0.035 + i * 0.016, 0.16, pale, 0.0015))
    w.add(screws([(x * 0.056, y, z) for x in (-1, 1) for y, z in ((0.05, -0.02), (-0.05, -0.04), (0.04, 0.19))], steel, 0.007))
    grip_wood(w, M, m=M['rubber'], z=0.09)
    trigger(w, M, 0.055, -0.076)
    w.add(Pr([(0.22, 0.02), (0.4, -0.005), (0.42, -0.14), (0.37, -0.145), (0.28, -0.05), (0.22, -0.05)], 0.05, hull, 0.014))
    w.add(Pr([(-0.23, -0.04), (-0.18, -0.04), (-0.175, -0.15), (-0.225, -0.15)], 0.04, M['rubber'], 0.014))
    w.add(B(0.03, 0.025, 0.2, 0, -0.045, -0.14, dark, 0.006))
    muzzle_at(w, (0, 0.02, -0.8))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M)
    o = w.build()
    place(o['hand_R'], (0, -0.11, 0.135), -0.3)
    place(o['hand_L'], (0, -0.102, -0.2), 0.05)

    def charge(t):
        d = {o['rail0']: (K(-0.016 * t, 0, 0), Z3), o['rail1']: (K(0.016 * t, 0, 0), Z3)}
        for i in range(5):
            d[o[f'cap{i}']] = (K(0, 0, -i * 0.016 * t), (0, t * (i + 1) * 0.5, 0))
        return d

    def fire(t):
        k = (1 - t) * min(1, t * 8)
        return {o[f'cap{i}']: (K(0, 0, 0.022 * i * k), Z3) for i in range(5)}

    animate_objects('charge', 20, charge)
    animate_objects('fire', 18, fire)


def vector(w, M):
    steel, blued, brass, dark = M['steel'], M['blued'], M['brass'], M['dark']
    hull = mat('paint', 0x23232f, 0.35, 0.85)
    hull2 = mat('paint', 0x3c3c56, 0.3, 0.85)
    mag = mat('plain', 0xe060ff, 0.2, 0, 2.5)
    w.add(loft([T(0, -0.012, z) for z in (0.14, 0.08, -0.12, -0.36, -0.4)], [(0.07, 0.055), (0.105, 0.072), (0.1, 0.068), (0.072, 0.052), (0.055, 0.04)], hull, 8, up=(1, 0, 0), smooth=False, twist=PI / 8))
    w.add(Pr([(0.09, 0.058), (0.05, 0.085), (-0.26, 0.085), (-0.31, 0.05), (-0.2, 0.06)], 0.13, hull2, 0.01))
    for s in (-1, 1):
        w.add(B(0.016, 0.018, 0.32, s * 0.102, -0.012, -0.16, mag, 0.003))
        w.add(B(0.022, 0.03, 0.36, s * 0.094, -0.012, -0.16, hull2, 0.006))
        w.add(Pr([(-0.02, -0.06), (0.16, -0.06), (0.2, -0.15), (0.12, -0.14)], 0.012, hull2, 0.003, x=s * 0.07))
        for k in range(5):
            w.add(B(0.01, 0.05, 0.02, s * 0.098, -0.02, 0.09 - k * 0.0, hull, 0.002))
        w.add(loft([T(s * 0.06, 0.07, 0.05), T(s * 0.11, 0.11, -0.06), T(s * 0.07, 0.04, -0.33)], 0.0085, M['rubber'], 10))
    w.add(screws([(x * 0.108, y, z) for x in (-1, 1) for y, z in ((0.0, 0.0), (-0.03, -0.29))], brass, 0.007))
    w.add(C(0.062, 0.07, 0, -0.008, -0.43, hull2, 8, 0.052))
    w.add(Tr(0, -0.008, -0.47, 0.046, 0.008, mag, 36))
    # containment canister: cage + singularity
    for z in (-0.29, 0.01):
        w.add(C(0.06, 0.03, 0, 0.16, z, brass, 32))
        w.add(Tr(0, 0.16, z, 0.06, 0.006, steel, 40))
        w.add(B(0.05, 0.055, 0.035, 0, 0.108, z, hull2, 0.008))
    for k in range(4):
        a = k / 4 * math.tau + PI / 4
        w.add(C(0.0045, 0.3, math.cos(a) * 0.055, 0.16 + math.sin(a) * 0.055, -0.14, steel, 8))
    w.group('singularity', (0, 0.16, -0.14))
    w.add(S(0, 0.16, -0.14, 0.028, mat('plain', 0x050008, 0.05, 0.9), 24), 'singularity')
    w.group('canring0', (0, 0.16, -0.14))
    w.add(Tr(0, 0.16, -0.14, 0.042, 0.0038, mat('plain', 0xffffff, 0.2, 0, 2), 36), 'canring0')
    w.group('canring1', (0, 0.16, -0.14))
    w.add(Tr(0, 0.16, -0.14, 0.048, 0.0042, mag, 36, 'X'), 'canring1')
    w.group('prongs', (0, 0, -0.52))
    for i in range(5):
        an = i / 5 * math.tau + 0.3
        x, y = math.cos(an) * 0.085, math.sin(an) * 0.085
        g = f'prong{i}'
        w.group(g, (x, y, -0.52), 'prongs')
        w.add(loft([T(x, y, -0.49), T(x * 1.12, y * 1.12, -0.6), T(x, y, -0.78), T(x * 0.72, y * 0.72, -0.9)], [0.014, 0.012, 0.0085, 0.001], hull2, 8, smooth=False), g)
        w.add(loft([T(x * 0.86, y * 0.86, -0.52), T(x * 0.95, y * 0.95, -0.62), T(x * 0.84, y * 0.84, -0.78)], [0.0035, 0.0035, 0.002], mag, 8), g)
        w.add(B(0.026, 0.026, 0.05, x, y, -0.505, dark, 0.006), g)
        w.add(S(x * 0.72, y * 0.72, -0.9, 0.006, mag, 10), g)
    for i in range(8):
        w.group(f'cell{i}', (-0.06 + i * 0.017, 0.092, 0.075))
        w.add(B(0.011, 0.012, 0.022, -0.06 + i * 0.017, 0.092, 0.075, mag, 0.002), f'cell{i}')
    grip_wood(w, M, m=M['rubber'], z=0.07)
    trigger(w, M, 0.035, -0.072)
    w.add(Pr([(-0.2, -0.06), (-0.14, -0.06), (-0.135, -0.16), (-0.195, -0.16)], 0.04, M['rubber'], 0.014))
    muzzle_at(w, (0, 0, -1.05))
    hand(w, 'hand_R', 1, M)
    hand(w, 'hand_L', -1, M)
    o = w.build()
    place(o['hand_R'], (0, -0.11, 0.115), -0.3)
    place(o['hand_L'], (0, -0.112, -0.17), 0.05)

    def charge(t):
        d = {}
        for i in range(5):
            an = i / 5 * math.tau + 0.3
            d[o[f'prong{i}']] = (K(math.cos(an) * 0.045 * t, math.sin(an) * 0.045 * t, 0), (math.sin(an) * 0.32 * t, 0, -math.cos(an) * 0.32 * t))
        return d

    animate_objects('charge', 12, charge)


ALL = dict(revolver=revolver, powerline=powerline, scatter=scatter, chaingun=chaingun, rivet=rivet, thumper=thumper, arc=arc, rocket=rocket, rail=rail, vector=vector)

if __name__ == '__main__':
    for name, fn in ALL.items():
        if sys.argv[1:] and name not in sys.argv[1:]:
            continue
        reset()
        fn(W(), mats())
        export('weapon_' + name, 'weapons')
        print('built', name, flush=True)
