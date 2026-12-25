from __future__ import annotations

import subprocess
import unittest
from unittest.mock import patch

from tools import check_environment as probe


class ProbeTest(unittest.TestCase):
    @patch.object(probe.shutil, "which", return_value=None)
    def test_missing_utilities(self, _which):
        self.assertIsNone(probe.first_line("ffmpeg", "-version"))
        self.assertEqual(probe.nvidia_cards(), [])

    @patch.object(probe.subprocess, "run")
    @patch.object(probe.shutil, "which", return_value="nvidia-smi")
    def test_nvidia_query_parses_multiple_cards(self, _which, run):
        run.return_value = subprocess.CompletedProcess(
            [], 0, stdout="Example GPU, 12288 MiB, 999.0\nMalformed\nOther GPU, 4096 MiB, 999.0\n"
        )
        self.assertEqual(probe.nvidia_cards()[0]["memory"], "12288 MiB")
        self.assertEqual(len(probe.nvidia_cards()), 2)
        self.assertFalse(run.call_args.kwargs.get("shell", False))

    @patch.object(probe.subprocess, "run", side_effect=subprocess.TimeoutExpired("ffmpeg", 5))
    @patch.object(probe.shutil, "which", return_value="ffmpeg")
    def test_timeout_returns_unavailable(self, _which, _run):
        self.assertIsNone(probe.first_line("ffmpeg", "-version"))

    @patch.object(probe.importlib.util, "find_spec", return_value=object())
    def test_torch_is_not_imported_by_default(self, _find):
        self.assertEqual(probe.torch_diagnostics(False), {"installed": True, "tested": False})

    @patch.object(probe.importlib.util, "find_spec", return_value=None)
    def test_no_torch_without_installation(self, _find):
        self.assertEqual(probe.torch_diagnostics(True), {"installed": False, "tested": False})


if __name__ == "__main__":
    unittest.main()
