"""WavLM speaker similarity — scores how much a generated clip actually sounds like a
reference voice, via cosine of WavLM-base-plus-sv speaker x-vectors.

WHY: MisoTTS/CSM is a base model with no fixed voice identity — it rolls a slightly
different voice every generation, so zero-shot clones drift ("doesn't sound like me").
The fix is best-of-N: generate several takes, score each against the reference with a
REAL speaker-verification model (not the crude MFCC drift metric), and keep the closest.

Empirically (wavlm-base-plus-sv): same-speaker pairs score ~0.85+, clearly-different
voices ~0.5 and below; the model card's verification threshold is ~0.86. Reference vs a
drifted generation measured 0.51 here — exactly the "not me" the user heard.

CPU: model loads ~6s (memoized singleton), embeds ~0.3s per clip.
"""
from __future__ import annotations

import numpy as np
import torch

# wavlm-base-plus-sv model-card same-speaker verification threshold
THRESHOLD = 0.86

_FE = None
_MODEL = None


def _load():
    global _FE, _MODEL
    if _MODEL is None:
        from transformers import AutoFeatureExtractor, AutoModelForAudioXVector

        _FE = AutoFeatureExtractor.from_pretrained("microsoft/wavlm-base-plus-sv")
        _MODEL = AutoModelForAudioXVector.from_pretrained("microsoft/wavlm-base-plus-sv").eval()
    return _FE, _MODEL


@torch.no_grad()
def embed(audio, sr: int) -> torch.Tensor:
    """1-D audio @ sr → L2-normalized speaker x-vector, shape (1, D). Resamples to the
    16 kHz WavLM expects."""
    import librosa

    y = np.asarray(audio, dtype=np.float32)
    if y.ndim > 1:
        y = y.mean(axis=0)
    if sr != 16_000:
        y = librosa.resample(y, orig_sr=sr, target_sr=16_000)
    fe, model = _load()
    inputs = fe(y, sampling_rate=16_000, return_tensors="pt")
    e = model(**inputs).embeddings
    return torch.nn.functional.normalize(e, dim=-1)


def cosine(a: torch.Tensor, b: torch.Tensor) -> float:
    return float((a * b).sum())


class VoicePrint:
    """Precomputed reference embedding. `.score(clip, sr)` returns cosine similarity in
    [-1, 1] — higher = sounds more like the reference. `.matches()` thresholds it."""

    def __init__(self, ref_audio, sr: int):
        self.ref = embed(ref_audio, sr)

    def score(self, clip_audio, sr: int) -> float:
        return cosine(self.ref, embed(clip_audio, sr))

    def matches(self, clip_audio, sr: int, threshold: float = THRESHOLD) -> bool:
        return self.score(clip_audio, sr) >= threshold
