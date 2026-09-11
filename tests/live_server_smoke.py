"""Opt-in end-to-end smoke test for the real FastAPI YouTube workflow."""

import json
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import server
from engine import STEM_ORDER


YOUTUBE_URL = "https://www.youtube.com/watch?v=Mh1hKt5kQ_4"


class LiveServerSmokeTest(unittest.TestCase):
    def test_youtube_job_playback_files_pitch_and_exports(self) -> None:
        jobs_dir = Path(tempfile.mkdtemp(prefix="split-tracks-api-live-test-"))
        self.addCleanup(shutil.rmtree, jobs_dir, True)

        with (
            patch.object(server, "JOBS_DIR", jobs_dir),
            patch.object(server.cifra, "search", return_value=[]),
            TestClient(server.app) as client,
        ):
            self.assertEqual(client.get("/health").status_code, 200)
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.get("/static/js/app.js").status_code, 200)

            created = client.post(
                "/api/jobs",
                data={"url": YOUTUBE_URL, "stems": json.dumps(STEM_ORDER)},
            )
            self.assertEqual(created.status_code, 200, created.text)
            job_id = created.json()["id"]
            self.addCleanup(self._forget_job, job_id)

            deadline = time.monotonic() + 300
            while time.monotonic() < deadline:
                response = client.get(f"/api/jobs/{job_id}")
                self.assertEqual(response.status_code, 200, response.text)
                job = response.json()
                if job["status"] == "done":
                    break
                if job["status"] == "error":
                    self.fail(job["phase"])
                time.sleep(0.25)
            else:
                self.fail("El job de YouTube no terminó en cinco minutos")

            self.assertEqual(len(job["stems"]), len(STEM_ORDER))
            self.assertEqual(job["channels"], 2)
            self.assertIn("Her Majesty", job["title"])
            for stem in job["stems"]:
                audio = client.get(f"/api/jobs/{job_id}/stems/{stem['file']}")
                self.assertEqual(audio.status_code, 200, stem["name"])
                self.assertEqual(audio.content[:4], b"RIFF", stem["name"])

            pitch = client.post(f"/api/jobs/{job_id}/pitch", json={"semitones": 2})
            self.assertEqual(pitch.status_code, 200, pitch.text)
            self.assertEqual(pitch.json()["semitones"], 2)

            stems_export = client.post(
                f"/api/jobs/{job_id}/export/stems",
                json={"stems": job["stems"]},
            )
            self.assertEqual(stems_export.status_code, 200, stems_export.text)
            self.assertEqual(len(stems_export.json()["files"]), len(STEM_ORDER))

            mix = client.post(
                f"/api/jobs/{job_id}/export/mix",
                json={"stems": job["stems"]},
            )
            self.assertEqual(mix.status_code, 200, mix.text)
            self.assertEqual(mix.headers["content-type"], "audio/mpeg")
            self.assertGreater(len(mix.content), 1024)

    @staticmethod
    def _forget_job(job_id: str) -> None:
        with server._job_lock:
            server._jobs.pop(job_id, None)
            server._cancel_events.pop(job_id, None)


if __name__ == "__main__":
    unittest.main()
