# Windows validation — 2026-12-25

## Verified

- Windows 11 x64, Python 3.12.10, FFmpeg/ffprobe 8.1.2, RTX 5070 (12,227 MiB), NVIDIA driver 621.47, CUDA compute capability 12.0.
- Official PyTorch 2.9.1 + CUDA 12.8 with matching TorchAudio 2.9.1 and TorchVision 0.24.1. CPU and CUDA tensor tests passed; NumPy 2.2.6. ONNX Runtime GPU 1.26.0 executed an actual numerical CUDA Add graph with CPU execution fallback disabled.
- The unconstrained dependency resolver attempted to replace the CUDA Torch build with a newer CPU wheel through TorchVision; this was rejected. The subsequent ONNX Runtime GPU 1.32.0 used CUDA 13 and lacked matching DLLs; it was replaced with the compatible 1.26.0 build. The official [PyTorch binaries](https://pytorch.org/get-started/previous-versions/) and [ONNX CUDA compatibility table](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html) informed these choices. See the Windows constraints and resolved lock profile.
- Official model weights and configuration verified against both pinned SHA-256 digests. Actual four-stem GPU run passed on a four-second non-musical noise/impulse fixture.
- A 30-second excerpt of a musician-supplied local recording was tested, kept entirely on the local PC, without fetching music or publishing audio. Both runs exported four stereo stems with 1,323,000 aligned frames at 44,100 Hz, finite samples, and identical reported peaks.

| Measurement | Cold run | Warm repeated run |
| --- | ---: | ---: |
| Engine wall time | 18.7782 s (includes first load) | 0.6854 s (model already loaded) |
| End-to-end | 19.1983 s | 1.1415 s |
| Torch peak allocated memory | 551.54 MiB | 549.79 MiB |
| Torch peak reserved memory | 732 MiB | 740 MiB |

These figures do not represent total system GPU usage or objective separation accuracy. The initial local web worker starts a fresh process for every job, so warm time is not its guaranteed latency; a persistent worker is a later optimization. Actual reference stems were unavailable and subjective audio quality remains to be evaluated by the musician.

## Web prototype

TypeScript, React, Vite, FastAPI and a separate worker. Edge headless smoke test on Windows passed actual file upload, cooperative cancellation, access-boundary checks, four-stem separation, synchronized browser playback, mute/solo, download of the WAV ZIP, and responsive layout without horizontal overflow at 390 px. The engine's 18 unit tests passed on Windows. The browser test is repeatable with a synthetic fixture; for quality testing supply a local authorized recording yourself.

## Open work

- Add a waveform timeline with visible, shared playhead and persistent project library.
- Compare license-clear alternatives using actual supplied reference material, assess audio quality and memory on full tracks, then choose additional modes.
- Implement managed model/worker lifecycle, project deletion and full cancellation stress testing. Review retry, long uploads and long playback before distribution.
- A URL may be stored as source metadata or link to a user's authorized export; no arbitrary YouTube/YouTube Music downloader or remote protected audio fetch.
- macOS and Linux remain deferred until the Windows workflow is accepted.

No private input names, media, model binaries, output files, or screenshots belong in the repository.
