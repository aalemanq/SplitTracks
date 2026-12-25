# Architecture and roadmap

## Decision: local web UI + native Python inference

Build one portable UI with a local service, not a fully browser-native ML engine or a platform-specific desktop toolkit.

| Approach | Decision |
| --- | --- |
| Python-only Qt/PySide desktop | Convenient native windows, but moving to a hosted web later entails a UI rewrite. |
| Electron or Tauri + Python sidecar from day one | Packaging and signing become the critical path before proving the sound. Defer a thin desktop shell; UI and API can be reused. |
| Browser-only ONNX/WebGPU | Attractive future no-GPU-server mode, but model availability, large initial weight download, device/browser limits and licensing must be validated. Keep as an optional future adapter. |
| React + TypeScript + Vite + FastAPI + Python worker | **Selected.** Browser UI is independent of model and OS; FFmpeg and device-appropriate PyTorch/ONNX execute locally. Vite compiles static files served by FastAPI in production. No Node service needed at runtime and no cloud or subscriptions for local use. |

The initial front end is a single uncluttered music tool: dark studio-like palette, large drop area, small device and job status, distinct stem colors, readable labels, no stock gradients or excessive cards.

Flow:

1. New project: drag audio/video or select a local file; optional URL reference. Preview metadata: duration, channels, format.
2. Choose a simple preset (2 stems voice/instrumental, 4 standard stems, 6 experimental with guitar/piano where verified). Show effective hardware and estimated status. No untested model is exposed as a guaranteed option.
3. Separate: clear stages (preparing, waiting, inference, writing, finished), progress based on actual model chunks or neutral indeterminate state, cancel, understandable error and retry.
4. Results: one timeline with aligned waveforms and a common playhead, per-track mute/solo/level, original/processed A/B, download individual WAV/FLAC or a ZIP. Keep export of full-resolution stems independent of the playback mix.

A single shared Web Audio clock timestamps playback: start/stop/seek all decoded stems together, use GainNode per stem, schedule the same offset and start time. Do not implement independent HTML audio elements that drift. [AudioBufferSourceNode scheduling](https://developer.mozilla.org/en-US/docs/Web/API/AudioBufferSourceNode/start). Bound decoded audio memory (4 minutes in six stereo float32 tracks at 44.1 kHz is roughly 508 MB before other buffers); use one-track preview or a bounded streaming design for huge files rather than crashing a small Mac. Waveform rendering uses downsampled peak envelopes; full WAV data stays on disk. Speed, key, chord recognition and more elaborate loops are future features, not MVP requirements.

### Components

- `backend/`: typed API schemas and FastAPI endpoints, file validation, job repository, safe artifact delivery. One loopback process bound to 127.0.0.1; no LAN/public bind by default.
- `backend/engines/`: model registry (ID, version, original source, exact hash, weight license, stems, compatible backend, memory limits), adapter interface with a single contract and safe cancellation. First adapter wraps local Audio Separator. An alternative SCNet adapter is benchmarked independently when justified. No arbitrary user-supplied checkpoints or imports.
- `backend/worker/`: one inference worker process per active GPU, asynchronously coordinated from the API, progress and cancellation. Heavy ML work must not block the HTTP event loop (see [FastAPI background-task guidance](https://fastapi.tiangolo.com/tutorial/background-tasks/)). Use real process boundaries and bounded queue; no Redis/Celery/docker swarm at MVP.
- `frontend/`: TypeScript components and state machine; feature-based organization, accessible keyboard controls, responsive layout, and unit/browser tests. Start with browser at localhost; build static assets for a single launch command. No external fonts/analytics.
- `tools/`: portable diagnostic (included), model benchmarking and platform launchers. Python 3.12 is the initial dependency compatibility target, subject to wheel tests. Use isolated environment and pinned platform lock profiles for CUDA, macOS/MPS and CPU; choose exact Torch and ONNX Runtime builds after tests on supported devices. Detect FFmpeg/ffprobe with a clear missing-dependency message.
- `tests/`: test pure job lifecycle/adapter contract with fakes, real FFmpeg decode/normalization, deterministic non-musical signal fixtures and local authorized audio smoke tests. Integration tests exercise actual endpoints, real browser export/download and failure routes on Windows/Linux/macOS CI without requiring GPUs.
- Local app-data directory per OS (never the repository): SQLite project/job metadata, UUID-named input/stem files, explicit model cache, temporary partial outputs, configurable disk quota, delete project/cache. No cloud accounts required.

### API and data boundaries

`POST /api/projects` creates a project from a streamed file upload; `POST /api/projects/{id}/jobs` with an enumerated model preset queues a task, `GET .../job` reports state, `POST .../cancel` cancels, `GET .../artifacts/{stem}` delivers a whitelisted output, and a delete endpoint cleans local artifacts with explicit user intent. Use JSON schemas, predictable errors and stable IDs (exact endpoint naming may change before implementation). SSE or polling is sufficient for job progress; start with polling or SSE rather than WebSockets if no bidirectional need.

Security: validate content and duration via ffprobe, size/resource limits, deny remote protocols and shell expansion, use argv arrays, pin tool paths and avoid following symlinks/out-of-root paths; no open URL ingestion or server-side request forgery. Put local service and UI on same origin, enforce allowed Host/Origin and a per-launch local token for mutations, use no browser credentials from YouTube. Keep audio private on the machine, no usage telemetry, no hidden uploads. Make model download explicit, cache immutable verified artifacts; model checkpoints can execute code when deserialized, so use provenance checks and safe formats/loading where supported. No arbitrary pickle/remote model selection. Ensure failed/cancelled jobs cannot masquerade as usable results.

### Platforms

- Windows + NVIDIA: native Python in a virtual environment, torch wheel compatible with CUDA hardware. Confirm actual GPU operation first. WSL2 is a fallback experiment only if native Windows libraries cannot work; do not tie the product to it.
- Linux: same job/app interface with CUDA or CPU. Intel/AMD acceleration can be researched separately; CPU path remains supported.
- macOS Apple Silicon: MPS/CoreML for verified compatible models; CPU fallback per model. Detect exact OS/hardware and avoid assuming every Mac can use MPS. Intel Mac CPU baseline; determine support and acceptable speed when a real device is available.
- Distribution: after native proof on all three, decide one cross-platform wrapper/installer, signed packages if needed, or a portable local runner. No bundled model weights until rights review. A remotely hosted version needs a separate GPU cost, authentication, rate limiting, storage retention, upload/download privacy and licensing design. Optionally add WebGPU local client after separately proven.

## Implementation priority

Windows with an RTX 5070 is the first acceptance platform. Complete and validate M0–M2 there before working on Mac-specific implementation or packaging. Keep portable interfaces throughout; do not require a Mac or Linux test to deliver the initial Windows milestone. Move to macOS only on the user's explicit direction after the Windows application is satisfactory.

## Milestones and acceptance gates

**M0 — foundations (this branch)**: clean project charter, up-to-date research, portable environment probe, acceptance plan. Original main remains untouched. Next, connect target PC and verify real CUDA/MPS/CPU paths and isolated environments. No model result claimed before this is done.

**M1 — audio engine first (initial harness implemented, Windows validation pending)**: local CLI with a pinned official model registry, bounded FFmpeg probe/decode and aligned float WAV exports; baseline four-stem adapter source written against Audio Separator v0.49.2. The real model and a modern candidate still need target-device comparison. Run the benchmark below on short user-supplied recordings, including missing model/OOM/cancel/fallback. Pin resolved versions and hashes. Verify exact stem count, correct names, equal sample rates/channels/frame counts and honest timing; choose default from evidence, no UI polish first.

**M2 — minimal app**: localhost UI with file/reference input, job queue/status, error recovery, cancel, download ZIP and solo/mute/volume audition; actual browser regression. Deliver a browser link on the target local computer. Validate 2/4/6 presets only where a model passes; six stems are especially useful for practice but experimental until piano/guitar quality is acceptable.

**M3 — portability and product finish**: same project opens on Windows, Linux, Apple Silicon Mac and CPU fallback; platform-specific install and launch scripts, settings/model manager, safe persistent library, keyboard/mobile layout, distribution decision. Benchmark real Mac before claiming performance. Add offline handling, version upgrades and tested recovery from interrupted jobs.

**M4 — later**: performance optimizations (FP16/chunk/compilation only after A/B), loop sections, tempo/pitch, metronome, practice backing mix, stem groups (vocals, drums details), and potentially browser WebGPU or hosted workers. Choose from real use cases rather than cloning every feature of competing apps. Public release has its own license, operational, security and consent review.

See [benchmark.md](benchmark.md). Work in small changes with red/green tests and a real-browser demo for any major visual change; keep implementation decisions reversible and avoid scope creep. No reuse of old application code, styles or dependencies.
