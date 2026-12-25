# SplitTracks — local-first rebuild

A new Windows-first application for music practice and source separation. The historical implementation remains untouched on `main`.

## Try the local studio

On the first verified Windows workstation, with the project virtual environment and model already prepared:

```powershell
.\.venv\Scripts\python.exe -m splittracks.web
```

Open [http://127.0.0.1:4245/](http://127.0.0.1:4245/). Choose your supplied audio or video file and separate vocals, drums, bass and other. The four results are stereo 44.1 kHz float WAVs. Download individual stems or a ZIP; the synchronized mixer supports play, seek, mute, solo and volume for recordings up to three minutes. Longer recordings have individual previews. The first prototype accepts up to ten minutes and 1 GB per media file. All media and computation remain on the device; there is no remote URL ingestion.

The prototype uses the official, hash-verified HTDemucs v4 checkpoint via Audio Separator 0.49.2, with a separate worker process. Windows RTX 5070 CUDA, ONNX CUDA and the complete local browser workflow have been tested. Quality comparison with other models and subjective listening are still pending. No general cross-platform or public deployment claim is made.

- [Windows installation and verified dependencies](docs/windows-first.md)
- [Initial validation report](docs/windows-validation.md)
- [Research and model shortlist](docs/research.md)
- [Architecture and roadmap](docs/architecture.md)
- [Benchmark protocol](docs/benchmark.md)

All working files, weights, audio, logs and exports are ignored by Git. The web service binds to loopback; a per-launch token and host/origin checks protect local mutations. It is not designed for public hosting. Project state is currently in memory for the running session, with generated files retained locally. A persistent project library and deletion controls are later milestones.
