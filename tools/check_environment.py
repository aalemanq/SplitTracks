"""Read-only platform, media-tool and optional local ML runtime diagnostics."""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from typing import Any


def first_line(executable: str, *args: str) -> str | None:
    if shutil.which(executable) is None:
        return None
    try:
        proc = subprocess.run(
            [executable, *args], capture_output=True, text=True, timeout=5, check=False
        )
        return proc.stdout.splitlines()[0] if proc.returncode == 0 and proc.stdout else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def nvidia_cards() -> list[dict[str, str]]:
    if shutil.which("nvidia-smi") is None:
        return []
    try:
        proc = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader",
            ],
            capture_output=True, text=True, timeout=5, check=False,
        )
        if proc.returncode != 0:
            return []
    except (OSError, subprocess.TimeoutExpired):
        return []
    cards = []
    for line in proc.stdout.splitlines():
        fields = [part.strip() for part in line.split(",")]
        if len(fields) == 3:
            cards.append(dict(zip(("name", "memory", "driver"), fields)))
    return cards


def torch_diagnostics(smoke: bool) -> dict[str, Any]:
    installed = importlib.util.find_spec("torch") is not None
    result: dict[str, Any] = {"installed": installed, "tested": False}
    if not installed or not smoke:
        return result
    try:
        import torch
        cuda = bool(torch.cuda.is_available())
        mps_api = getattr(torch.backends, "mps", None)
        mps = bool(mps_api and mps_api.is_available())
        result.update(
            torch_version=str(torch.__version__),
            cuda_runtime=getattr(torch.version, "cuda", None),
            cuda_available=cuda,
            mps_available=mps,
        )
        # Exercise only a tiny numerical operation, not a model or music.
        devices = ["cpu"] + (["cuda"] if cuda else []) + (["mps"] if mps else [])
        results: dict[str, Any] = {}
        for device in devices:
            try:
                value = torch.tensor([1.0, 2.0], device=device).sum().cpu().item()
                results[device] = {"passed": value == 3.0}
            except Exception as exc:
                results[device] = {"passed": False, "error_type": type(exc).__name__}
        result.update(tested=True, smoke=results)
        if cuda:
            result["cuda_capability"] = list(torch.cuda.get_device_capability())
    except Exception as exc:
        result["error_type"] = type(exc).__name__
    return result


def report(smoke: bool = False) -> dict[str, Any]:
    return {
        "os": platform.system(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "ffmpeg": first_line("ffmpeg", "-version"),
        "ffprobe": first_line("ffprobe", "-version"),
        "nvidia": nvidia_cards(),
        "torch": torch_diagnostics(smoke),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--torch", action="store_true", help="Run tiny Torch numeric smoke test if installed")
    args = parser.parse_args()
    print(json.dumps(report(args.torch), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
