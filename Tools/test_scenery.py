"""Checks the building blocks of the 3D background, and that every shape the game plants is there."""
import re, sys, unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenery_shapes as shapes

ROOT = Path(__file__).resolve().parents[1]
MESHES = ROOT / "Content/Solid/Scenery"


class Turn(unittest.TestCase):
    def test_turns_the_way_the_right_hand_does(self):
        np.testing.assert_allclose(shapes.turn(z=90) @ [1, 0, 0], [0, 1, 0], atol=1e-9)
        np.testing.assert_allclose(shapes.turn(x=90) @ [0, 1, 0], [0, 0, 1], atol=1e-9)
        np.testing.assert_allclose(shapes.turn(y=90) @ [0, 0, 1], [1, 0, 0], atol=1e-9)

    def test_keeps_lengths(self):
        r = shapes.turn(20, -35, 140)
        np.testing.assert_allclose(r @ r.T, np.eye(3), atol=1e-9)


class Blocks(unittest.TestCase):
    def test_a_block_is_complete_and_about_its_own_size(self):
        s = shapes.Shape(1)
        s.block((0, 0, 1), (2, 1, 1), (.5, .5, .5))
        points, normals, colours, faces = (np.concatenate(v) for v in (s.points, s.normals, s.colours, s.faces))
        self.assertEqual(len(points), len(normals))
        self.assertEqual(len(points), len(colours))
        self.assertLess(faces.max(), len(points))
        self.assertTrue(np.isfinite(points).all())
        np.testing.assert_allclose(np.ptp(points, axis=0), (2, 1, 1), atol=.35)
        self.assertTrue(((colours >= 0) & (colours <= 1)).all())

    def test_the_same_seed_gives_the_same_shape(self):
        def made(seed):
            s = shapes.Shape(seed)
            s.block((0, 0, 0), (1, 1, 1), (.5, .5, .5))
            return np.concatenate(s.points)
        np.testing.assert_array_equal(made(4), made(4))
        self.assertFalse(np.array_equal(made(4), made(5)))


class Files(unittest.TestCase):
    def test_every_shape_the_game_plants_is_imported(self):
        code = (ROOT / "Source/FlapSmash/StageScenery.cpp").read_text(encoding="utf-8")
        built = set(re.findall(r'"(\w+)": lambda', (ROOT / "Tools/build_scenery.py").read_text(encoding="utf-8")))
        used = {name for name in re.findall(r'TEXT\("(\w+)"\)', code) if name in built}
        self.assertGreaterEqual(len(used), 14)
        planted = set(re.findall(r'\{ TEXT\("(\w+)"\)', code)) | set(re.findall(r'Stand\(TEXT\("(\w+)"\)', code))
        self.assertEqual(planted - built, set())
        for name in used:
            self.assertTrue((MESHES / f"{name}.uasset").exists(), name)


if __name__ == "__main__":
    unittest.main()
