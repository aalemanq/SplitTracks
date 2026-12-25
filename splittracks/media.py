"""Bounded local audio I/O. Only user-supplied files, never network streams."""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import shutil
import subprocess

import numpy as np

SAMPLE_RATE = 44100
CHANNELS = 2
MAX_SECONDS = 600
MAX_FILE_BYTES = 1_000_000_000
# Explicit demuxer rather than ffmpeg's general playlist/URL detection.
DEMUXERS = {".wav": "wav", ".flac": "flac", ".mp3": "mp3", ".m4a": "mov", ".mp4": "mov"}


@dataclass(frozen=True)
class AudioInfo:
    duration: float
    sample_rate: int
    channels: int


def local_input(source: str | Path) -> tuple[Path, str]:
    if "://" in str(source):
        raise ValueError("A local media file is required, not a URL")
    path = Path(source).expanduser()
    if path.is_symlink():
        raise ValueError("Choose the original file, not a symbolic link")
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError("Input must be an ordinary local media file")
    demuxer = DEMUXERS.get(path.suffix.lower())
    if not demuxer:
        raise ValueError("Supported extensions: WAV, FLAC, MP3, M4A, MP4")
    size = path.stat().st_size
    if not 0 < size <= MAX_FILE_BYTES:
        raise ValueError("Input exceeds the size limit or is empty")
    return path, demuxer


def media_tool(name: str) -> str:
    executable = shutil.which(name)
    if not executable:
        raise RuntimeError(f"{name} is required; see the Windows setup checklist")
    return executable


def inspect_audio(source: str | Path) -> AudioInfo:
    path, demuxer = local_input(source)
    result = subprocess.run(
        [
            media_tool("ffprobe"), "-v", "error", "-protocol_whitelist", "file,pipe",
            "-f", demuxer, "-select_streams", "a:0", "-show_entries",
            "stream=sample_rate,channels:format=duration", "-of", "json", str(path),
        ],
        capture_output=True, timeout=30, check=False,
    )
    if result.returncode != 0:
        raise ValueError("FFprobe could not open this local audio/video file")
    try:
        info = json.loads(result.stdout)
        stream = info["streams"][0]
        duration = float(info["format"]["duration"])
        rate = int(stream["sample_rate"])
        channels = int(stream["channels"])
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise ValueError("Input has no valid audio stream or duration") from exc
    if not math.isfinite(duration) or not 0 < duration <= MAX_SECONDS:
        raise ValueError(f"Audio must be between zero and {MAX_SECONDS} seconds for this first build")
    if min(rate, channels) < 1:
        raise ValueError("Invalid input channel count or sample rate")
    return AudioInfo(duration, rate, channels)


def decode_audio(source: str | Path, raw_path: Path) -> np.ndarray:
    path, demuxer = local_input(source)
    inspect_audio(path)
    if raw_path.exists():
        raise FileExistsError(raw_path)
    result = subprocess.run(
        [
            media_tool("ffmpeg"), "-v", "error", "-nostdin", "-n",
            "-protocol_whitelist", "file,pipe", "-f", demuxer, "-i", str(path),
            "-map", "0:a:0", "-vn", "-t", str(MAX_SECONDS + 1),
            "-ar", str(SAMPLE_RATE), "-ac", str(CHANNELS),
            "-c:a", "pcm_f32le", "-f", "f32le", str(raw_path),
        ],
        capture_output=True, timeout=120, check=False,
    )
    if result.returncode != 0 or not raw_path.is_file():
        raise ValueError("FFmpeg could not decode the supplied media")
    byte_count = raw_path.stat().st_size
    if not 0 < byte_count <= MAX_SECONDS * SAMPLE_RATE * CHANNELS * 4 or byte_count % (4 * CHANNELS):
        raise ValueError("Decoded audio exceeds the limit or has invalid sample alignment")
    frames = np.fromfile(raw_path, dtype="<f4").reshape(-1, CHANNELS)
    if not np.isfinite(frames).all():
        raise ValueError("Decoded audio contains non-finite samples")
    return frames


def write_float_wav(frames: np.ndarray, destination: Path) -> None:
    if destination.exists():
        raise FileExistsError(destination)
    result = subprocess.run(
        [
            media_tool("ffmpeg"), "-v", "error", "-nostdin", "-n",
            "-f", "f32le", "-ar", str(SAMPLE_RATE), "-ac", str(CHANNELS),
            "-i", "pipe:0", "-c:a", "pcm_f32le", "-f", "wav", str(destination),
        ],
        input=np.ascontiguousarray(frames, dtype="<f4").tobytes(),
        capture_output=True, timeout=120, check=False,
    )
    if result.returncode or not destination.is_file():
        raise RuntimeError("Lossless WAV export failed")
