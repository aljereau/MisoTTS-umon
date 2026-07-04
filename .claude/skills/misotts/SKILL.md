---
name: misotts
description: "Use when the user wants to generate speech with MisoTTS 8B — run the demo conversation, synthesize a single utterance or a multi-turn dialogue, clone a voice from prompt audio, verify the watermark on a clip, or set up/troubleshoot the environment. Examples: \"Generate speech with Miso\", \"Run MisoTTS on this text\", \"Make a two-speaker conversation\", \"Clone this voice from a sample\", \"Is this audio watermarked?\", \"Why is generation OOM-ing / so slow?\""
---

# Using MisoTTS 8B

MisoTTS 8B is a conversational text-to-speech model: it turns `(text, speaker_id)`
utterances into watermarked 24 kHz audio, conditioning each turn on the audio of
previous turns. For *how it works internally*, read
[`docs/ARCHITECTURE.md`](../../../docs/ARCHITECTURE.md).

> **Before any run:** this is an ~8.2B-parameter model. A GPU with **≥24 GB VRAM**
> (bf16) is recommended; CPU works but is slow. First run downloads **~30–40 GB**
> (checkpoint + Mimi codec + SilentCipher + Llama-3.2 tokenizer) into the HF cache.

---

## 1. Set up the environment

Python must be **≥3.10, <3.13**.

```bash
# Preferred (uv):
uv sync --python 3.10
source .venv/bin/activate

# Or with pip:
python3.10 -m venv .venv
source .venv/bin/activate
pip install -e .
```

If you need the user to authenticate to Hugging Face (the model and the
`meta-llama/Llama-3.2-1B` tokenizer may be gated), have them run it themselves:
`! huggingface-cli login`.

---

## 2. Quickstart — run the demo

```bash
uv run python run_misotts.py          # writes full_conversation.wav (a 4-turn, 2-speaker dialogue)
```

To point at a different checkpoint without editing code, set the env var:

```bash
MISO_TTS_8B_MODEL=/path/to/local/model.safetensors uv run python run_misotts.py
# or a different HF repo id; default is MisoLabs/MisoTTS
```

---

## 3. Python API

### Load once, reuse the generator

```python
import torch, torchaudio
from generator import load_miso_8b, Segment

device = "cuda" if torch.cuda.is_available() else "cpu"
generator = load_miso_8b(device=device, model_path_or_repo_id="MisoLabs/MisoTTS")
# generator.sample_rate == 24000
```

`load_miso_8b(device="cuda", model_path_or_repo_id=None, dtype=torch.bfloat16)`.
If `model_path_or_repo_id` is None it falls back to `$MISO_TTS_8B_MODEL` then
`MisoLabs/MisoTTS`.

### Single utterance

```python
audio = generator.generate(
    text="Hello from Miso.",
    speaker=0,            # int id; injected as a "[0] " text prefix
    context=[],           # no history
    max_audio_length_ms=10_000,
)
# audio is a 1-D tensor @ 24 kHz; save it like this:
torchaudio.save("miso.wav", audio.unsqueeze(0).cpu(), generator.sample_rate)
```

### Multi-turn conversation (each turn hears the previous audio)

```python
turns = [
    {"text": "I'm just not that into him, you know?", "speaker_id": 0},
    {"text": "Yeah, I get it.",                        "speaker_id": 1},
    {"text": "I can't, you know.",                     "speaker_id": 0},
]

segments = []
for t in turns:
    audio = generator.generate(
        text=t["text"], speaker=t["speaker_id"],
        context=segments,                # all prior turns so far
        max_audio_length_ms=10_000,
    )
    segments.append(Segment(speaker=t["speaker_id"], text=t["text"], audio=audio))

full = torch.cat([s.audio for s in segments], dim=0)
torchaudio.save("conversation.wav", full.unsqueeze(0).cpu(), generator.sample_rate)
```

### Voice cloning (condition on a reference clip)

Pass a `Segment` whose `audio` is the reference. **It must be mono and at
`generator.sample_rate` (24 kHz).**

```python
prompt, sr = torchaudio.load("prompt.wav")
prompt = prompt.mean(dim=0)                                    # force mono (required: audio must be 1-D)
prompt = torchaudio.functional.resample(prompt, sr, generator.sample_rate)

context = [Segment(speaker=0, text="Transcript of the prompt audio.", audio=prompt)]

audio = generator.generate(
    text="This sentence will be spoken in the cloned voice.",
    speaker=0, context=context, max_audio_length_ms=10_000,
)
torchaudio.save("cloned.wav", audio.unsqueeze(0).cpu(), generator.sample_rate)
```

---

## 4. `generate()` parameters

| Param | Default | Notes |
|---|---|---|
| `text` | required | the text to synthesize |
| `speaker` | required | int speaker id; becomes a `"[id] "` text prefix |
| `context` | required (use `[]`) | `list[Segment]` of prior turns to condition on |
| `max_audio_length_ms` | `90_000` | caps generation; frames = `ms / 80` (each frame ≈ 80 ms) |
| `temperature` | `0.9` | higher = more variation |
| `topk` | `50` | top-k sampling cutoff |

`Segment(speaker: int, text: str, audio: torch.Tensor)` — `audio` is a 1-D 24 kHz tensor.

---

## 5. Verify a watermark

Every generated clip is watermarked by default. To check a file:

```bash
python watermarking.py --audio_path miso.wav     # prints "Watermarked: ..." or "Not watermarked: ..."
```

- This checks for the **MISO default key** specifically (`[0,0,0,0,0]`), not "any watermark."
- ⚠️ The CLI **hardcodes CUDA** — it fails on a CPU-only machine even though generation has a CPU path.
- 🔒 **Deploying?** The default key is *public*. Set your own private key in
  `watermarking.py` (`MISO_TTS_WATERMARK`) and keep it secret — otherwise the watermark is
  forgeable and strippable by anyone.

---

## 6. Troubleshooting

| Symptom | Cause & fix |
|---|---|
| `ValueError: Inputs too long, must be below ...` | The context exceeds `2048 − max_generation_len`. Every prior turn's **text and audio** counts. Trim `context` or lower `max_audio_length_ms`. |
| `AssertionError: Audio must be single channel` | A context `Segment.audio` is stereo. Mix down with `audio.mean(dim=0)` and resample to 24 kHz first. |
| `RuntimeError: Failed to load the SilentCipher watermarking model` | A separate `sony/silentcipher` download (often a timeout). Just **rerun** — the HF cache resumes. Or pre-fetch: `uv run huggingface-cli download sony/silentcipher`. |
| CUDA OOM | Needs ≥24 GB for bf16 / 40 GB+ for fp32. Use a bigger GPU, or run on CPU (`device="cpu"`, slow). Consumer 4–16 GB cards are insufficient. |
| Very slow generation | Expected: the local path is unoptimized (`NO_TORCH_COMPILE=1`, eager). The "110 ms" figure is the *hosted* API's TTFB on H100s, not this code. |
| `No module named 'triton'` printed | Harmless — Triton is optional; the model runs eager. |
| Mac / Apple Silicon | MPS is intentionally skipped (float64 limits), so you get CPU, not GPU acceleration. |

---

## 7. Modifying the model

This repo is indexed by **GitNexus**. Before editing any function/class in
`generator.py` / `models.py`, run `impact({target: "symbolName", direction: "upstream"})`
and report the blast radius (per the project's `CLAUDE.md`). The deep-dive in
[`docs/ARCHITECTURE.md`](../../../docs/ARCHITECTURE.md) explains the dual-transformer RVQ
core, the 33-wide frame layout, and the design decisions you'll need to respect.
