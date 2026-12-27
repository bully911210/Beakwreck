"""Checks the solid shapes: pieces fill the whole block, and every shape and level is complete. Run: python -m unittest Tools/test_solids.py"""
import json, sys, unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_solids as solids

DATA = solids.ROOT / "Content/Data"
MESHES = solids.ROOT / "Content/Solid"


class Clip(unittest.TestCase):
    SQUARE = np.array([[0, 0], [2, 0], [2, 2], [0, 2]], float)

    def test_keeps_the_inner_side(self):
        half = solids.clip(self.SQUARE, np.array([1., 0]), np.array([1., 0]))
        self.assertEqual(half[:, 0].max(), 1)
        self.assertEqual(len(half), 4)

    def test_far_line_changes_nothing(self):
        self.assertEqual(len(solids.clip(self.SQUARE, np.array([5., 0]), np.array([1., 0]))), 4)


class Inflate(unittest.TestCase):
    def test_a_disc_is_highest_in_the_middle_and_flat_outside(self):
        y, x = np.mgrid[-1:1:64j, -1:1:64j]
        h = solids.inflate((np.hypot(x, y) < .8).astype(np.float32))
        self.assertAlmostEqual(h.max(), 1, 5)
        self.assertGreater(h[32, 32], .98)
        self.assertEqual(h[0, 0], 0)


class Files(unittest.TestCase):
    def test_every_piece_is_imported_and_lies_on_the_block(self):
        for name, middles in json.loads((DATA / "Pieces.json").read_text()).items():
            self.assertGreaterEqual(len(middles), 6)
            for i, (x, y) in enumerate(middles):
                self.assertTrue((MESHES / f"s_{name}_{i}.uasset").exists(), f"{name}_{i}")
                self.assertLess(max(abs(x), abs(y)), 50)

    def test_every_round_shape_is_imported_with_its_normal_map(self):
        for name in [*solids.ROUND, *solids.SLABS]:
            for kind in ("s_", "n_"):
                self.assertTrue((MESHES / f"{kind}{name}.uasset").exists(), kind + name)

    def test_solid_levels_only_use_a_world_that_has_shapes(self):
        for path in (DATA / "Levels").glob("*.json"):
            level = json.loads(path.read_text(encoding="utf-8"))
            if level.get("look", {}).get("bSolid"):
                self.assertTrue((MESHES / f"s_ground_{level['world']}.uasset").exists(), path.name)


if __name__ == "__main__":
    unittest.main()
