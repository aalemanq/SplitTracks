from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from splittracks.audio_separator_adapter import AudioSeparatorEngine, local_separator_class
from splittracks.models import BASELINE


class FakeBase:
    def setup_torch_device(self, system_info):
        self.torch_device = SimpleNamespace(type="cpu")


class AdapterTests(unittest.TestCase):
    def test_pinned_local_resolver_does_not_consult_remote_catalog(self):
        cls = local_separator_class(FakeBase, None, Path("cache"), "cuda")
        instance = cls()
        with patch("splittracks.audio_separator_adapter.verify_model_files") as verify:
            filename, kind, _, model, conf = instance.download_model_files(BASELINE.config_filename)
            verify.assert_called_once_with(Path("cache"))
            self.assertEqual((filename, kind), (BASELINE.config_filename, "Demucs"))
            self.assertEqual(model, conf)
            with self.assertRaises(ValueError):
                instance.download_model_files("unverified-model.ckpt")

    def test_cuda_request_never_falls_back_silently(self):
        cls = local_separator_class(FakeBase, None, Path("cache"), "cuda")
        with self.assertRaises(RuntimeError):
            cls().setup_torch_device(None)

    def test_cpu_is_explicit(self):
        torch = SimpleNamespace(device=lambda name: SimpleNamespace(type=name))
        cls = local_separator_class(FakeBase, torch, Path("cache"), "cpu")
        instance = cls()
        instance.setup_torch_device(None)
        self.assertEqual(instance.torch_device.type, "cpu")
        self.assertEqual(instance.onnx_execution_provider, ["CPUExecutionProvider"])

    def test_returns_canonical_stem_names_and_rejects_duplicate_labels(self):
        engine = AudioSeparatorEngine(Path("unused"), "cpu")
        frames = np.zeros((10, 2), dtype=np.float32)
        engine._separator = SimpleNamespace(separate_numpy=lambda _, __: {"Vocals": frames})
        self.assertEqual(set(engine.separate(frames, 44100)), {"vocals"})
        engine._separator = SimpleNamespace(separate_numpy=lambda _, __: {"Vocals": frames, "vocals": frames})
        with self.assertRaises(ValueError):
            engine.separate(frames, 44100)


if __name__ == "__main__":
    unittest.main()
