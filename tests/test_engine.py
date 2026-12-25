import json
import hashlib
import io
from dataclasses import replace
from types import SimpleNamespace
import shutil
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np

from splittracks.media import decode_audio, inspect_audio, SAMPLE_RATE
from splittracks.models import BASELINE, prepare_model, verify_model_files
from splittracks.pipeline import run_separation


class FakeEngine:
    name = "test-fixture"
    device = "cpu"

    def separate(self, frames, sample_rate):
        assert sample_rate == SAMPLE_RATE
        # A non-musical impulse fixture, not a separation claim.
        return {
            "vocals": frames.copy(),
            "drums": np.zeros_like(frames),
            "bass": np.zeros_like(frames),
            "other": np.zeros_like(frames),
        }


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is missing")
class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "fixture.wav"
        data = np.zeros((4410, 2), dtype="<i2")
        data[100, :] = 16000
        with wave.open(str(self.source), "wb") as stream:
            stream.setnchannels(2)
            stream.setsampwidth(2)
            stream.setframerate(44100)
            stream.writeframes(data.tobytes())

    def tearDown(self):
        self.temp.cleanup()

    def test_local_decode_and_atomic_aligned_exports(self):
        original = self.source.read_bytes()
        meta = inspect_audio(self.source)
        self.assertAlmostEqual(meta.duration, 0.1, places=2)
        frames = decode_audio(self.source, self.root / "decode.f32")
        self.assertEqual(frames.shape, (4410, 2))
        self.assertEqual(int(np.argmax(np.abs(frames[:, 0]))), 100)
        stages = []
        output = self.root / "result"
        result = run_separation(self.source, output, FakeEngine(), progress=stages.append)
        self.assertEqual(stages, ["preparing", "separating", "exporting", "validating", "complete"])
        self.assertEqual(set(result["stems"]), set(BASELINE.stems))
        self.assertEqual(result["device"], "cpu")
        self.assertEqual(result["frames"], 4410)
        self.assertEqual(json.loads((output / "manifest.json").read_text()), result)
        for stem in BASELINE.stems:
            self.assertTrue((output / f"{stem}.wav").is_file())
            actual = decode_audio(output / f"{stem}.wav", self.root / f"{stem}.f32")
            self.assertEqual(actual.shape, (4410, 2))
            if stem == "vocals":
                np.testing.assert_array_equal(actual, frames)
            else:
                self.assertFalse(actual.any())
        self.assertEqual(self.source.read_bytes(), original)

    def test_existing_output_cannot_be_overwritten(self):
        output = self.root / "result"
        output.mkdir()
        (output / "keep.txt").write_text("keep")
        with self.assertRaises(FileExistsError):
            run_separation(self.source, output, FakeEngine())
        self.assertEqual((output / "keep.txt").read_text(), "keep")

    def test_invalid_engine_result_never_publishes_partial_stems(self):
        class BrokenEngine(FakeEngine):
            def separate(self, frames, sample_rate):
                stems = super().separate(frames, sample_rate)
                stems["drums"] = stems["drums"][:-1]
                return stems
        output = self.root / "partial"
        with self.assertRaises(ValueError):
            run_separation(self.source, output, BrokenEngine())
        self.assertFalse(output.exists())

    def test_nonfinite_and_missing_stems_rejected(self):
        class BrokenEngine(FakeEngine):
            def separate(self, frames, rate):
                stems = super().separate(frames, rate)
                stems["vocals"][0, 0] = np.nan
                return stems
        with self.assertRaises(ValueError):
            run_separation(self.source, self.root / "nan", BrokenEngine())
        class MissingEngine(FakeEngine):
            def separate(self, frames, rate):
                return {"vocals": frames}
        with self.assertRaises(ValueError):
            run_separation(self.source, self.root / "missing", MissingEngine())
        self.assertFalse((self.root / "nan").exists())
        self.assertFalse((self.root / "missing").exists())

    def test_cancel_or_engine_failure_removes_stage(self):
        class CancelledEngine(FakeEngine):
            def separate(self, frames, rate):
                raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            run_separation(self.source, self.root / "cancelled", CancelledEngine())
        self.assertFalse((self.root / "cancelled").exists())
        self.assertFalse(list(self.root.glob(".splittracks-*")))

    def test_url_and_invalid_media_are_rejected(self):
        with self.assertRaises((ValueError, FileNotFoundError)):
            inspect_audio("https://example.test/recording.wav")
        bad = self.root / "broken.wav"
        bad.write_text("not audio")
        with self.assertRaises(ValueError):
            inspect_audio(bad)


class ModelTests(unittest.TestCase):
    def test_missing_or_unverified_weights_fail_before_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                verify_model_files(cache)
            (cache / BASELINE.config_filename).write_bytes(BASELINE.config_bytes)
            (cache / BASELINE.weight_filename).write_bytes(b"bad")
            with self.assertRaises(ValueError):
                verify_model_files(cache)

    def test_explicit_download_publishes_only_verified_model_bytes(self):
        payload=b"synthetic-checkpoint-placeholder"
        spec=replace(BASELINE, weight_sha256=hashlib.sha256(payload).hexdigest())
        with tempfile.TemporaryDirectory() as tmp:
            cache=Path(tmp)
            fake=SimpleNamespace(open=lambda url, timeout: io.BytesIO(payload))
            with patch("splittracks.models.BASELINE", spec), patch("splittracks.models.build_opener", return_value=fake):
                prepare_model(cache)
                verify_model_files(cache)
            self.assertEqual((cache / spec.weight_filename).read_bytes(), payload)
            self.assertFalse(list(cache.glob(".download-*")))

    def test_failed_checksum_leaves_no_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache=Path(tmp)
            fake=SimpleNamespace(open=lambda url, timeout: io.BytesIO(b"wrong"))
            with patch("splittracks.models.build_opener", return_value=fake):
                with self.assertRaises(ValueError):
                    prepare_model(cache)
            self.assertFalse((cache / BASELINE.weight_filename).exists())
            self.assertFalse(list(cache.glob(".download-*")))


if __name__ == "__main__":
    unittest.main()
