"""Pinned Audio Separator v0.49.2 adapter, using only verified local model assets."""
from __future__ import annotations

import importlib.metadata
import os
from pathlib import Path
from typing import Any

import numpy as np

from .media import SAMPLE_RATE
from .models import BASELINE, verify_model_files

PACKAGE_VERSION = "0.49.2"


def local_separator_class(base: type, torch: Any, cache: Path, requested: str) -> type:
    """Constrain the pinned upstream integration to one local model.

    Upstream's model resolution consults a mutable remote catalog even when a
    model is cached. Override that narrow method to use the exact checked files.
    The adapter is pinned because these two library hooks are version-sensitive.
    """

    class LocalSeparator(base):
        def download_model_files(self, filename: str):
            if filename != BASELINE.config_filename:
                raise ValueError("This first adapter accepts only the official four-stem baseline")
            verify_model_files(cache)
            config = str(cache / BASELINE.config_filename)
            return filename, "Demucs", "Official HTDemucs v4", config, config

        def setup_torch_device(self, system_info):
            if requested == "cpu":
                self.torch_device_cpu = torch.device("cpu")
                self.torch_device = self.torch_device_cpu
                self.onnx_execution_provider = ["CPUExecutionProvider"]
                return
            super().setup_torch_device(system_info)
            if self.torch_device.type != requested:
                raise RuntimeError(f"Requested {requested}, but the runtime selected {self.torch_device.type}; no silent fallback")

    return LocalSeparator


class AudioSeparatorEngine:
    name = f"audio-separator/{PACKAGE_VERSION}:{BASELINE.id}"
    checkpoint_sha256 = BASELINE.weight_sha256
    config_sha256 = BASELINE.config_sha256

    def __init__(self, cache: Path, device: str = "cuda"):
        if device not in {"cuda", "cpu"}:
            raise ValueError("First Windows milestone supports explicit CUDA or CPU")
        self.cache = Path(cache).resolve()
        self.device = device
        self._separator = None

    def _load(self):
        verify_model_files(self.cache)
        conflicting_cache = os.environ.get("AUDIO_SEPARATOR_MODEL_DIR")
        if conflicting_cache and Path(conflicting_cache).resolve() != self.cache:
            raise RuntimeError("AUDIO_SEPARATOR_MODEL_DIR conflicts with the requested verified cache")
        try:
            actual_version = importlib.metadata.version("audio-separator")
        except importlib.metadata.PackageNotFoundError as exc:
            raise RuntimeError("Install the pinned Audio Separator adapter in the project virtual environment") from exc
        if actual_version != PACKAGE_VERSION:
            raise RuntimeError(f"Expected audio-separator {PACKAGE_VERSION}; got {actual_version}")
        import torch
        if self.device == "cuda":
            if not torch.cuda.is_available():
                raise RuntimeError("CUDA is unavailable; run the hardware diagnostic instead of silently using CPU")
            # Detection alone is not proof of kernel compatibility on Blackwell.
            check = torch.tensor([1.0, 2.0], device="cuda").sum().cpu().item()
            if check != 3.0:
                raise RuntimeError("CUDA numerical smoke test failed")
        from audio_separator.separator import Separator
        LocalSeparator = local_separator_class(Separator, torch, self.cache, self.device)
        instance = LocalSeparator(
            model_file_dir=str(self.cache),
            output_dir=str(self.cache),
            sample_rate=SAMPLE_RATE,
            normalization_threshold=1.0,
            amplification_threshold=0.0,
            use_autocast=False,
            use_native_fp16=False,
            use_torch_compile=False,
            demucs_params={
                "segment_size": "Default",
                "shifts": 0,
                "overlap": 0.25,
                "segments_enabled": True,
            },
        )
        instance.load_model(BASELINE.config_filename)
        if instance.torch_device.type != self.device:
            raise RuntimeError("The engine did not use the requested device")
        self._separator = instance

    def separate(self, frames: np.ndarray, sample_rate: int) -> dict[str, np.ndarray]:
        if sample_rate != SAMPLE_RATE:
            raise ValueError("The engine expects the canonical sample rate")
        if self._separator is None:
            self._load()
        # The pinned NumPy path avoids writing library-controlled output files.
        result = self._separator.separate_numpy(frames, sample_rate)
        normalized = {}
        for label, stem in result.items():
            name = label.casefold()
            if name in normalized:
                raise ValueError("Duplicate stem labels")
            normalized[name] = stem
        return normalized
