"""Models the trees, the mill and everything else behind a solid meadow, and saves one FBX file for each.

blender --background --factory-startup --python Tools/build_scenery.py -- <out folder> [name ...]
Metres, Z up, front at -Y. In Unreal the front looks at the camera (+Y). Each corner carries its painted colour.
"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scenery_shapes import GLOW, HARD, LEAF, SLOTS, WATER, Shape, turn, unit

STONE, WOOD, BARK, SLATE = (0.56, 0.55, 0.56), (0.52, 0.36, 0.22), (0.44, 0.33, 0.24), (0.36, 0.40, 0.44)
IVY, LEAVES, IRON, LAMP = (0.33, 0.49, 0.16), (0.47, 0.64, 0.18), (0.13, 0.13, 0.15), (1.0, 0.80, 0.42)


def tree(seed, tall, lean, colour, thick=0.62, size=0.27):
    s = Shape(seed)
    rng = s.rng
    crown = np.array([lean, 0, tall * 0.62])
    t = np.linspace(0, 1, 12)
    trunk = np.stack([lean * t ** 1.6 + 0.16 * np.sin(t * 5), 0.14 * np.sin(t * 4 + 1), t * tall * 0.58], 1)
    s.tube(trunk, thick * (1.0 - 0.55 * t + 0.9 * np.exp(-t * 14)), BARK, sides=22, ridges=0.09, moss=0.7)
    for a in np.arange(7) * 2 * math.pi / 7 + rng.uniform(0, 0.5, 7):  # Roots.
        out, r = np.array([math.cos(a), math.sin(a), 0]), np.linspace(0, 1, 7)
        path = out * (0.35 + r * rng.uniform(1.2, 2.0))[:, None] * thick * 1.9 + np.array([0, 0, 1]) * (0.75 * thick * (1 - r) ** 2 - 0.08)[:, None]
        s.tube(path, thick * (0.42 - 0.34 * r), BARK, sides=9, ridges=0.06, moss=0.9)
    ends = []

    def grow(start, way, long, wide, level):
        r = np.linspace(0, 1, 7)
        bend = unit(rng.normal(0, 1, 3)) * 0.25 + [0, 0, 0.35]
        path = start + (way * r[:, None] + bend * (r ** 2)[:, None] * 0.55) * long
        s.tube(path, wide * (1 - 0.6 * r), BARK, sides=9 if level == 0 else 6, ridges=0.05, moss=0.5)
        if level == 2:
            ends.append(path[-1])
            return
        for k in range(3 if level == 0 else 2):
            at = path[-1 - k * 2]
            grow(at, unit(way + rng.normal(0, 0.55, 3)), long * 0.62, wide * 0.5, level + 1)

    count = 7
    for i in range(count):
        a, h = i * 2.4 + rng.uniform(0, 0.6), 0.52 + 0.48 * i / (count - 1)
        start = np.array([np.interp(h, t, trunk[:, k]) for k in range(3)])
        way = unit([math.cos(a), math.sin(a) * 0.85, 0.35 + 0.75 * h])
        grow(start, way, tall * rng.uniform(0.17, 0.23), thick * 0.42 * (1.25 - 0.5 * h), 0)
    picked = []
    for p in sorted(ends, key=lambda e: -e[2]):
        if all(np.linalg.norm(p - q) > tall * 0.062 for q in picked):
            picked.append(p)
    picked.append(trunk[-1] + [0, 0, tall * 0.2])
    for p in picked:
        r = tall * rng.uniform(0.095, 0.14)
        high = np.clip((p[2] - tall * 0.5) / (tall * 0.5), 0, 1)
        s.puff(p, r, int(760 * (r / 1.4) ** 2 / (size / 0.27) ** 2), np.array(colour) * (0.78 + 0.34 * high), crown, size)
    return s


def bush(seed, colour, flowers):
    s = Shape(seed)
    for _ in range(6):
        s.puff([*s.rng.uniform(-0.8, 0.8, 2), s.rng.uniform(0.25, 0.6)], s.rng.uniform(0.45, 0.75), 420, colour, [0, 0, -0.5], 0.17)
    for _ in range(flowers):
        a, h = s.rng.uniform(0, 2 * math.pi), s.rng.uniform(0.2, 1.0)
        d = unit([math.cos(a), math.sin(a), h])
        blossom(s, d * [1.35, 1.35, 1.15] + [0, 0, 0.15], d, 0.13, (1.0, 0.66, 0.76) if s.rng.random() < 0.5 else (0.98, 0.96, 0.90))
    return s


def blossom(s, at, out, size, colour, petals=6):
    out = unit(out)
    side = unit(np.cross(out, [0.3, 0.5, 0.8]))
    a = np.arange(petals) * 2 * math.pi / petals
    ways = np.cos(a)[:, None] * side + np.sin(a)[:, None] * np.cross(out, side) + out * 0.25
    s.leaves(np.repeat([at], petals, 0), ways, np.repeat([out], petals, 0), size, np.array(colour), wide=0.75, fold=0.1)
    s.block(np.asarray(at) + out * size * 0.12, [size * 0.42] * 3, (0.98, 0.74, 0.16), soft=1, slot=LEAF, detail=2)


def blades(s, spots, tall, colour, wide=0.075):
    """Curved blades of grass, each made of two pieces."""
    n = len(spots)
    a = s.rng.uniform(0, 2 * math.pi, n)
    lean = np.stack([np.cos(a), np.sin(a), np.zeros(n)], 1) * s.rng.uniform(0.15, 0.7, (n, 1))
    side = np.stack([-np.sin(a), np.cos(a), np.zeros(n)], 1) * wide / 2
    high = tall * s.rng.uniform(0.55, 1.15, (n, 1))
    middle, tip = spots + (lean * 0.35 + [0, 0, 0.6]) * high, spots + (lean + [0, 0, 1]) * high
    points = np.stack([spots - side, spots + side, middle + side * 0.75, middle - side * 0.75, tip], 1).reshape(-1, 3)
    c = np.asarray(colour) * s.rng.uniform(0.8, 1.2, (n, 1))
    tone = np.array([0.62, 0.62, 0.95, 0.95, 1.18])[None, :, None]
    base = np.arange(n)[:, None] * 5
    quads = np.concatenate([base + [0, 1, 2, 3], base + [3, 2, 4, 4]])
    s.add(points, np.tile([0, -0.15, 1.0], (n * 5, 1)), (c[:, None] * tone).reshape(-1, 3), quads, LEAF)


def grass(seed, count=64, tall=0.42, flower=None):
    s = Shape(seed)
    spots = np.concatenate([s.rng.normal(0, 0.27, (count, 2)), np.zeros((count, 1))], 1)
    blades(s, spots, tall, (0.47, 0.60, 0.17))
    for _ in range(0 if flower is None else 4):
        foot = np.array([*s.rng.normal(0, 0.24, 2), 0])
        high = s.rng.uniform(0.34, 0.56)
        top = foot + [*s.rng.normal(0, 0.05, 2), high]
        s.tube([foot, (foot + top) / 2 + [0.02, 0, 0.02], top], [0.012] * 3, (0.34, 0.50, 0.16), sides=4, slot=LEAF)
        if flower == "daisy":
            blossom(s, top, [s.rng.normal(0, 0.3), -0.75, 0.8], 0.10, (0.99, 0.96, 0.88), 9)
        else:
            for k in range(6):
                at = top - [0, 0, k * 0.055]
                ways = unit(s.rng.normal(0, 1, (4, 3)) * [1, 1, 0.2] + [0, 0, -0.9])
                s.leaves(np.repeat([at], 4, 0), ways, ways * [1, 1, 0] + [0, -0.4, 0.5], 0.085, np.array([0.52, 0.42, 0.86]) if flower == "bell" else np.array([0.86, 0.46, 0.76]), wide=0.7)
    return s


def rock(seed):
    s = Shape(seed)
    for _ in range(4):
        s.block([*s.rng.uniform(-0.55, 0.55, 2), 0.1], s.rng.uniform(0.6, 1.2, 3), STONE, turn(*s.rng.uniform(-15, 15, 3)), soft=1, rough=0.14, detail=6, moss=0.9)
    return s


def wall(s, start, along, high, deep, row=0.34, gable=0.0, holes=()):
    """Rows of rounded stones. gable: how much higher the middle is than the ends. holes: (across, bottom, width, height) in metres."""
    start, along = np.asarray(start, float), np.asarray(along, float)
    long = np.linalg.norm(along)
    way = along / long
    yaw = math.degrees(math.atan2(way[1], way[0]))
    z, n = 0.0, 0
    while z < high + gable:
        x = -0.2 * (n % 2)
        while x < long:
            wide = s.rng.uniform(0.42, 0.78)
            a, b = max(x, 0), min(x + wide, long)
            middle = (a + b) / 2
            top = high + gable * (1 - abs(2 * middle / long - 1))
            blocked = any(hx - 0.1 < middle < hx + hw + 0.1 and hz - 0.05 < z + row / 2 < hz + hh for hx, hz, hw, hh in holes)
            if b - a > 0.12 and z < top - 0.1 and not blocked:
                tall = min(row, top - z)
                s.block(start + way * middle + [0, 0, z + tall / 2], [b - a - 0.02, deep + s.rng.uniform(0, 0.09), tall - 0.015], STONE, turn(s.rng.normal(0, 1), 0, yaw + s.rng.normal(0, 1.5)), soft=0.45, rough=0.06, moss=0.45)
            x += wide
        z += row
        n += 1
    normal = np.array([way[1], -way[0], 0])
    s.block(start + along / 2 + [0, 0, high / 2] - normal * 0.05, [long, deep * 0.6, high], (0.20, 0.19, 0.20), turn(0, 0, yaw), soft=0.05, rough=0, detail=2)


def roof(s, ridge, eave, start, end):
    """Rows of slates on both slopes. ridge: height; eave: (half depth, height)."""
    half, low = eave
    slope = math.degrees(math.atan2(ridge - low, half))
    long, rows = math.hypot(half, ridge - low), 13
    for side in (-1, 1):
        way = np.array([0, side * half, low - ridge]) / long
        for r in range(rows):
            x = start + (0.12 if r % 2 else 0)
            while x < end:
                wide = s.rng.uniform(0.26, 0.44)
                at = np.array([x + wide / 2, 0, ridge]) + way * long * (r + 0.55) / rows
                sag = -0.13 * math.sin(math.pi * (x - start) / (end - start))
                s.block(at + [0, 0, sag + 0.05], [wide - 0.02, long / rows * 1.55, 0.075], SLATE, turn(-side * slope + side * 7 + s.rng.normal(0, 2), 0, s.rng.normal(0, 2)), soft=0.5, rough=0.05, detail=2, moss=0.75)
                x += wide
        s.block([(start + end) / 2, side * half / 2, (ridge + low) / 2 - 0.12], [end - start - 0.15, long, 0.1], (0.18, 0.14, 0.12), turn(-side * slope), soft=0.05, rough=0, detail=2)
        s.ivy([start, 0, ridge + 0.05], [end - start, 0, 0], way * long, [0, side * (ridge - low), half], 120, IVY, [(0.1, 0.2, 0.22), (0.85, 0.35, 0.28), (0.5, 0.05, 0.16)])
    for x in np.arange(start, end, 0.36):
        s.block([x + 0.18, 0, ridge + 0.05 - 0.13 * math.sin(math.pi * (x - start) / (end - start))], [0.38, 0.34, 0.2], SLATE, soft=0.8, moss=0.6)


def mill(seed):
    """A stone mill with a crooked slate roof. It is 7 metres wide. The wheel is its own shape, because it turns."""
    s = Shape(seed)
    wide, deep, high, ridge = 6.4, 4.4, 3.1, 6.0
    front, window, door = -deep / 2, (1.0, 1.25, 0.9, 1.1), (2.55, 0.0, 1.05, 2.0)
    wall(s, [-wide / 2, front, 0], [wide, 0, 0], high, 0.42, holes=(window, door))
    wall(s, [-wide / 2, -front, 0], [0, -deep, 0], high, 0.42, gable=ridge - high - 0.2, holes=((1.75, 3.4, 0.8, 0.9),))
    wall(s, [wide / 2, front, 0], [0, deep, 0], high, 0.42, gable=ridge - high - 0.2)
    s.block([-wide / 2 + 0.05, 0, high + 0.9], [0.25, deep * 0.55, 2.0], (0.2, 0.19, 0.2), soft=0.05, detail=2)
    roof(s, ridge, (deep / 2 + 0.55, high - 0.35), -wide / 2 - 0.5, wide / 2 + 0.5)
    for z in np.arange(0, 3.0, 0.32):  # Chimney.
        for dx, dy in ((-0.27, -0.27), (0.27, -0.27), (-0.27, 0.27), (0.27, 0.27)):
            s.block([1.6 + dx, 0.5 + dy, 4.6 + z], [0.56, 0.56, 0.31], STONE, turn(0, 0, s.rng.normal(0, 3)), soft=0.4, rough=0.06, moss=0.4)
    s.block([1.6, 0.5, 7.55], [1.4, 1.4, 0.24], STONE, soft=0.5, moss=0.9)

    def frame(x, z, w, h, y, depth=0.16):
        for at, size in (([x + w / 2, y, z + h + 0.07], [w + 0.4, depth, 0.17]), ([x + w / 2, y, z - 0.05], [w + 0.4, depth * 1.4, 0.13]), ([x - 0.05, y, z + h / 2], [0.14, depth, h]), ([x + w + 0.05, y, z + h / 2], [0.14, depth, h])):
            s.block(at, size, WOOD, turn(0, s.rng.normal(0, 1.5), 0), soft=0.35)

    wx, wz, ww, wh = window[0] - wide / 2, *window[1:]
    frame(wx, wz, ww, wh, front - 0.24)
    s.block([wx + ww / 2, front - 0.08, wz + wh / 2], [ww, 0.05, wh], LAMP, soft=0.05, rough=0, slot=GLOW, detail=2)
    s.block([wx + ww / 2, front - 0.17, wz + wh / 2], [0.06, 0.07, wh], WOOD, detail=2)
    s.block([wx + ww / 2, front - 0.17, wz + wh / 2], [ww, 0.07, 0.06], WOOD, detail=2)
    side = -wide / 2 - 0.2
    s.block([side + 0.1, 0, 3.85], [0.05, 0.8, 0.9], LAMP, soft=0.05, rough=0, slot=GLOW, detail=2)
    for at, size in (([side, 0, 4.36], [0.14, 1.15, 0.14]), ([side, 0, 3.36], [0.16, 1.15, 0.12]), ([side, -0.45, 3.85], [0.12, 0.12, 0.95]), ([side, 0.45, 3.85], [0.12, 0.12, 0.95]), ([side, 0, 3.85], [0.07, 0.06, 0.9])):
        s.block(at, size, WOOD, detail=2)
    dx, _, dw, dh = door[0] - wide / 2, *door[1:]
    frame(dx, 0.0, dw, dh, front - 0.24)
    for k in range(5):
        s.block([dx + (k + 0.5) * dw / 5, front - 0.14, dh / 2], [dw / 5 - 0.015, 0.1, dh], np.array(WOOD) * 0.85, soft=0.3, detail=2)
    for z in (0.5, 1.5):
        s.block([dx + dw / 2, front - 0.21, z], [dw * 0.9, 0.04, 0.09], IRON, detail=2)
    s.block([dx + dw / 2, front - 0.6, 0.08], [1.7, 1.0, 0.2], STONE, soft=0.5, moss=0.5)
    for x in (-wide / 2 - 0.05, wide / 2 + 0.05):  # Timber in the gables.
        for sign in (-1, 1):
            s.block([x - math.copysign(0.0, x) + math.copysign(0.24, x), sign * deep * 0.27, (high + ridge) / 2 - 0.35], [0.16, 0.2, 3.4], WOOD, turn(-sign * -41.5), soft=0.3)
        s.block([x + math.copysign(0.24, x), 0, high], [0.18, deep + 0.3, 0.24], WOOD, soft=0.3)
    s.ivy([-wide / 2, front - 0.22, 0], [wide, 0, 0], [0, 0, high], [0, -1, 0], 330, IVY, [(0.02, 0.6, 0.2), (0.02, 0.1, 0.16), (0.44, 1.0, 0.13), (0.7, 0.95, 0.14), (0.98, 0.25, 0.16)])
    s.ivy([-wide / 2 - 0.24, deep / 2, 0], [0, -deep, 0], [0, 0, ridge * 0.8], [-1, 0, 0], 330, IVY, [(0.95, 0.4, 0.2), (0.1, 0.2, 0.2), (0.85, 0.05, 0.2)])
    # The wheel's stand, the chute that feeds it, and its pond.
    wheel = np.array([1.75, front - 1.15, 1.75])
    for x in (-0.9, 0.9):
        s.block(wheel + [x * 0.55, -0.75, -0.9], [0.22, 0.24, 2.3], WOOD, turn(0, x * 18), soft=0.35, moss=0.3)
    s.block(wheel + [0, 0, 0], [0.28, 2.6, 0.28], WOOD, soft=0.6)
    s.block(wheel + [1.75, 0, 2.05], [3.2, 0.95, 0.12], WOOD, turn(0, 3), soft=0.3, moss=0.3)
    for y in (-0.45, 0.45):
        s.block(wheel + [1.75, y, 2.2], [3.2, 0.1, 0.35], WOOD, turn(0, 3), soft=0.3, moss=0.4)
    s.block(wheel + [1.75, 0, 2.2], [3.2, 0.8, 0.1], (0.62, 0.82, 0.92), turn(0, 3), soft=0.2, slot=WATER)
    for x in (1.7, 3.0):
        s.block(wheel + [x, 0, 0.1], [0.24, 0.26, 4.0], WOOD, turn(0, s.rng.normal(0, 2)), soft=0.4, moss=0.4)
    r = np.linspace(0, 1, 12)
    fall = wheel + np.stack([0.1 - 1.95 * np.sin(r * 1.62), r * 0, 2.15 - 3.6 * r ** 1.9], 1)
    for y in np.linspace(-0.3, 0.3, 5):
        s.tube(fall + [0, y, 0] + s.rng.normal(0, 0.025, (12, 3)), 0.06 + 0.07 * r, (0.80, 0.92, 0.98), sides=6, slot=WATER)
    s.block(wheel + [-0.3, -0.25, -1.66], [5.6, 2.9, 0.12], (0.36, 0.60, 0.72), soft=1, rough=0.02, slot=WATER, detail=6)
    for k in range(26):
        a = k * 2 * math.pi / 26
        s.block(wheel + [-0.3 + 2.85 * math.cos(a), -0.25 + 1.5 * math.sin(a), -1.62], s.rng.uniform(0.35, 0.65, 3) * [1, 1, 0.8], STONE, turn(*s.rng.uniform(-20, 20, 3)), soft=1, rough=0.12, moss=0.7)
    return s


def mill_wheel(seed):
    s = Shape(seed)
    around = np.linspace(0, 2 * math.pi, 25)
    for y in (-0.42, 0.42):
        for radius in (1.62, 1.18):
            for k in range(24):
                a = (around[k] + around[k + 1]) / 2
                s.block([radius * math.cos(a), y, radius * math.sin(a)], [radius * 0.275, 0.12, 0.19], WOOD, turn(0, 90 - math.degrees(a)), soft=0.3, moss=0.25)
        for k in range(8):
            a = k * math.pi / 4
            s.block([0.8 * math.cos(a), y, 0.8 * math.sin(a)], [1.6, 0.12, 0.13], WOOD, turn(0, -math.degrees(a)), soft=0.35)
    for k in range(16):
        a = k * math.pi / 8
        s.block([1.44 * math.cos(a), 0, 1.44 * math.sin(a)], [0.5, 0.86, 0.06], np.array(WOOD) * 0.85, turn(0, -math.degrees(a) - 22), soft=0.3, moss=0.3)
    s.block([0, 0, 0], [0.55, 1.1, 0.55], WOOD, soft=0.7)
    return s


def fence(seed):
    """Three metres of crooked fence, with a post at its left end."""
    s = Shape(seed)
    s.block([0, 0, 0.62], [0.26, 0.26, 1.5], WOOD, turn(2, 3), soft=0.45, rough=0.06, moss=0.5)
    s.block([0, 0, 1.4], [0.33, 0.33, 0.14], WOOD, soft=0.7, moss=0.9)
    for z, tilt in ((0.48, 1.5), (1.02, -1.8)):
        s.block([1.5, 0.02, z], [3.15, 0.13, 0.19], WOOD, turn(0, tilt), soft=0.4, rough=0.05, moss=0.5)
    s.ivy([-0.15, -0.16, 0.0], [1.3, 0, 0], [0, 0, 1.2], [0, -1, 0], 260, IVY, [(0.1, 0.6, 0.35), (0.6, 0.9, 0.2)], 0.13)
    return s


def lantern(seed):
    """A lamp hanging from an ivy-covered post. The light itself comes from the game."""
    s = Shape(seed)
    t = np.linspace(0, 1, 9)
    s.tube(np.stack([0.1 * np.sin(t * 4), t * 0, t * 4.6 - 0.2], 1), 0.26 - 0.07 * t + 0.14 * np.exp(-t * 9), BARK, sides=14, ridges=0.09, moss=0.5)
    s.block([0.75, 0, 4.15], [2.3, 0.24, 0.26], WOOD, turn(0, -3), soft=0.45, moss=0.8)
    s.block([0.5, 0, 3.72], [1.05, 0.15, 0.17], WOOD, turn(0, -45), soft=0.4)
    s.tube([[1.6, 0, 4.1], [1.6, 0, 3.8], [1.6, 0, 3.55]], [0.025] * 3, IRON, sides=6)
    s.block([1.6, 0, 3.05], [0.36, 0.36, 0.58], LAMP, soft=0.3, rough=0, slot=GLOW)
    for a in range(4):
        x, y = 0.2 * (1 if a % 2 else -1), 0.2 * (1 if a > 1 else -1)
        s.block([1.6 + x, y, 3.05], [0.045, 0.045, 0.66], IRON, detail=2)
    for z, w, h in ((3.42, 0.56, 0.1), (3.5, 0.36, 0.12), (2.71, 0.5, 0.08), (2.64, 0.28, 0.08)):
        s.block([1.6, 0, z], [w, w, h], IRON, soft=0.5, detail=2)
    for y in (-0.24, 0.24):
        s.ivy([-0.24, y, 0], [0.5, 0, 0], [0, 0, 4.3], [0, y, 0], 260, IVY, [(0.5, 0.15, 0.6), (0.5, 0.5, 0.5), (0.5, 0.9, 0.5)], 0.15)
    return s


def arch(seed):
    """What is left of an old gate."""
    s = Shape(seed)
    for x, high in ((-2.6, 4.2), (1.5, 4.2)):
        wall(s, [x, -0.55, 0], [1.15, 0, 0], high, 0.6)
        wall(s, [x, 0.55, 0], [1.15, 0, 0], high, 0.6)
        wall(s, [x - 0.02, 0.6, 0], [0, -1.2, 0], high, 0.4)
        wall(s, [x + 1.17, -0.6, 0], [0, 1.2, 0], high, 0.4)
    wall(s, [2.6, 0, 0], [1.9, 0, 0], 2.3, 0.8, gable=0.9)
    for k in range(13):
        a = math.pi * k / 12
        s.block([0.02 + 2.0 * math.cos(a), 0, 4.15 + 1.75 * math.sin(a)], [0.8, 1.5, 0.56], STONE, turn(0, -math.degrees(a)), soft=0.4, rough=0.06, moss=0.7)
    for k in range(9):
        x = -2.6 + k * 0.62
        s.block([x + 0.2, 0, 5.3 + 1.2 * math.sin(math.pi * (k + 0.6) / 9.5) + s.rng.uniform(-0.15, 0.2)], s.rng.uniform(0.6, 0.95, 3) * [1, 1.4, 0.8], STONE, turn(0, *s.rng.uniform(-9, 9, 2)), soft=0.5, rough=0.08, moss=0.9)
    s.ivy([-2.7, -0.9, 0], [1.4, 0, 0], [0, 0, 5.6], [0, -1, 0], 300, IVY, [(0.4, 0.95, 0.35), (0.2, 0.5, 0.25), (0.7, 0.1, 0.3)])
    s.ivy([1.4, -0.9, 0], [1.4, 0, 0], [0, 0, 5.6], [0, -1, 0], 300, IVY, [(0.6, 0.9, 0.38), (0.9, 0.45, 0.28)])
    s.ivy([-1.9, -0.8, 4.6], [3.8, 0, 0], [0, 0, 2.0], [0, -1, 0], 300, IVY, [(0.3, 0.9, 0.3), (0.8, 0.8, 0.25)])
    for x in (-1.3, -0.7, 0.9):  # Ivy hanging in the opening.
        s.ivy([x, -0.5, 3.6], [0.35, 0, 0], [0, 0, 2.0], [0, -1, 0], 420, IVY, [(0.5, 0.6, 0.55)], 0.15)
    return s


def hill(seed):
    """A soft mound, 20 metres across, for the land behind the meadow."""
    s = Shape(seed)
    n = 40
    g = np.linspace(-1, 1, n)
    x, y = np.meshgrid(g, g, indexing="ij")
    far = np.clip(1 - np.hypot(x, y), 0, 1)
    z = (3 * far ** 2 - 2 * far ** 3) * (1 + 0.12 * np.sin(x * 5 + seed) + 0.1 * np.cos(y * 6))
    points = np.stack([x * 10, y * 10, z * 3 - 0.15], -1)
    dx, dy = np.gradient(points, axis=0), np.gradient(points, axis=1)
    c = np.array([0.40, 0.55, 0.18]) * (0.8 + 0.3 * z[..., None] + 0.07 * np.sin(x * 13 + y * 9)[..., None])
    quads = [[i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1] for i in range(n - 1) for j in range(n - 1)]
    s.add(points.reshape(-1, 3), np.cross(dx, dy).reshape(-1, 3), c.reshape(-1, 3), quads, LEAF)
    return s


SHAPES = {
    "tree_old": lambda: tree(3, 13.5, 1.0, LEAVES, 0.95),
    "tree_tall": lambda: tree(11, 11.0, -0.5, (0.38, 0.60, 0.22), 0.5),
    "tree_gold": lambda: tree(23, 9.0, 0.6, (0.72, 0.62, 0.17), 0.45),
    "bush_a": lambda: bush(5, (0.34, 0.52, 0.18), 12), "bush_b": lambda: bush(6, (0.40, 0.56, 0.17), 0),
    "grass_a": lambda: grass(1), "grass_b": lambda: grass(2, 54, 0.55), "daisies": lambda: grass(3, 44, 0.34, "daisy"),
    "bells": lambda: grass(4, 44, 0.36, "bell"), "foxgloves": lambda: grass(9, 40, 0.4, "fox"),
    "rock_a": lambda: rock(7), "mill": lambda: mill(8), "mill_wheel": lambda: mill_wheel(8), "fence": lambda: fence(12),
    "lantern": lambda: lantern(13), "arch": lambda: arch(14), "hill": lambda: hill(2),
}


def save(name, s, folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    points, normals, colours = (np.concatenate(v) for v in (s.points, s.normals, s.colours))
    faces = [list(dict.fromkeys(f)) for group in s.faces for f in group.tolist()]  # A pointed blade names its tip twice.
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces)
    for slot in SLOTS:
        mesh.materials.append(bpy.data.materials.new(slot))
    mesh.polygons.foreach_set("material_index", np.concatenate(s.slots).astype(np.int32))
    paint = mesh.color_attributes.new("Paint", "BYTE_COLOR", "POINT")
    paint.data.foreach_set("color_srgb", np.concatenate([colours, np.ones((len(colours), 1))], 1).astype(np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    mesh.normals_split_custom_set_from_vertices(normals.tolist())
    mesh.uv_layers.new(name="UV")
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(thing)
    bpy.ops.export_scene.fbx(filepath=os.path.join(folder, f"{name}.fbx"), object_types={"MESH"}, colors_type="SRGB", mesh_smooth_type="OFF", add_leaf_bones=False, bake_anim=False)
    print(f"SCENERY {name}: {len(points)} points, {len(faces)} faces, {points.min(0).round(1)} to {points.max(0).round(1)}")


if __name__ == "__main__":
    folder, *names = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(folder, exist_ok=True)
    for name in names or SHAPES:
        save(name, SHAPES[name](), folder)
