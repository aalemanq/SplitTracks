"""Create a deterministic non-musical audio fixture for local smoke tests."""
from pathlib import Path
import numpy as np
from splittracks.media import write_float_wav

path = Path("app-data/fixtures/noise.wav")
path.parent.mkdir(parents=True, exist_ok=True)
if not path.exists():
    frames = np.random.default_rng(42).normal(0, 0.02, (44100*4, 2)).astype(np.float32)
    frames[::44100, 0] = 0.2
    write_float_wav(frames, path)
print("Local noise fixture prepared.")
