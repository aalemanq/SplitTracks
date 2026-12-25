"""Local command-line entry point for the initial engine milestone."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .media import inspect_audio
from .models import BASELINE, prepare_model, verify_model_files
from .pipeline import run_separation


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="command", required=True)
    inspect = subs.add_parser("inspect", help="Probe a supplied local audio/video file")
    inspect.add_argument("input", type=Path)
    prepare = subs.add_parser("prepare-model", help="Explicitly acquire and verify official HTDemucs weights (not music)")
    prepare.add_argument("--model-cache", type=Path, required=True)
    verify = subs.add_parser("verify-model", help="Check all required local model files without network access")
    verify.add_argument("--model-cache", type=Path, required=True)
    separate = subs.add_parser("separate", help="Separate a supplied local file into aligned four-stem WAV")
    separate.add_argument("input", type=Path)
    separate.add_argument("--output", type=Path, required=True, help="New output directory; its parent must exist")
    separate.add_argument("--model-cache", type=Path, required=True)
    separate.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    return cli


def main(args: list[str] | None = None) -> int:
    options = parser().parse_args(args)
    try:
        if options.command == "inspect":
            print(json.dumps(asdict(inspect_audio(options.input)), indent=2))
        elif options.command == "prepare-model":
            print("Preparing the official model weights (no media download)...", file=sys.stderr)
            prepare_model(options.model_cache)
            print(json.dumps({"model": BASELINE.id, "verified": True}))
        elif options.command == "verify-model":
            verify_model_files(options.model_cache)
            print(json.dumps({"model": BASELINE.id, "verified": True}))
        else:
            from .audio_separator_adapter import AudioSeparatorEngine
            engine = AudioSeparatorEngine(options.model_cache, options.device)
            result = run_separation(
                options.input, options.output, engine,
                progress=lambda stage: print(stage, file=sys.stderr, flush=True),
            )
            print(json.dumps(result, indent=2))
        return 0
    except KeyboardInterrupt:
        print("Cancelled; no complete result was published.", file=sys.stderr)
        return 130
    except Exception as exc:
        # Default console output is one local diagnostic, not a traceback.
        print(f"SplitTracks: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
