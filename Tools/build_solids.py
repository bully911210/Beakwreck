"""Turns painted sprites into solid shapes: a rounded or slab mesh, a normal map, and broken pieces.

Reads the pictures from build_art.py and writes OBJ meshes and normal maps. A mesh fits the engine's
100 x 100 plane, so a solid can stand in for a flat sprite of the same name. Thickness is in the same
unit, as a share of the picture's height.
Run: python Tools/build_solids.py [art folder]   then import with Tools/import_solids.py
"""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ART = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "Saved/GameArt"
OUT = ART / "solid"
GRID = 150                      # cells along the longer side of a mesh
SOLID = 0.5                     # alpha that counts as paint

# How thick each picture is at its middle, as a share of its height.
ROUND = {
    **{f"bird_{p}": .34 for p in ("body", "blink", "pulled", "fly", "hurt", "win")},
    **{f"grumblin{p}": .30 for p in ("", "_blink", "_laugh", "_scared", "_hurt", "_fall")},
    **{f"wing_{p}": .06 for p in ("up", "out", "down", "fold")},
    **{f"hat_{p}": .30 for p in ("aviator", "crown", "pirate", "tophat", "viking", "wizard")},
    "egg": .36, "ring": .07, "pad": .22, "slingshot": .10, "helmet": .30, "balloon": .30, "barrel": .34,
    "fx_band": .5, "deco1_meadow": .20, "deco2_meadow": .22, "pillar_meadow": .11, "feather": .05,
}
SLABS = {"beam_meadow": 5, "block_meadow": 1}   # pieces are this many times longer than wide


def load(name):
    return np.asarray(Image.open(ART / f"tex/{name}.png").convert("RGBA")).astype(np.float32) / 255


def inflate(mask):
    """Height of a soft balloon pinned to the outline: the root of a relaxed membrane, solved coarse to fine."""
    levels = [mask]
    while min(levels[-1].shape) > 12:
        m = levels[-1]
        levels.append(np.asarray(Image.fromarray(m).resize((m.shape[1] // 2, m.shape[0] // 2), Image.BILINEAR)))
    h = np.zeros_like(levels[-1])
    for m in reversed(levels):
        if h.shape != m.shape:
            h = np.asarray(Image.fromarray(h).resize((m.shape[1], m.shape[0]), Image.BILINEAR)) * 4
        inside = m > SOLID
        for _ in range(150):
            p = np.pad(h, 1)
            h = np.where(inside, (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4 + 1, 0).astype(np.float32)
    h = np.sqrt(h)
    return h / max(h.max(), 1e-6)


def normal_map(name, rgba, strength=2.2):
    """Relief read from the paint itself: light strokes stand up, dark lines sink."""
    a = rgba[..., 3]
    luma = Image.fromarray(((rgba[..., :3] @ [.3, .6, .1]) * 255).astype(np.uint8))
    fine = np.asarray(luma.filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255
    broad = np.asarray(luma.filter(ImageFilter.GaussianBlur(14)), np.float32) / 255
    h = (fine - broad) * a
    dy, dx = np.gradient(h * strength * 6)
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    Image.fromarray(((n * .5 + .5) * 255).round().astype(np.uint8)).save(OUT / f"n_{name}.png")


def write(name, v, uv, n, faces):
    # The importer mirrors y, so the file holds the mirror image.
    rows = [f"v {x:.4f} {-y:.4f} {z:.4f}" for x, y, z in v]
    rows += [f"vt {a:.5f} {1 - b:.5f}" for a, b in uv]
    rows += [f"vn {x:.4f} {-y:.4f} {z:.4f}" for x, y, z in n]
    rows += [f"f {a}/{a}/{a} {c}/{c}/{c} {b}/{b}/{b}" for a, b, c in np.asarray(faces) + 1]
    (OUT / f"s_{name}.obj").write_text("\n".join(rows) + "\n")


def round_solid(name):
    rgba = load(name)
    normal_map(name, rgba)
    high, wide = rgba.shape[:2]
    step = max(high, wide) / GRID
    gw, gh = max(8, round(wide / step)), max(8, round(high / step))
    small = np.asarray(Image.fromarray(rgba[..., 3]).resize((gw + 1, gh + 1), Image.BOX)).copy()
    h = inflate(small) * ROUND[name] * 100
    used = small > .02
    grown = np.pad(used, 1)
    used = grown[1:-1, 1:-1] | grown[:-2, 1:-1] | grown[2:, 1:-1] | grown[1:-1, :-2] | grown[1:-1, 2:]
    ys, xs = np.mgrid[0:gh + 1, 0:gw + 1]
    u, t = xs / gw, ys / gh
    # Slopes in real proportions, because x is stretched by the picture's shape later.
    gy, gx = np.gradient(h, 100 / gh, 100 / gw)
    keep = used[:-1, :-1] & used[1:, :-1] & used[:-1, 1:] & used[1:, 1:]
    at = np.arange((gw + 1) * (gh + 1)).reshape(gh + 1, gw + 1)
    a, b, c, d = at[:-1, :-1][keep], at[:-1, 1:][keep], at[1:, 1:][keep], at[1:, :-1][keep]
    front = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    points, normals, uvs, faces = [], [], [], []
    for side in (1, -1):
        faces.append((front if side > 0 else front[:, ::-1]) + len(points) * at.size)
        points.append(np.stack([u * 100 - 50, t * 100 - 50, h * side], -1).reshape(-1, 3))
        n = np.stack([-gx, -gy, np.full(h.shape, float(side))], -1)
        normals.append((n / np.linalg.norm(n, axis=-1, keepdims=True)).reshape(-1, 3))
        uvs.append(np.stack([u, t], -1).reshape(-1, 2))
    faces = np.concatenate(faces)
    live, new = np.unique(faces, return_inverse=True)
    write(name, np.concatenate(points)[live], np.concatenate(uvs)[live], np.concatenate(normals)[live], new.reshape(faces.shape))
    return name


def clip(poly, p, n):
    """The part of a convex outline on the inner side of a line."""
    out, d = [], (poly - p) @ n
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        if d[i] <= 0:
            out.append(poly[i])
        if (d[i] < 0) != (d[j] < 0) and d[i] != d[j]:
            out.append(poly[i] + (poly[j] - poly[i]) * d[i] / (d[i] - d[j]))
    return np.array(out)


def prism(name, poly, core, centre, bevel):
    """An outline pushed through from front (z 50) to back, with worn front edges."""
    x0, y0, x1, y1 = core
    mid = poly.mean(0)
    size = np.array([x1 - x0, y1 - y0])
    inner = poly - np.sign(poly - mid) * np.minimum(np.abs(poly - mid) * .5, bevel)
    v, uv, n, f = [], [], [], []

    def add(points, normal, pictures):
        base = len(v)
        v.extend(points); uv.extend(pictures); n.extend([normal] * len(points))
        f.extend([base, base + i, base + i + 1] for i in range(1, len(points) - 1))

    rim = .11 if size[0] > 0 and bevel[0] < 2.9 else .03   # Beams are painted with a bright edge, and the real light makes its own.
    picture = lambda p: (np.clip(p, [x0 + size[0] * .004, y0 + size[1] * rim], [x1 - size[0] * .004, y1 - size[1] * rim]) + 50) / 100
    add([(*p, 50) for p in inner], (0, 0, 1), [picture(p) for p in inner])
    add([(*p, -50) for p in poly[::-1]], (0, 0, -1), [picture(p) for p in poly[::-1]])
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        edge = poly[j] - poly[i]
        out = np.array([edge[1], -edge[0]]) / (np.linalg.norm(edge) + 1e-6)
        slope = (out[0] * .7, out[1] * .7, .7)
        add([(*inner[j], 50), (*inner[i], 50), (*poly[i], 50 - bevel[1]), (*poly[j], 50 - bevel[1])], slope, [picture(p) for p in (inner[j], inner[i], poly[i], poly[j])])
        # The side shows the paint just inside the edge, as deep as the solid is.
        inward = np.array([-out[0], -out[1]]) * size * .42
        add([(*poly[j], 50 - bevel[1]), (*poly[i], 50 - bevel[1]), (*poly[i], -50), (*poly[j], -50)], (*out, 0),
            [picture(poly[j]), picture(poly[i]), picture(poly[i] + inward), picture(poly[j] + inward)])
    write(name, np.array(v) - [centre[0], centre[1], 0], uv, n, f)


def slab(name, long, core):
    rgba = load(name)
    normal_map(name, rgba)
    x0, y0, x1, y1 = np.array(core) * 100 - 50
    box = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
    bevel = np.array([5 / max(long * 1.6, 1), 5.]) if long > 1 else np.array([3., 3.])
    prism(name, box, (x0, y0, x1, y1), (0, 0), bevel)
    rng = np.random.default_rng(7)
    count = 9 if long > 1 else 11
    shape = np.array([long * 1.0, 1.0])
    seeds = np.stack([(np.arange(count) + rng.uniform(.15, .85, count)) / count if long > 1 else rng.uniform(.05, .95, count), rng.uniform(.1, .9, count)], 1)
    seeds = seeds * [x1 - x0, y1 - y0] + [x0, y0]
    pieces = []
    for i, s in enumerate(seeds):
        poly = box.astype(float)
        for j, o in enumerate(seeds):
            if i != j and len(poly) > 2:
                way = (o - s) * shape          # Distances as they look on the real, stretched block.
                poly = clip(poly, (o + s) / 2, way * shape)
        if len(poly) < 3:
            continue
        centre = (poly.min(0) + poly.max(0)) / 2
        prism(f"{name}_{len(pieces)}", poly, (x0, y0, x1, y1), centre, bevel * .5)
        pieces.append([round(float(c), 3) for c in centre])
    return name, pieces


def cracks():
    """Two depths of cracks: the red channel opens first, the green one near breaking."""
    rng, n = np.random.default_rng(3), 512
    y, x = np.mgrid[0:n, 0:n] / n
    wob = lambda f, k: .02 * np.sin(x * f + k) + .02 * np.sin(y * f * 1.3 + k * 2)
    planes = []
    for count in (5, 13):
        p = rng.uniform(0, 1, (count, 2))
        d = np.stack([np.hypot((x + wob(23, i) - a + .5) % 1 - .5, (y + wob(31, i + 4) - b + .5) % 1 - .5) for i, (a, b) in enumerate(p)])
        d.sort(0)
        planes.append(np.clip(1 - (d[1] - d[0]) / .016, 0, 1))
    Image.fromarray((np.dstack([planes[0], planes[1], np.zeros((n, n))]) * 255).astype(np.uint8)).save(OUT / "cracks.png")


def turf():
    """Grass seen from above, stroke by stroke in the greens of the painted meadow, and the row of plants on its own."""
    rgba = load("ground_meadow")
    top = round(rgba.shape[0] * .1524)
    side, rng = 1024, np.random.default_rng(1)
    im = Image.new("RGB", (side, side), (62, 84, 22))
    pen = ImageDraw.Draw(im)
    greens = np.array([(44, 66, 20), (66, 92, 24), (92, 118, 30), (126, 144, 38), (164, 168, 54)], float)
    for light in np.sort(rng.beta(2, 2.2, 15000)):       # Dark blades first, so the light ones lie on top.
        spot = light * (len(greens) - 1)
        low = min(int(spot), len(greens) - 2)
        colour = greens[low] + (greens[low + 1] - greens[low]) * (spot - low) + rng.normal(0, 5, 3)
        (x, y), way, far = rng.uniform(0, side, 2), rng.normal(-1.45, .5), rng.uniform(12, 34)
        tip = far * np.cos(way), far * np.sin(way)
        for ox in (0, -side, side):
            for oy in (0, -side, side):
                if -40 < x + ox < side + 40 and -40 < y + oy < side + 40:
                    pen.line([(x + ox, y + oy), (x + ox + tip[0] * .55, y + oy + tip[1] * .6), (x + ox + tip[0], y + oy + tip[1])],
                             fill=tuple(int(c) for c in np.clip(colour, 0, 255)), width=int(rng.integers(2, 5)))
    im.save(OUT / "turf_meadow.png")
    plants = rgba[:top + 26].copy()
    fade = np.linspace(1, 0, 14)
    plants[-14:, :, 3] *= (fade > .5)[:, None]
    Image.fromarray((plants * 255).astype(np.uint8)).save(OUT / "plants_meadow.png")


def card(name, rgba=None):
    """A flat picture that takes light: the front of the earth and the rows of plants."""
    normal_map(name, load(name) if rgba is None else rgba)
    square = np.array([[-50, -50], [50, -50], [50, 50], [-50, 50]], float)
    write(name, [(*p, 0) for p in square], (square + 50) / 100, [(0, 0, 1)] * 4, [[0, 1, 2], [0, 2, 3]])


def noise():
    """Random numbers for smoke in depth: green holds the layer behind red, so one look gives both."""
    grain = np.random.default_rng(5).integers(0, 256, (256, 256), np.uint8)
    behind = np.roll(grain, (-17, -37), (0, 1))
    Image.fromarray(np.dstack([grain, behind, np.zeros_like(grain)])).save(OUT / "noise.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    cores = json.loads((ROOT / "Content/Data/Sprites.json").read_text())
    cracks(); turf(); noise()
    card("ground_meadow")
    card("plants_meadow", np.asarray(Image.open(OUT / "plants_meadow.png")).astype(np.float32) / 255)
    with ProcessPoolExecutor(10) as pool:
        for done in pool.map(round_solid, ROUND):
            print(done, end=" ")
    pieces = dict(slab(n, long, cores[n]["core"]) for n, long in SLABS.items())
    (ROOT / "Content/Data/Pieces.json").write_text(json.dumps(pieces, indent="\t") + "\n")
    print({k: len(v) for k, v in pieces.items()})
