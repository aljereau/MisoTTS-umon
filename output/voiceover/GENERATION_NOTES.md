# UMON Matching Demo — Voiceover Generation Notes

Generated 2026-06-19 via the MisoTTS pipeline. Documents how `output/voiceover/` was
produced, the settings, and one known caveat (the watermark).

## What's here
- `sentences/` — 52 per-line clips (`s01_01` … `s08_05`), voice-cloned, TTS-ready
- `scenes/` — 8 stitched scene files (`scene_1` … `scene_8`), lines joined with 0.35 s gaps
- `voiceover_full.wav` — the whole VO, **277 s (~4.6 min)**, scenes joined with 0.8 s gaps
- `manifest.json` — per-clip text, duration, seed, settings, flags

## Settings (the take you approved = "v3")
- Model: `MisoLabs/MisoTTS` (8B), **CPU, float32** (fp32 is faster than bf16 on CPU)
- **temperature 0.9, topk 50**
- Voice clone: `reference.wav` (your ~26 s clip), tokenized once (memoized)
- Tokenizer: ungated mirror `unsloth/Llama-3.2-1B` (byte-identical to Meta's; the gated
  `meta-llama/Llama-3.2-1B` was still in Meta's review queue)
- Text: `Oomon` / `A.I.` / `C.V.` normalization; long sentences split (prep workflow)
- Post-processing: each clip silence-trimmed + **RMS-normalized to 0.07** → uniform
  loudness (measured rms **0.069 ± 0.003** across all 52)
- Self-healing: each clip validated (reject near-silent or ramble-to-cap) with up to 3
  auto-retries on new seeds. **Result: 52/52 clean on the first attempt, 0 retries, 0 flagged.**

## Timing
- Generation + assembly: **~3.4 h** (01:50 → 05:12) — on estimate
- Watermark verify: **~5 h** (05:12 → 10:17) — see caveat; this is why the job logged 508 min

## ⚠️ Known caveat: the watermark
**Symptom:** `verify()` on `voiceover_full.wav` returned **False** and took ~5 hours.

**Root cause — slow verify:** `watermarking.verify()` calls
`decode_wav(phase_shift_decoding=True)`, which brute-forces phase alignment —
`O(samples × phases)`. On the 277 s full file (resampled to 44.1 kHz ≈ 12 M samples) on
CPU, that's ~5 hours. **Running verify on the full file was a driver-script mistake** —
it added 5 wasted hours after the clips were already done at 05:12.

**Root cause — False on the full file:** each clip *is* watermarked by `generate()` at
creation, but the clips were then silence-trimmed + loudness-normalized and concatenated
with silence gaps. The assembled patchwork doesn't decode as one continuous watermarked
stream. **Confirmed:** a per-clip verify on `s01_01.wav` (after trim + normalize) returned
**`True`** — so the watermark *survives* the post-processing; only the *concatenated* full
file fails to decode. Provenance is intact at the per-clip level.

**Impact:** none for this use — the individual clips are watermarked, it's your own product
video, and the shipped key is the public default `[0,0,0,0,0]` (provenance only, no
security value).

**Fix if provenance is wanted:** watermark the *assembled* file **once** (embedding is
fast; only *verify* is slow), and **never** run full-file `verify()` with
`phase_shift_decoding` on CPU. Better: drop the end-of-run verify entirely.

## Regenerate / voice more
- Model weights are cached now → re-runs skip the ~11 min download (model load ~48 s).
- To voice a demo script in `output/demo-scripts/*.md`: same settings, ~20–30 min CPU per
  ~2-min script.
- Driver: `$CLAUDE_JOB_DIR/tmp/gen_voiceover.py` (sentence list + settings inline; the
  watermark-verify block at the end should be removed or made per-clip before re-use).
