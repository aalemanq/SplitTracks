# Windows-first setup gate

The first working application must run natively on Windows with the RTX 5070. Preserve cross-platform paths and contracts; postpone macOS-specific packaging, MPS tuning and hardware testing until the Windows build is accepted.

1. Connect the Windows machine and clone the clean rewrite branch into a new local directory (do not overwrite the old checkout). Check Git, Python 3.12, FFmpeg and NVIDIA driver, and run `py -3.12 tools/check_environment.py`. If Python is missing, install only an appropriate current version after confirming the machine's setup.
2. Create a project-specific `.venv` using `py -3.12 -m venv .venv`. Use `.venv\Scripts\python.exe` directly so no global Python/PowerShell execution policy changes are required.
3. Choose and pin an official PyTorch CUDA build that supports the actual Blackwell compute capability and installed driver using the [PyTorch selector](https://pytorch.org/get-started/locally/). Do not use an old wheel merely because the GPU is listed. Install the selected torch/torchaudio pair in this environment, then run `.venv\Scripts\python.exe tools\check_environment.py --torch`. Require a passed CUDA tensor operation.
4. Evaluate [Audio Separator 0.49.2](https://pypi.org/project/audio-separator/0.49.2/) with its GPU extra in the isolated environment. Check the resolver dry run and preserve the CUDA wheel; confirm `pip check`, device selection via `audio-separator --env_info`, and the numeric probe again. Validate ONNX CUDA provider separately when selecting an ONNX model. Do not silently downgrade to CPU or assume a runtime is compatible. Pin actual resolved dependencies once the smoke test succeeds.
5. Select an authorized pretrained checkpoint and verify its original source, weights license, and hash before acquisition. Benchmark a four-stem baseline on a short user-supplied local recording, then compare the strongest license-clear candidate. Record sample alignment, quality, elapsed time, memory and backend. Keep media, virtual environments, caches and credentials out of Git.
6. Build a minimal localhost workflow in the same project, test actual job cancellation and full-resolution export and provide the browser URL. Add the mixer and polish after the engine passes, in small reversible changes.

This is the readiness checklist. The Windows target passed the initial gate on 25 December; see the verified profile below. No NVIDIA driver or global Python configuration was modified.

## First engine commands (after CUDA is proven)

Run these from the new branch checkout in PowerShell, not the historical application directory. In the new virtual environment keep the confirmed CUDA build:

```powershell
.\.venv\Scripts\python.exe -m pip install --dry-run -e ".[cuda]"
.\.venv\Scripts\python.exe -m pip install -e ".[cuda]"
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe tools\check_environment.py --torch
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Check the resolver before the real install; if it would replace the validated CUDA build, stop and resolve the wheel constraints rather than accepting a CPU substitution. Use `.[cpu]` only when intentionally testing CPU.

The pinned baseline is official HTDemucs v4 four stems. Two required files are explicitly verified against SHA-256 values from Audio Separator v0.49.2 and the original Demucs repository. The command below acquires only the known model weights, not a song. The inference adapter uses the verified local model cache instead of a mutable remote model listing.

```powershell
.\.venv\Scripts\python.exe -m splittracks prepare-model --model-cache app-data\models\htdemucs
.\.venv\Scripts\python.exe -m splittracks verify-model --model-cache app-data\models\htdemucs
New-Item -ItemType Directory -Force app-data\outputs
.\.venv\Scripts\python.exe -m splittracks inspect "C:\path\your-own-recording.wav"
.\.venv\Scripts\python.exe -m splittracks separate "C:\path\your-own-recording.wav" --model-cache app-data\models\htdemucs --output app-data\outputs\first-run --device cuda
```

Use a musician-supplied local file, not a remote link. Output is a new directory containing four aligned stereo 44.1 kHz float WAVs and a JSON manifest. It will not overwrite an existing output. The first prototype caps files at 10 minutes and starts FP32 with the official model’s chunk size and 0.25 overlap, no random shifts. The manifest records wall-clock engine time including first model loading, not an isolated inference kernel measurement. The model's own peak protection remains in effect; there is no extra per-stem normalization in SplitTracks. Change these settings for measured benchmarks only after the actual model run passes.

Real ML inference and browser validation now passed on the Windows target; see the verified profile below. No other platform has been validated.


## Verified Windows profile

The gate was executed successfully on 25 December; see [Windows validation](windows-validation.md). Install the matching official Torch family first, then the pinned project profile. Do not let pip replace the CUDA wheels with a CPU build.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 torchaudio==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python.exe -m pip install -c requirements\windows-cuda-lock.txt -e ".[cuda,web]"
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe tools\check_environment.py --torch
.\.venv\Scripts\python.exe -m splittracks prepare-model --model-cache app-data\models\htdemucs
Push-Location frontend
npm ci
npm run build
Pop-Location
.\.venv\Scripts\python.exe -m splittracks.web
```

Open http://127.0.0.1:4245/. For the repeatable browser smoke test on a fresh running instance, in a second terminal:

```powershell
.\.venv\Scripts\python.exe -m tools.make_smoke_fixture
Push-Location frontend
node tests/browser-smoke.mjs
Pop-Location
```

The test uses the installed Microsoft Edge browser. Do not run it while another person is using the local project. No music is included in the repository.
