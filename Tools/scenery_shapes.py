"""Simple building blocks for build_scenery.py: stones, planks, branches and leaves with painted corners. Metres, Z up, front at -Y."""
import math
import numpy as np

HARD, LEAF, GLOW, WATER = range(4)
SLOTS = ("hard", "leaf", "glow", "water")


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def turn(x=0.0, y=0.0, z=0.0):
    """Rotation by degrees around X, then Y, then Z."""
    out = np.eye(3)
    for axis, angle in enumerate((x, y, z)):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        i, j = [k for k in range(3) if k != axis]
        r = np.eye(3)
        r[i, i] = r[j, j] = c
        r[i, j], r[j, i] = (-s, s) if axis != 1 else (s, -s)
        out = r @ out
    return out


def _round_box(n=3):
    """A cube skin of n by n squares on each side, with corners from -1 to 1."""
    points, quads = [], []
    ticks = np.linspace(-1, 1, n + 1)
    for axis in range(3):
        for side in (-1, 1):
            start = len(points)
            for a in ticks:
                for b in ticks:
                    p = [0, 0, 0]
                    p[axis], p[(axis + 1) % 3], p[(axis + 2) % 3] = side, a, b
                    points.append(p)
            for i in range(n):
                for j in range(n):
                    q = [start + i * (n + 1) + j, start + (i + 1) * (n + 1) + j, start + (i + 1) * (n + 1) + j + 1, start + i * (n + 1) + j + 1]
                    quads.append(q if side > 0 else q[::-1])
    return np.array(points, float), np.array(quads)


BOX = {n: _round_box(n) for n in (2, 3, 6)}


class Shape:
    """Collects points, faces, colours and normals, and becomes one mesh."""

    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.points, self.normals, self.colours, self.faces, self.slots = [], [], [], [], []
        self.count = 0

    def add(self, points, normals, colours, faces, slot):
        self.points.append(points)
        self.normals.append(unit(normals))
        self.colours.append(np.clip(np.broadcast_to(colours, (len(points), 3)), 0, 1))
        self.faces.append(np.asarray(faces) + self.count)
        self.slots.append(np.full(len(faces), slot))
        self.count += len(points)

    def shade(self, colour, spread=0.08):
        """The same colour, a little lighter or darker and warmer or cooler."""
        c = np.asarray(colour, float) * (1 + self.rng.normal(0, spread))
        return c * (1 + np.array([1, 0, -1]) * self.rng.normal(0, spread * 0.3))

    def block(self, at, size, colour, rotation=None, soft=0.35, rough=0.04, slot=HARD, detail=3, moss=0.0):
        """A stone or plank with soft edges. soft: 0 is a sharp box, 1 is an egg."""
        p, quads = BOX[detail]
        half = np.asarray(size, float) / 2
        ball = p / np.linalg.norm(p, axis=1, keepdims=True)
        edge = min(half) * soft
        core = np.clip(p * half, -(half - edge), half - edge)
        corner = np.sign(p) * (np.abs(p) > 0.999)
        lean = unit(np.where(np.abs(p) > 0.999, p, 0) + 0.25 * soft * ball)
        shape = core + unit(corner + 1e-6 * p) * edge if soft < 0.95 else ball * half
        wave = np.sin(p @ self.rng.normal(0, 2.2, (3, 3)) + self.rng.uniform(0, 6, 3)).sum(1, keepdims=True)
        shape = shape * (1 + wave * rough * 0.5)
        n = ball / half if soft >= 0.95 else lean
        r = np.eye(3) if rotation is None else rotation
        n = unit(n) @ r.T
        c = self.shade(colour)[None] * (1 + 0.10 * wave / 3) * (0.86 + 0.16 * n[:, 2:3])
        c = c + (np.array([0.42, 0.52, 0.16]) - c) * np.clip(n[:, 2:3] * 1.4 - 0.5 + 0.2 * wave, 0, 1) * moss
        self.add(shape @ r.T + np.asarray(at, float), n, c, quads, slot)

    def tube(self, path, radii, colour, sides=9, ridges=0.0, slot=HARD, moss=0.0):
        """A branch or rope along a path."""
        path, radii = np.asarray(path, float), np.asarray(radii, float)
        ahead = unit(np.gradient(path, axis=0))
        side = unit(np.cross(ahead, [0.31, 0.17, 0.94] if abs(ahead[0][2]) < 0.8 else [1, 0.1, 0]))
        up = np.cross(ahead, side)
        a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        ring = np.cos(a)[None, :, None] * side[:, None] + np.sin(a)[None, :, None] * up[:, None]
        bump = 1 + ridges * np.sin(a * 5 + np.linspace(0, 3, len(path))[:, None] * 2) + ridges * 0.6 * np.sin(a * 11 + 1.3 + np.linspace(0, 5, len(path))[:, None])
        points = (path[:, None] + ring * (radii[:, None] * bump)[..., None]).reshape(-1, 3)
        normals = ring.reshape(-1, 3)
        tone = (0.78 + 0.35 * (bump - 1) / max(ridges * 1.6, 1e-6) if ridges else np.ones_like(bump)).reshape(-1, 1)
        c = np.asarray(colour)[None] * tone * (0.9 + 0.12 * normals[:, 2:3])
        c = c + (np.array([0.40, 0.50, 0.15]) - c) * np.clip(normals[:, 2:3] - 0.1 + self.rng.normal(0, 0.15, (len(points), 1)), 0, 1) * moss
        quads = [[i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j] for i in range(len(path) - 1) for j in range(sides)]
        self.add(points, normals, c, quads, slot)

    def leaves(self, at, facing, normals, length, colours, wide=0.55, fold=0.22, slot=LEAF):
        """Many leaves at once: each is a folded diamond of four triangles, written as two quads."""
        at, facing, normals = np.asarray(at, float), unit(facing), unit(normals)
        n = len(at)
        length = np.broadcast_to(length, (n,))[:, None]
        side = unit(np.cross(facing, normals + self.rng.normal(0, 0.25, (n, 3))))
        lift = np.cross(side, facing)
        root, tip = at, at + facing * length
        middle = at + facing * length * 0.5 - lift * length * fold * 0.5
        left, right = at + facing * length * 0.42 + side * length * wide / 2, at + facing * length * 0.42 - side * length * wide / 2
        points = np.stack([root, left, tip, right, middle], 1).reshape(-1, 3)
        colours = np.broadcast_to(colours, (n, 3))
        tone = np.array([0.72, 1.0, 1.16, 1.0, 0.88])[None, :, None]
        base = np.arange(n)[:, None] * 5
        quads = np.concatenate([base + [0, 4, 2, 1], base + [0, 3, 2, 4]])
        self.add(points, np.repeat(normals, 5, 0), (colours[:, None] * tone).reshape(-1, 3), quads, slot)

    def puff(self, at, radius, count, colour, crown=None, size=0.24, flat=0.8):
        """A cushion of leaves around a dark heart. The light treats it as one soft ball."""
        at = np.asarray(at, float)
        d = unit(self.rng.normal(0, 1, (count, 3)))
        d[:, 2] = np.where(d[:, 2] < -0.75, -d[:, 2], d[:, 2])
        reach = radius * (0.72 + 0.34 * self.rng.random((count, 1)) ** 0.6)
        spots = at + d * reach * [1, 1, flat]
        light = np.clip(0.52 + 0.42 * d[:, 2:3] + 0.35 * (reach / radius - 0.85), 0.25, 1.2)
        c = np.asarray(colour) * light * (1 + self.rng.normal(0, 0.09, (count, 1))) * (1 + np.array([1.2, 0.3, -0.4]) * self.rng.normal(0, 0.07, (count, 1)))
        out = d if crown is None else unit(d + 0.7 * unit(at - np.asarray(crown)))
        droop = unit(d * 0.55 + self.rng.normal(0, 0.55, (count, 3)) + [0, 0, -0.35])
        self.leaves(spots, droop, out, size * self.rng.uniform(0.75, 1.3, count), c)
        self.block(at, np.array([1.25, 1.25, 1.25 * flat]) * radius, np.asarray(colour) * 0.42, soft=1, rough=0.08, slot=LEAF, detail=6)

    def ivy(self, corner, along, up, out, density, colour, patches, size=0.17):
        """Leaves on a flat wall, in patches given as (across, height, radius) from 0 to 1."""
        corner, along, up = (np.asarray(v, float) for v in (corner, along, up))
        area = np.linalg.norm(along) * np.linalg.norm(up)
        a = self.rng.random((int(area * density), 2))
        keep = np.zeros(len(a), bool)
        for x, z, r in patches:
            far = np.hypot((a[:, 0] - x) * np.linalg.norm(along), (a[:, 1] - z) * np.linalg.norm(up)) / (r * math.sqrt(area))
            keep |= far < self.rng.uniform(0.55, 1.05, len(a))
        a = a[keep]
        out = unit(out)
        spots = corner + a[:, :1] * along + a[:, 1:] * up + out * self.rng.uniform(0.04, 0.16, (len(a), 1))
        facing = -unit(up) * 0.8 + self.rng.normal(0, 0.45, (len(a), 3)) + out * 0.35
        c = np.asarray(colour) * self.rng.uniform(0.62, 1.2, (len(a), 1))
        self.leaves(spots, facing, out + self.rng.normal(0, 0.35, (len(a), 3)), size * self.rng.uniform(0.7, 1.3, len(a)), c, wide=0.8)
