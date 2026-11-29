import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

import models
from stemsep import (
    StemsepError,
    build_parser,
    compose_demucs_no_guitar,
    compose_no_guitar,
    load_config,
    quality_params,
    sum_stems,
    validate_input,
)


class TestConfig(unittest.TestCase):
    def test_load_config_returns_defaults(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump({"defaults": {"output_dir": "./salida", "device": "cuda"}}, f)
            tmp = f.name
        try:
            cfg = load_config(tmp)
            self.assertEqual(cfg["output_dir"], "./salida")
            self.assertEqual(cfg["device"], "cuda")
        finally:
            os.unlink(tmp)

    def test_load_config_missing_file_returns_empty(self):
        self.assertEqual(load_config("no_existe.json"), {})

    def test_load_config_invalid_json_returns_empty(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            f.write("esto no es json")
            tmp = f.name
        try:
            self.assertEqual(load_config(tmp), {})
        finally:
            os.unlink(tmp)


class TestValidateInput(unittest.TestCase):
    def test_valid_wav(self):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tmp = f.name
        try:
            self.assertEqual(str(validate_input(tmp)), tmp)
        finally:
            os.unlink(tmp)

    def test_valid_mp3(self):
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            tmp = f.name
        try:
            self.assertEqual(str(validate_input(tmp)), tmp)
        finally:
            os.unlink(tmp)

    def test_rejects_unsupported_format(self):
        with tempfile.NamedTemporaryFile(suffix=".flac", delete=False) as f:
            tmp = f.name
        try:
            with self.assertRaises(StemsepError):
                validate_input(tmp)
        finally:
            os.unlink(tmp)

    def test_rejects_missing_file(self):
        with self.assertRaises(StemsepError):
            validate_input("no_existe.wav")


class TestComposition(unittest.TestCase):
    def _stems(self, channels=2, samples=1000):
        rng = np.random.default_rng(0)
        out = {}
        for name in ("vocals", "drums", "bass", "other_residual"):
            out[name] = rng.standard_normal((channels, samples)).astype(np.float32) * 0.05
        return out

    def test_bus_sum_without_scale(self):
        stems = self._stems()
        mix, scale = compose_no_guitar(stems, 2, 1000, style="bus")
        self.assertEqual(mix.shape, (2, 1000))
        self.assertEqual(scale, 1.0)
        expected = sum(stems.values())
        np.testing.assert_allclose(mix, expected, rtol=1e-5, atol=1e-6)

    def test_mix_style_uses_residual(self):
        residual = np.full((2, 500), 0.25, dtype=np.float32)
        mix, scale = compose_no_guitar(
            {"other_residual": residual}, 2, 500, style="mix"
        )
        np.testing.assert_allclose(mix, residual)
        self.assertEqual(scale, 1.0)

    def test_peak_safety_scales(self):
        residual = np.full((2, 500), 1.5, dtype=np.float32)
        mix, scale = compose_no_guitar(
            {"other_residual": residual}, 2, 500, style="mix"
        )
        self.assertLess(scale, 1.0)
        self.assertLessEqual(float(np.max(np.abs(mix))), 0.9886)

    def test_length_and_channels_fit(self):
        stems = self._stems(channels=1, samples=400)
        stems["vocals"] = np.zeros((2, 800), dtype=np.float32)
        mix, _ = compose_no_guitar(stems, 2, 400, style="bus")
        self.assertEqual(mix.shape, (2, 400))

    def test_demucs_composition_excludes_guitar(self):
        rng = np.random.default_rng(1)
        stems = {
            "vocals": rng.standard_normal((2, 300)).astype(np.float32) * 0.05,
            "drums": rng.standard_normal((2, 300)).astype(np.float32) * 0.05,
            "bass": rng.standard_normal((2, 300)).astype(np.float32) * 0.05,
            "other": rng.standard_normal((2, 300)).astype(np.float32) * 0.05,
            "piano": rng.standard_normal((2, 300)).astype(np.float32) * 0.05,
            "guitar": rng.standard_normal((2, 300)).astype(np.float32) * 0.05,
        }
        mixed, _ = compose_demucs_no_guitar(stems)
        expected = sum(v for k, v in stems.items() if k != "guitar")
        np.testing.assert_allclose(mixed, expected, rtol=1e-5, atol=1e-6)

    def test_sum_stems_excludes(self):
        stems = self._stems()
        total = sum_stems(stems, exclude=("drums",), channels=2, samples=1000)
        expected = sum(v for k, v in stems.items() if k != "drums")
        np.testing.assert_allclose(total, expected, rtol=1e-5, atol=1e-6)


class TestModels(unittest.TestCase):
    def test_catalog_has_required_models(self):
        self.assertIn("scnet_xl_ihf", models.CATALOG)
        self.assertIn("melband_guitar", models.CATALOG)
        for spec in models.list_models():
            self.assertTrue(spec.config)
            self.assertTrue(spec.checkpoint)
            self.assertIn(spec.engine, ("msst", "demucs"))

    def test_unknown_model_has_actionable_error(self):
        with self.assertRaises(models.ModelError) as ctx:
            models.get_spec("nope")
        self.assertIn("scnet_xl_ihf", str(ctx.exception))

    def test_sha256_file(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"stemsep")
            tmp = Path(f.name)
        try:
            import hashlib

            expected = hashlib.sha256(b"stemsep").hexdigest()
            self.assertEqual(models.sha256_file(tmp), expected)
        finally:
            tmp.unlink()

    def test_ensure_file_cache_hit(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.bin"
            path.write_bytes(b"abc")
            digest = models.sha256_file(path)
            result = models.ensure_file(path, url=None, expected_sha=digest)
            self.assertEqual(result, path)

    def test_ensure_file_bad_hash_deletes(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.bin"
            path.write_bytes(b"abc")
            with self.assertRaises(models.ModelError):
                models.ensure_file(path, url=None, expected_sha="0" * 64)
            self.assertFalse(path.exists())


class TestCli(unittest.TestCase):
    def test_parser_defaults(self):
        parser = build_parser(
            {
                "engine": "msst",
                "quality": "high",
                "pcm": "float",
                "device": "cuda",
                "guitar_input": "other",
            }
        )
        args = parser.parse_args(["tema.wav"])
        self.assertEqual(args.engine, "msst")
        self.assertEqual(args.quality, "high")
        self.assertEqual(args.pcm, "float")
        self.assertEqual(args.guitar_input, "other")
        self.assertEqual(args.stems, "all")

    def test_quality_profiles(self):
        self.assertEqual(quality_params("fast")["shifts"], 1)
        self.assertEqual(quality_params("high")["shifts"], 2)
        self.assertEqual(quality_params("max")["shifts"], 4)
        self.assertTrue(quality_params("max")["tta"])
        with self.assertRaises(StemsepError):
            quality_params("ultra")

    def test_parser_bleed_flags(self):
        parser = build_parser({})
        args = parser.parse_args(
            [
                "tema.wav",
                "--compose",
                "ensemble",
                "--no-tta",
                "--cascade",
                "2",
                "--cascade-gain",
                "0.7",
                "--cascade-band",
                "80-1500",
                "--skip-stage1",
            ]
        )
        self.assertEqual(args.compose, "ensemble")
        self.assertTrue(args.no_tta)
        self.assertEqual(args.cascade, 2)
        self.assertAlmostEqual(args.cascade_gain, 0.7)
        self.assertEqual(args.cascade_band, "80-1500")
        self.assertTrue(args.skip_stage1)

    def test_cascade_band_parsing(self):
        from stemsep import _bandpass

        signal = np.zeros((2, 1000), dtype=np.float32)
        signal[0, 100] = 1.0
        filtered = _bandpass(signal, 1000.0, 4000.0, 44100)
        self.assertEqual(filtered.shape, signal.shape)



if __name__ == "__main__":
    unittest.main()
