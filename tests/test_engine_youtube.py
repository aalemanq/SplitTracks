import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import engine as engine_module
from engine import AudioEngineError, SeparationEngine


YOUTUBE_URL = "https://www.youtube.com/watch?v=Mh1hKt5kQ_4"


class YoutubeDownloadTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_dir = Path(tempfile.mkdtemp(prefix="split-tracks-test-"))
        self.addCleanup(shutil.rmtree, self.temporary_dir, True)

    def test_download_uses_the_real_ffmpeg_location(self) -> None:
        ytdlp = Path("C:/tools/yt-dlp/yt-dlp.exe")
        ffmpeg = Path("C:/tools/ffmpeg/bin/ffmpeg.exe")
        process = MagicMock()
        process.stdout = MagicMock()
        process.wait.return_value = 0
        captured_command = []

        def launch(command, **_kwargs):
            captured_command.extend(command)
            output_template = Path(command[command.index("--output") + 1])
            (output_template.parent / "download.wav").write_bytes(b"RIFF")
            return process

        metadata = "STEMFORGE_META:The Beatles\tNA\tThe Beatles - Topic\tHer Majesty (Remastered 2009)\n"
        with (
            patch.object(SeparationEngine, "_find_ytdlp", return_value=ytdlp),
            patch("engine._find_bin", return_value=str(ffmpeg)),
            patch("engine.shutil.which", return_value=str(ffmpeg)),
            patch("engine.tempfile.mkdtemp", return_value=str(self.temporary_dir)),
            patch("engine.subprocess.Popen", side_effect=launch),
            patch("engine._read_process_lines", return_value=iter((metadata,))),
        ):
            result = SeparationEngine().download_youtube(YOUTUBE_URL)

        location_index = captured_command.index("--ffmpeg-location") + 1
        self.assertEqual(captured_command[location_index], str(ffmpeg.parent))
        self.assertNotEqual(captured_command[location_index], str(ytdlp.parent))
        self.assertIn("--ignore-config", captured_command)
        self.assertEqual(captured_command[-1], YOUTUBE_URL)
        self.assertEqual(result.artist, "The Beatles")
        self.assertEqual(result.title, "Her Majesty (Remastered 2009)")
        self.assertEqual(result.path.name, "download.wav")

    def test_ffmpeg_failure_has_an_actionable_error(self) -> None:
        message = SeparationEngine._youtube_error(
            ["ERROR: Postprocessing: ffprobe and ffmpeg not found. Please install or provide the path"]
        )

        self.assertIn("FFmpeg", message)
        self.assertIn("bin", message)

    def test_process_start_failure_cleans_temporary_files(self) -> None:
        ytdlp = Path("C:/tools/yt-dlp/yt-dlp.exe")
        with (
            patch.object(SeparationEngine, "_find_ytdlp", return_value=ytdlp),
            patch("engine._find_bin", return_value="ffmpeg"),
            patch("engine.shutil.which", return_value=None),
            patch("engine.tempfile.mkdtemp", return_value=str(self.temporary_dir)),
            patch("engine.subprocess.Popen", side_effect=OSError("cannot execute")),
        ):
            with self.assertRaisesRegex(AudioEngineError, "yt-dlp"):
                SeparationEngine().download_youtube(YOUTUBE_URL)

        self.assertFalse(self.temporary_dir.exists())

    def test_separator_prefers_the_running_python_when_demucs_is_available(self) -> None:
        running_python = self.temporary_dir / "venv" / "python.exe"
        system_python = Path("C:/Python/python3.exe")

        def check(command, **_kwargs):
            return subprocess.CompletedProcess(
                command,
                0 if command[0] == str(running_python) else 1,
                "",
                "",
            )

        with (
            patch.object(engine_module.sys, "executable", str(running_python)),
            patch("engine.shutil.which", return_value=str(system_python)),
            patch("engine.subprocess.run", side_effect=check) as run,
        ):
            result = SeparationEngine._find_separator_python()

        self.assertEqual(result, running_python)
        self.assertEqual(run.call_args_list[-1].args[0][0], str(running_python))


if __name__ == "__main__":
    unittest.main()
