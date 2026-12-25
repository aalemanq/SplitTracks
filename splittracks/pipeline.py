"""Transactional stem export and model-independent engine contract."""
from __future__ import annotations

from collections.abc import Callable, Mapping
import json
from pathlib import Path
import tempfile
import time
from typing import Protocol

import numpy as np

from .media import SAMPLE_RATE, CHANNELS, decode_audio, inspect_audio, write_float_wav
from .models import BASELINE


class SeparationEngine(Protocol):
    name: str
    device: str

    def separate(self, frames: np.ndarray, sample_rate: int) -> Mapping[str, np.ndarray]: ...


def run_separation(
    source: str | Path,
    output: Path,
    engine: SeparationEngine,
    progress: Callable[[str], None] = lambda _: None,
) -> dict:
    output = Path(output).expanduser().absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if not output.parent.is_dir():
        raise FileNotFoundError("The output parent directory must already exist")
    started = time.perf_counter()
    progress("preparing")
    with tempfile.TemporaryDirectory(prefix=".splittracks-", dir=output.parent) as tmp:
        workspace = Path(tmp)
        stage = workspace / "result"
        stage.mkdir()
        frames = decode_audio(source, workspace / "mix.f32")
        progress("separating")
        start_inference = time.perf_counter()
        stems = engine.separate(frames, SAMPLE_RATE)
        inference = time.perf_counter() - start_inference
        if set(stems) != set(BASELINE.stems):
            raise ValueError("The model did not return the exact expected four stems")
        # Validate the entire stem set before publishing or writing exports.
        for name in BASELINE.stems:
            data = stems[name]
            if not isinstance(data, np.ndarray) or data.shape != frames.shape or data.dtype != np.float32:
                raise ValueError(f"Stem {name} has the wrong channel or frame count")
            if not np.isfinite(data).all():
                raise ValueError(f"Stem {name} contains non-finite samples")
        progress("exporting")
        peaks = {}
        for name in BASELINE.stems:
            data = stems[name]
            write_float_wav(data, stage / f"{name}.wav")
            info = inspect_audio(stage / f"{name}.wav")
            if info.channels != CHANNELS or info.sample_rate != SAMPLE_RATE or abs(info.duration * SAMPLE_RATE - len(frames)) > 1:
                raise ValueError(f"Export verification failed for {name}")
            peaks[name] = float(np.max(np.abs(data)))
        result = {
            "engine": engine.name,
            "device": engine.device,
            "checkpoint_sha256": getattr(engine, "checkpoint_sha256", None),
            "model_config_sha256": getattr(engine, "config_sha256", None),
            "sample_rate": SAMPLE_RATE,
            "channels": CHANNELS,
            "frames": len(frames),
            "stems": list(BASELINE.stems),
            "peaks": peaks,
            "engine_seconds_including_first_load": round(inference, 4),
            "real_time_factor_including_first_load": round(inference / (len(frames) / SAMPLE_RATE), 4),
            "elapsed_seconds": round(time.perf_counter() - started, 4),
        }
        (stage / "manifest.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        progress("validating")
        stage.rename(output)
    progress("complete")
    return result
