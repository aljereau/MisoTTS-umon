# MisoTTS 8B — Architecture & Internals

> **Provenance:** This document was produced by reading the source directly and
> adversarially fact-checking every claim against the code. It reflects the repo
> at commit `cd7dde1` (8 files, ~738 lines of Python). Line references are
> accurate as of that commit — if the code has moved on, trust the symbol names
> over the exact line numbers. For *running* the model, see the
> [`misotts` skill](../.claude/skills/misotts/SKILL.md).

---

## 1. What it is

MisoTTS 8B is a **conversational, context-aware neural text-to-speech model**. It
turns a list of `(text, speaker_id)` utterances into a single watermarked `.wav`,
where each turn is conditioned on the **audio of all previous turns** — which is
what makes a generated dialogue sound coherent instead of like disconnected clips.

Architecturally it is an **RVQ (Residual Vector Quantization) transformer** in the
lineage of **Sesame's CSM** (the watermarker dependency is literally from
`SesameAILabs`). The defining idea is **two nested autoregressive loops** — see
[§5](#5-the-dual-transformer-rvq-core).

| Property | Value | Source |
|---|---|---|
| Backbone | `llama-8B` (32 layers, 4096 dim, 14336 ff, 32 heads / 8 KV) | `models.py:19-32` |
| Audio decoder | `llama-300M` (8 layers, 1536 dim, 6912 ff, 24 heads / 6 KV) | `models.py:35-48` |
| Text vocabulary | 128,256 | `models.py:118` |
| Audio vocabulary | 2,051 per codebook | `models.py:119` |
| Audio codebooks | 32 | `models.py:120` |
| Audio tokenizer | Mimi (`moshi` codec), 24 kHz | `generator.py:59-66` |
| Text tokenizer | Llama-3.2 (`meta-llama/Llama-3.2-1B`) | `generator.py:34` |
| Max sequence length | 2,048 | `models.py:26`, `generator.py:148` |
| Default dtype (GPU) | `torch.bfloat16` | `generator.py:234` |
| Total parameters | **~8.19B** (see [§10](#10-parameter-budget-verified)) | computed |

---

## 2. Repository map

| File | Lines | Role |
|------|-------|------|
| `run_misotts.py` | 74 | Demo driver — builds a 4-turn conversation, calls `generate()` per turn, saves `full_conversation.wav` |
| `generator.py` | 238 | **Orchestration** — owns the 3 tokenizers, builds token frames, runs the per-frame sampling loop, decodes, watermarks |
| `models.py` | 297 | **The neural net** — dual-transformer RVQ core, embeddings, heads, sampling, training `forward()` |
| `watermarking.py` | 87 | SilentCipher wrapper — embeds/verifies an imperceptible provenance watermark |
| `moshi_compat.py` | 42 | Monkeypatch so the Mimi codec runs without `bitsandbytes` |

---

## 3. End-to-end data flow

```
 run_misotts.py: for each utterance →
   generate(text, speaker, context = all previously generated segments)
        │
        ▼  generator.py: build a sequence of 33-wide TOKEN FRAMES
   ┌──────────────────────────────────────────────────────────┐
   │ context turns:  [text frames][audio frames] per turn      │  text → slot 32 (last)
   │ new turn:       [text frames only]                        │  audio → slots 0..31
   └──────────────────────────────────────────────────────────┘
        │
        ▼  per frame (≈80 ms of audio), repeat until EOS:
   ┌──────────────────── models.py: generate_frame ───────────────────────┐
   │ embed all 33 slots → mask absent ones → SUM → one vector per position │
   │                                                                       │
   │ 8B BACKBONE (autoregressive over TIME) ─► codebook 0   ◄── outer loop │
   │       └─► 300M DECODER (autoregressive over DEPTH) ─► codebooks 1..31 │
   │              (loops 31× inside ONE frame; KV cache reset each frame)  │
   └───────────────────────────────────────────────────────────────────────┘
        │  stop when a frame comes back ALL ZEROS (learned EOS)
        ▼
   Mimi.decode(32×T codes) → 24 kHz waveform → SilentCipher watermark → .wav
```

Step by step:

1. **Device** — `cuda` if available, else `cpu`. MPS is deliberately skipped (float64 limits). `run_misotts.py:15-20`
2. **Load** — model from `MISO_TTS_8B_MODEL` env / arg, defaulting to `MisoLabs/MisoTTS` on HF. `_load_model` loads `model.safetensors` to CPU, then `.to(device, dtype=bfloat16).eval()`. `generator.py:197-238`
3. **Wire tokenizers** — `Generator.__init__` builds the Llama text tokenizer, downloads + pins Mimi to 32 codebooks, loads the SilentCipher watermarker, sets `sample_rate = 24000`. `generator.py:48-67`
4. **Per utterance** — `generate()` re-tokenizes every prior `Segment` (text **and** audio) as context, plus the new text (text-only), into one `(1, S, 33)` prompt. `generator.py:117-141`
5. **Budget check** — `max_generation_len = max_audio_length_ms / 80`; raises `ValueError` if the prompt won't fit `2048 - max_generation_len`. `generator.py:148-153`
6. **Generation loop** — call `generate_frame` per frame; stop on `torch.all(sample == 0)`; feed the sampled 32 codes back as the next frame's audio channels. `generator.py:155-166`
7. **Decode** — stack frames `(1, 32, T)` → `Mimi.decode` → 24 kHz waveform. `generator.py:168`
8. **Watermark** — SilentCipher embed (24k→44.1k→24k), resample back. `generator.py:172-173`
9. **Save** — `main()` concatenates all segments, writes `full_conversation.wav` at 24 kHz. `run_misotts.py:64-69`

---

## 4. The frame representation (the unifying abstraction)

Every sequence position is a **33-wide frame** (`frame_size = audio_num_codebooks + 1`,
`generator.py:56`):

```
 slot:   0    1    2   ...   31      32
       ┌────┬────┬────┬─────┬────┬─────────┐
       │ audio codebooks 0..31 │  text token │
       └───────────────────────┴─────────────┘
        ^ first 32 slots          ^ last slot (index -1)
```

- **Text** goes in the **last** slot only (`generator.py:76`); audio occupies the
  **first 32** (`generator.py:99`).
- A parallel **boolean mask** marks which slots are "real" for each position.
- At embed time, all 33 slots are embedded, **multiplied by the mask, then summed**
  into one vector per position (`models.py:186-187`). The mask is *load-bearing*:
  without it, empty slots (token id 0) would each inject "embedding row 0" of every
  table and corrupt the input.

**Speaker conditioning is purely textual** — the speaker id is injected as a literal
`"[0] "` / `"[1] "` prefix into the text string before tokenization
(`generator.py:73`), not a separate embedding.

---

## 5. The dual-transformer RVQ core

This is the heart of the model (`models.py:162-214`, `generate_frame`).

**Two-axis autoregression:**

- The **8B backbone** is autoregressive over **time** — one step = one ~80 ms frame —
  but predicts only **codebook 0** (the coarse acoustic token) via `codebook0_head`
  (`models.py:190-193`).
- The **300M decoder** is autoregressive over **depth** — it fills **codebooks 1→31**
  *within that single frame*, each conditioned on the previous via its KV cache
  (`models.py:201-212`).

Why factor it this way? A full RVQ frame is 32 tokens. Running the giant 8B model over
32× more tokens would be brutal. Instead: the heavy model does the hard temporal step
once per frame; a cheap depth decoder does the 31-step residual cleanup.

**Asymmetric heads:**

- Codebook 0 has a dedicated `nn.Linear` (`codebook0_head`, 4096→2051) because it comes
  from the backbone's 4096-dim space.
- Codebooks 1..31 share one `audio_head` `Parameter` of shape `(31, 1536, 2051)` — one
  output matrix per residual codebook, applied in the 1536-dim decoder space
  (`models.py:142`).
- A `projection` Linear (4096→1536, no bias) bridges the two spaces — which is exactly
  *why* it exists.

**The decoder's KV cache is sized to depth (32), not time**, and is `reset_caches()`'d
**every frame** (`models.py:157, 200`) — its "sequence" is the 32-codebook depth axis of
one frame, not the audio timeline. The backbone cache, by contrast, must **not** be reset
between frames (it carries the time history).

---

## 6. Key design decisions

| Decision | What & why | Source |
|---|---|---|
| **Shared audio embedding table** | One `Embedding(2051×32 = 65,632)` for all codebooks; codebook *k*'s token *t* is addressed at row `t + k·2051`. Avoids 32 separate tables while keeping vocabularies disjoint. | `models.py:138, 285, 290-291` |
| **Headless transformers** | `_prepare_transformer` swaps each torchtune Llama's `tok_embeddings` and `output` for `nn.Identity`, so they're pure hidden-state mappers and *all* embedding/un-embedding is custom. This is what lets text+audio fuse into one stream before the transformer. | `models.py:57-61` |
| **Masked-sum fusion** | A frame with both modalities is the **sum** of present embeddings, not a concatenation. | `models.py:186-187` |
| **EOS as an all-zero frame** | No special EOS token; generation stops on `torch.all(sample == 0)`, and context audio is encoded *with* an appended zero frame so the model learns the pattern. | `generator.py:93-95, 157` |
| **No-CUDA-sync sampling** | `_multinomial_sample_one_no_sync` uses the Gumbel/exponential trick `argmax(probs / Exp(1))` to sample without a device sync. | `models.py:81-83` |
| **Device-context KV-cache fix** | torchtune's `KVCache` builds buffers with device-naive `torch.zeros/arange` (→ CPU). `setup_caches` wraps the calls in `with device:` so they land on the model's device. | `models.py:149-157` |
| **Split sequence budget** | `max_context_len = 2048 − max_generation_len`, checked *once* before generation with a hard `>=` ValueError. Reserves room for the frames the loop will append. | `generator.py:148-153` |

---

## 7. Tokenization & the Mimi codec

- **Text** — `load_llama3_tokenizer` (`generator.py:30-44`) loads the Llama-3.2 tokenizer and
  installs a `TemplateProcessing` post-processor that forces `<bos> … <eos>` framing on every
  segment (the default fast tokenizer omits EOS; see [HF #22794](https://github.com/huggingface/transformers/issues/22794)).
- **Audio** — Mimi (`moshi` `loaders.get_mimi`) is pinned to 32 codebooks at 24 kHz
  (`generator.py:59-61`). It encodes context audio to `(32, T)` codes and decodes the
  generated code stack back to a waveform.
- **Frame timing** — `max_generation_len = ms / 80` ⇒ each frame is **~80 ms** of audio.
  (80 ms/frame = 12.5 Hz is the standard Mimi rate, though that figure is an external codec
  property, not asserted in this repo.)

> **Note on `audio_vocab_size = 2051`:** it is a config constant. Its internal decomposition
> (e.g. "2048 real codes + 3 specials") is *not documented anywhere in this repo* — do not
> assume it.

---

## 8. Watermarking (`watermarking.py`)

Every generated waveform is watermarked **unconditionally** with **SilentCipher** (44.1 kHz
model). The embed path resamples 24k→44.1k, embeds a 5-symbol message, returns at
`min(44100, sr)`, and `generate()` resamples back to 24 kHz (`watermarking.py:36-48`,
`generator.py:172-173`).

`verify()` returns true only when SilentCipher reports a watermark **AND** the decoded
message equals the expected key — i.e. it answers *"is this MISO-watermarked with this key?"*,
not *"is there any watermark?"* (`watermarking.py:51-67`).

> **🔒 Security caveat:** the shipped key `MISO_TTS_WATERMARK = [0,0,0,0,0]` is a **public
> placeholder** (`watermarking.py:9`). It provides *provenance*, not authentication — because
> the key is public, the default watermark is forgeable, detectable, and strippable by anyone
> with this repo. The code and README both instruct deployers to substitute a private key.

---

## 9. Compatibility shim & dependencies

- **`moshi_compat.py`** monkeypatches `moshi.utils.quantize.linear / multi_linear` so
  full-precision (unquantized) weights take a plain `F.linear` path instead of requiring
  `bitsandbytes` (which `moshi` hard-declares as a dependency). MisoTTS runs Mimi in bf16, so
  its weights are never quantized. Applied as an **import-time global side effect**
  (`generator.py:19`).
- **Version fragility:** the patch re-implements moshi's internal schedule-aware matmul and
  rebinds module internals. This is *why* `moshi==0.2.2` is pinned exactly — bumping it without
  re-validating the shim risks silently wrong audio.
- **Triton is optional:** `models.py:11-16` swallows torchtune's "No module named 'triton'"
  stdout (but re-prints any *other* message), and `run_misotts.py:11` sets `NO_TORCH_COMPILE=1`
  to keep eager execution. The cost is unoptimized local inference.
- **Pins** (`pyproject.toml:12-23`): `torch/torchaudio==2.4.0`, `transformers==4.49.0`,
  `moshi==0.2.2`, `torchtune==0.4.0`, `torchao==0.9.0`, `bitsandbytes==0.45.5` (linux-only),
  and `silentcipher` from a pinned **git SHA** (no PyPI fallback).

---

## 10. Parameter budget (verified)

Independently recomputed from the config tensors (GQA attention + SwiGLU MLP, no biases;
the Identity-replaced stock embeddings are **not** counted in the transformer cores):

| Component | Parameters |
|---|---:|
| Backbone core (32 × [attn 41.9M + mlp 176.2M + norms]) | 6,979,588,096 |
| Decoder core (8 × [attn 5.9M + mlp 31.9M + norms]) | 302,016,000 |
| `text_embeddings` (128,256 × 4096) | 525,336,576 |
| `audio_embeddings` (65,632 × 4096) | 268,828,672 |
| `projection` (4096 × 1536) | 6,291,456 |
| `codebook0_head` (4096 × 2051) | 8,400,896 |
| `audio_head` (31 × 1536 × 2051) | 97,660,416 |
| **Total** | **8,188,122,112 ≈ 8.19B** |

So the README's "~8.2B parameters across the backbone, audio decoder, embeddings, and heads"
is accurate — and note ~900M lives *outside* the transformer cores, which the "embeddings and
heads" qualifier correctly accounts for. The name "Miso TTS 8B" is a rounded label.

---

## 11. Caveats & gotchas

**Where the README and the code diverge** (useful when reasoning about behavior):

- **"English only" is not enforced by code** — the tokenizer and codec are multilingual-capable;
  it's a *training-data scope* claim, not a runtime constraint.
- **VRAM / disk / "110 ms latency" numbers** are documentation estimates with no representation
  in the repo. The 110 ms figure refers to the *hosted* API's TTFB on H100s — the local path is
  genuinely unoptimized (`NO_TORCH_COMPILE=1`), exactly as the README warns.

**Operational traps:**

- **Prompt audio must be mono** — `_tokenize_audio` asserts `ndim == 1` (`generator.py:85`).
  Mix stereo down (`audio.mean(dim=0)`) and resample to `generator.sample_rate` (24 kHz) first.
- **The 2048 budget is shared across all turns** — every prior turn's text *and* audio frames
  count. Long conversations can hit the `ValueError` (`generator.py:150-153`).
- **No min-length / silence guard** — if the model never emits an all-zero frame, generation runs
  the full `max_generation_len`.
- **CPU works but is slow**, and the 8B model still runs in bf16 on CPU.
- **The watermark-check CLI hardcodes `device="cuda"`** (`watermarking.py:71`) — it fails on a
  CPU-only box even though generation has a CPU path.
- **First run downloads ~30–40 GB** — checkpoint + Mimi + SilentCipher (`sony/silentcipher`) +
  Llama-3.2 tokenizer. A SilentCipher timeout is resumable; just rerun.

---

## 12. Glossary

- **RVQ (Residual Vector Quantization)** — audio is encoded as a *stack* of codebooks where each
  successive codebook refines the residual left by the previous ones. Here: 32 codebooks/frame.
- **Mimi** — the `moshi` neural audio codec; turns waveforms ↔ discrete codes at 24 kHz.
- **Codebook 0 vs 1..31** — codebook 0 is the coarse token (from the backbone); 1..31 are the
  residual refinements (from the depth decoder).
- **Frame** — one time step ≈ 80 ms of audio, represented as 33 token slots.
- **GQA (Grouped-Query Attention)** — fewer KV heads than query heads (8 KV / 32 Q in the
  backbone; 6 / 24 in the decoder) to shrink the KV cache.
- **SwiGLU** — the gated MLP used in Llama (3 weight matrices: `w1`, `w3`, `w2`).
