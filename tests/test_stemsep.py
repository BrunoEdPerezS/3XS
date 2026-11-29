import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from stemsep import load_config, validate_input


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
        cfg = load_config("no_existe.json")
        self.assertEqual(cfg, {})

    def test_load_config_invalid_json_returns_empty(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            f.write("esto no es json")
            tmp = f.name
        try:
            cfg = load_config(tmp)
            self.assertEqual(cfg, {})
        finally:
            os.unlink(tmp)


class TestValidateInput(unittest.TestCase):
    def test_valid_wav(self):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tmp = f.name
        try:
            result = validate_input(tmp)
            self.assertEqual(str(result), tmp)
        finally:
            os.unlink(tmp)

    def test_valid_mp3(self):
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            tmp = f.name
        try:
            result = validate_input(tmp)
            self.assertEqual(str(result), tmp)
        finally:
            os.unlink(tmp)

    def test_rejects_unsupported_format(self):
        with tempfile.NamedTemporaryFile(suffix=".flac", delete=False) as f:
            tmp = f.name
        try:
            with self.assertRaises(SystemExit):
                validate_input(tmp)
        finally:
            os.unlink(tmp)

    def test_rejects_missing_file(self):
        with self.assertRaises(SystemExit):
            validate_input("no_existe.wav")


if __name__ == "__main__":
    unittest.main()
