import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import server
from engine import (
    AudioEngineError,
    AudioInfo,
    SeparationCancelled,
    SeparationResult,
    StemFile,
    YoutubeDownloadResult,
)


class YoutubeJobTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="split-tracks-server-test-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.jobs_dir = self.root / "jobs"
        self.jobs_dir.mkdir()
        self.job_id = "youtube1"
        self.job_dir = self.jobs_dir / f"Split Tracks - {self.job_id}"
        self.job_dir.mkdir()
        self.cancel = threading.Event()
        with server._job_lock:
            server._jobs[self.job_id] = {
                "id": self.job_id,
                "status": "uploading",
                "progress": 0,
                "phase": "Recibiendo...",
                "stems": [],
                "pitch": 0,
            }
            server._cancel_events[self.job_id] = self.cancel
        self.addCleanup(self._clear_job)

        self.youtube_dir = self.root / "youtube-download"
        self.youtube_dir.mkdir()
        self.audio_path = self.youtube_dir / "audio.wav"
        self.audio_path.write_bytes(b"RIFF")
        self.download = YoutubeDownloadResult(
            self.audio_path,
            self.youtube_dir,
            "Her Majesty (Remastered 2009)",
            "The Beatles",
        )
        self.info = AudioInfo(
            self.audio_path,
            self.audio_path.name,
            "WAV",
            26.0,
            48000,
            2,
            "stereo",
        )

    def _clear_job(self) -> None:
        with server._job_lock:
            server._jobs.pop(self.job_id, None)
            server._cancel_events.pop(self.job_id, None)

    def test_successful_job_removes_youtube_temporary_audio(self) -> None:
        output_dir = self.job_dir / "Split Tracks - Her Majesty"
        output_dir.mkdir()
        stem_path = output_dir / "Voces.wav"
        stem_path.write_bytes(b"RIFF")
        separation = SeparationResult(
            output_dir,
            (StemFile("Voces", stem_path, "#fff", "vocal"),),
            output_dir / "INFORME.md",
        )

        with (
            patch.object(server, "JOBS_DIR", self.jobs_dir),
            patch.object(server.engine, "download_youtube", return_value=self.download),
            patch.object(server.engine, "probe", return_value=self.info),
            patch.object(server.engine, "separate", return_value=separation),
            patch.object(server, "analyze_audio", return_value=None),
            patch.object(server.cifra, "search", return_value=[]),
        ):
            server._process_job(
                self.job_id,
                None,
                "https://www.youtube.com/watch?v=Mh1hKt5kQ_4",
                "",
                "",
                ["vocals"],
                self.cancel,
                self.job_dir,
            )

        self.assertFalse(self.youtube_dir.exists())
        self.assertEqual(server._jobs[self.job_id]["status"], "done")

    def test_failed_job_removes_youtube_temporary_audio(self) -> None:
        with (
            patch.object(server, "JOBS_DIR", self.jobs_dir),
            patch.object(server.engine, "download_youtube", return_value=self.download),
            patch.object(server.engine, "probe", return_value=self.info),
            patch.object(server.engine, "separate", side_effect=AudioEngineError("Demucs falló")),
            patch.object(server, "analyze_audio", return_value=None),
        ):
            server._process_job(
                self.job_id,
                None,
                "https://www.youtube.com/watch?v=Mh1hKt5kQ_4",
                "",
                "",
                ["vocals"],
                self.cancel,
                self.job_dir,
            )

        self.assertFalse(self.youtube_dir.exists())
        self.assertEqual(server._jobs[self.job_id]["status"], "error")

    def test_cancelled_job_keeps_a_terminal_status(self) -> None:
        with (
            patch.object(server, "JOBS_DIR", self.jobs_dir),
            patch.object(
                server.engine,
                "download_youtube",
                side_effect=SeparationCancelled("Descarga cancelada"),
            ),
        ):
            server._process_job(
                self.job_id,
                None,
                "https://www.youtube.com/watch?v=Mh1hKt5kQ_4",
                "",
                "",
                ["vocals"],
                self.cancel,
                self.job_dir,
            )

        self.assertFalse(self.job_dir.exists())
        self.assertEqual(server._jobs[self.job_id]["status"], "cancelled")
        self.assertNotIn(self.job_id, server._cancel_events)


if __name__ == "__main__":
    unittest.main()
