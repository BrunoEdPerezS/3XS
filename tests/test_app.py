import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import app_engine
import progress


class TestProgress(unittest.TestCase):
    def setUp(self):
        progress.reset()

    def test_bigshifts_and_chunks(self):
        progress.begin("guitar", 0.5, 0.5)
        progress._report("BigShifts passes...", 0, 2, created=True)
        progress._report("Processing audio chunks", 0, 100, created=True)
        self.assertAlmostEqual(progress.snapshot()["pct"], 50.0, places=1)
        progress._report("Processing audio chunks", 50, 100, created=False)
        self.assertAlmostEqual(progress.snapshot()["pct"], 62.5, places=1)
        progress._report("Processing audio chunks", 100, 100, created=False)
        self.assertAlmostEqual(progress.snapshot()["pct"], 75.0, places=1)
        progress._report("Processing audio chunks", 0, 100, created=True)
        progress._report("Processing audio chunks", 100, 100, created=False)
        self.assertAlmostEqual(progress.snapshot()["pct"], 100.0, places=1)

    def test_finish(self):
        progress.begin("x", 0, 1)
        progress.finish()
        snap = progress.snapshot()
        self.assertEqual(snap["pct"], 100.0)
        self.assertFalse(snap["active"])


class TestOptions(unittest.TestCase):
    def test_preset_calidad(self):
        opts = app_engine.parse_options("guitar", {"preset": "calidad"})
        self.assertEqual(opts["quality"], "high")
        self.assertTrue(opts["no_tta"])
        self.assertEqual(opts["cascade"], 1)
        self.assertTrue(opts["skip_stage1"])

    def test_ensemble_requires_stage1(self):
        opts = app_engine.parse_options("guitar", {"preset": "ensemble"})
        self.assertFalse(opts["skip_stage1"])

    def test_overrides(self):
        opts = app_engine.parse_options(
            "full",
            {
                "preset": "rapido",
                "quality": "max",
                "cascade": 3,
                "cascade_band": "80-1500",
                "stage1_overlap": 2,
            },
        )
        self.assertEqual(opts["quality"], "max")
        self.assertEqual(opts["cascade"], 3)
        self.assertEqual(opts["cascade_band_tuple"], (80.0, 1500.0))
        self.assertEqual(opts["stage1_overlap"], 2)
        self.assertFalse(opts["skip_stage1"])

    def test_estimate_positive(self):
        opts = app_engine.parse_options("guitar", {"preset": "calidad"})
        self.assertGreater(app_engine.estimate_seconds(387.0, "guitar", opts), 30)


if __name__ == "__main__":
    unittest.main()
