# SplitTracks — local-first rebuild

A clean rebuild of a music practice and source-separation application. The original implementation remains on `main`; this branch contains a new project charter, research, diagnostics and the first local CLI engine harness, not a released application.

## Target
Import an audio/video file provided by the musician, isolate musical parts locally, preview the result, and export aligned stems. Windows, Linux and macOS will share one interface and job contract; computation uses the best proven local accelerator, falling back to CPU. The first release target is native Windows with NVIDIA CUDA. macOS work is deferred until the Windows application has been accepted.

- [Research and model shortlist](docs/research.md)
- [Architecture and phased implementation plan](docs/architecture.md)
- [Benchmark and acceptance criteria](docs/benchmark.md)
- [Windows-first setup checklist](docs/windows-first.md)

## First local step

Run the read-only diagnostic with Python 3.11+:

```sh
python tools/check_environment.py
python tools/check_environment.py --torch
python -m unittest discover -s tests -v
```

On Windows use `py -3.12` if `python` is not on PATH. The optional Torch check runs a tiny numerical operation; it does not install dependencies, download model weights, process audio, or change the machine. A GPU listed by the OS is not proof that the installed inference library can execute it.

The first engine harness is ready for the Windows validation gate. It supports bounded local audio/video decoding, exact checkpoint verification, the pinned Audio Separator adapter, aligned float WAV export, a result manifest, and failure/cancellation cleanup. Tests use synthetic non-musical fixtures and a fake engine; there is no claimed ML separation result or GPU benchmark yet.

After the Windows driver and compatible Torch wheel are verified, install the engine in the isolated environment and use the exact commands in [Windows-first setup](docs/windows-first.md). Do not invoke the model acquisition or inference step on unsupported hardware or with external protected music.
