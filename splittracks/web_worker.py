"""Process-isolated worker with cooperative cancellation and lossless exports."""
from pathlib import Path
import sys
import zipfile
from .audio_separator_adapter import AudioSeparatorEngine
from .pipeline import run_separation
from .models import BASELINE

def main() -> int:
    source, job, model = map(Path, sys.argv[1:])
    def progress(stage: str):
        if (job / "cancel").exists():
            raise InterruptedError("Cancelled")
        print(stage, flush=True)
    try:
        result = job / "result"
        run_separation(source, result, AudioSeparatorEngine(model, "cuda"), progress)
        progress("packaging")
        with zipfile.ZipFile(job / "stems.zip", "x", compression=zipfile.ZIP_STORED) as archive:
            for name in BASELINE.stems:
                progress("packaging")
                archive.write(result / f"{name}.wav", f"{name}.wav")
        progress("done")
        return 0
    except InterruptedError:
        print("Cancelled", flush=True)
        return 130

if __name__ == "__main__":
    raise SystemExit(main())
