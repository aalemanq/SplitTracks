---
name: splittracks-audio-validation
description: Benchmark or change a SplitTracks separation model, audio decoding/export, inference hardware, or synchronized playback; use for engine and audio-quality regressions, not unrelated UI copy.
---

# SplitTracks audio validation

Use the current [benchmark protocol](../../../docs/benchmark.md) and [model research](../../../docs/research.md). Before a model change, identify the exact checkpoint, its verified provenance/license and hash, the selected backend, and a user-provided or authorized local test input. Never fetch protected music externally or expose recordings in tests, logs, Git, or preview services.

- Run `tools/check_environment.py --torch` in the actual target environment; a declared GPU or reported availability is not a successful operation. Do not silently substitute a different OS, device, model, or precision.
- Decoding and export acceptance: same aligned sample count and rate across stems, finite values, correct channel and label mapping, no independent gain normalization, lossless export and observable error/cancel handling. Test plumbing with synthetic non-musical fixtures; verify quality only on provided audio.
- Compare on identical material and separate cold model loading from warm inference; record per-stem reference metrics only when true stems exist, subjective leakage and transients, real-time factor, peak memory, and effective device/options. Make any fallback visible. Prefer the smallest fix to a reproducible failure and verify the actual local UI or CLI entry point.
- Use current official runtime/model docs, not arbitrary dependencies, model hosts or unverified checkpoints. Preserve original media and retain platform isolation. Do not assume a checkpoint's code license covers its weights or training data.
