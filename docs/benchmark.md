# Reproducible benchmark and release checks

The aim is the most useful separation for a real musician, not the highest unverified online number.

## Data

Use only files supplied by the user or from their authorized local/connected library, ideally dry individual instrument stems that the musician can supply and mix ourselves. For smoke tests generate basic deterministic non-musical signals (impulses, silence, sine tones) to verify decoder, duration and sample alignment; do not use music to test mere plumbing. For listening tests use supplied recordings and known multitrack exports. Keep recordings, stems and logs containing private paths offline and out of Git. Do not scrape songs or fetch protected music from external sources.

Suggested evaluation set: 3-5 user-provided short extracts with known reference stems, then several complete authorized recordings with contrasting genre/arrangement and a live recording with bleed. Include voice, guitar, keys, bass, kit and dense mixes; do not claim instrument fidelity when no reference exists. Store a local manifest (anonymous fixture ID, file hash, duration, stem list, model version, effective backend and options). No bundled music.

## Metrics
- Verify decode/encode invariants: finite samples (no NaN/Inf), no accidental silence, correct frame count, sample rate/channel mapping and known model output order. Verify offset using impulses, consistent start/end across all stems, and export files that parse with ffprobe.
- With true reference stems, use per-stem SI-SDR/SDR and listen for residual leakage or musical artifacts. Record stereo coherence, transients, clipped samples and stem-sum residual as diagnostics; not all models enforce exact mixture consistency and silence/near-silence is a special case. Avoid independent stem normalization that changes relative levels. Do not fabricate numeric quality for recordings without reference tracks.
- A/B listening at matched monitor level: vocals bleed, cymbal transients, bass note clarity, guitar/keys overlap, stereo field and use as backing track. Record musician preference separately from metric scores.
- Performance: cold model acquisition/loading separately from actual inference, warm repeated runs with the same input/chunk, elapsed seconds, real-time factor (elapsed seconds / source seconds; smaller is faster), peak VRAM (GPU), peak RAM, hardware/driver/runtime and failure/cancel status. Do not compare download time with warm inference. Test Windows NVIDIA, Linux CPU/CUDA, Mac MPS/CPU separately.
- Start FP32 with fixed seed where appropriate; compare autocast/native FP16 and chunk/overlap settings on the same permitted material before choosing a faster profile. A lower memory/RTF profile must preserve the sound to a level acceptable to the user. OOM can reduce chunk size or use CPU with explicit status; never silently claim GPU.

## Gate table (targets, not results)
| Gate | Required evidence |
| --- | --- |
| Device | Diagnostic proves device runtime, tiny numeric GPU/CPU operation succeeds; no driver installation without agreement. |
| Engine | One reliable four-stem separation completes and exports; second candidate compared per stem on same authorized input, failed/cancelled states correct. Six-stem quality judged separately. |
| UI | Drop/select, queued/active state, progress/cancel/error, playback/seek, solo/mute and all-stem ZIP operate in actual browser. |
| Portable | Clean install on Windows and Linux, real Mac validation (both Apple Silicon and Intel if supported), CPU fallback and restart behavior. |
| Release | Verify exact tested version, documented model license/provenance, secure local binding and no audio/credentials in Git. Public hosting is a separate explicit milestone. |

Use a compact result table: adapter/model/hash | device | duration | stem(s) | runtime/RTF | peak memory | reference score if applicable | listening notes/status. Report unknown values honestly.
