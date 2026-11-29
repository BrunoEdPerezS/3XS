import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import naming


class TestSanitize(unittest.TestCase):
    def test_invalid_chars(self):
        self.assertEqual(naming.sanitize_base("AC/DC: Live?.wav"), "AC_DC_ Live_.wav")

    def test_reserved_name(self):
        self.assertEqual(naming.sanitize_base("CON"), "_CON")

    def test_empty_name(self):
        self.assertEqual(naming.sanitize_base("   ... "), "audio")

    def test_truncate_keeps_hash(self):
        base = "x" * 500
        out = naming.truncate(base, 40)
        self.assertLessEqual(len(out), 40)
        self.assertIn("_", out)

    def test_fit_base_long_directory(self):
        long_dir = Path("C:/" + "a" * 200)
        out = naming.fit_base(long_dir, "tema", "_noguitar", ".wav")
        self.assertLessEqual(len(out), naming.DEFAULT_MAX_BASE)


class TestUnique(unittest.TestCase):
    def test_collision_increment(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            first = naming.unique_path(root, "tema", "_noguitar")
            first.write_bytes(b"x")
            second = naming.unique_path(root, "tema", "_noguitar")
            self.assertNotEqual(first, second)
            self.assertIn(" (1)", second.name)

    def test_returns_path_inside_directory(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = naming.unique_path(root, "tema", "_guitar")
            self.assertEqual(path.parent, root)
            self.assertTrue(path.name.startswith("tema_guitar"))


if __name__ == "__main__":
    unittest.main()
