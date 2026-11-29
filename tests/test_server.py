import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ["STEMSEP_TOKEN"] = "test-token"

import server  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(server.app)
HEADERS = {"X-Token": server.SESSION_TOKEN}


class TestApi(unittest.TestCase):
    def test_health(self):
        res = client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["ok"])

    def test_config_requires_token(self):
        self.assertEqual(client.get("/api/config").status_code, 401)
        res = client.get("/api/config", headers=HEADERS)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIn("presets", body)
        self.assertIn("last_output_dir", body)

    def test_index_injects_token(self):
        res = client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(server.SESSION_TOKEN, res.text)

    def test_probe_wav(self):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tmp = f.name
        sf.write(tmp, np.zeros((4410, 2), dtype="float32"), 44100)
        try:
            res = client.get("/api/probe", params={"path": tmp}, headers=HEADERS)
            self.assertEqual(res.status_code, 200)
            self.assertAlmostEqual(res.json()["duration_s"], 0.1, places=2)
        finally:
            os.unlink(tmp)

    def test_job_invalid_path(self):
        res = client.post(
            "/api/jobs",
            headers=HEADERS,
            json={
                "input_path": "no_existe.wav",
                "output_dir": tempfile.gettempdir(),
                "mode": "guitar",
                "options": {},
            },
        )
        self.assertEqual(res.status_code, 400)

    def test_file_name_traversal_rejected(self):
        res = client.get(
            "/api/jobs/xxx/file/..%2Fsecret.wav", headers=HEADERS
        )
        self.assertIn(res.status_code, (400, 404))


if __name__ == "__main__":
    unittest.main()
