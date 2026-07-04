"""Quality-control gate for MisoTTS voiceover generation.

WHY THIS EXISTS
---------------
The original overnight job (`gen_voiceover.py`) validated each generated clip on
*loudness and length only*. It therefore reported "52/52 clean" while the audio
actually suffered from three failure modes the user could hear but the QC could
not see:

  1. speaker drift  — a clip that no longer sounds like the cloned reference voice
  2. unresolved prosody — a declarative sentence ending on a *rising* pitch
  3. repeats / slurring — the tail of a sentence echoed, or words mangled

This module measures all three (plus word-accuracy when an ASR backend is present)
so the generator can REJECT a bad take and retry on a new seed instead of shipping
it. Every check returns a structured `Check` so the manifest can record *why* a clip
passed or failed — no silent acceptance.

Used by: scripts/generate_voiceover.py
Pure-ish: the only side effect is lazily loading a faster-whisper model (memoized).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

SR = 24_000

# ---------------------------------------------------------------------------
# Acoustic feature extraction (speaker timbre + pitch)
# ---------------------------------------------------------------------------


def _window_features(y: np.ndarray, sr: int = SR, win_s: float = 1.5, hop_s: float = 0.75) -> np.ndarray:
    """Per-window timbre features → (n_windows, D).

    Each row summarises ~1.5 s of audio with MFCC mean/std (the spectral envelope =
    speaker timbre) plus spectral centroid/bandwidth (brightness). Deliberately NO
    pitch (F0): absolute pitch is prosody, not speaker identity, so including it
    would flag a same-speaker clip that merely ends low/calm as a "different voice".
    Pitch is judged separately by terminal_intonation_semitones. Windowing averages
    out per-frame noise so the signature is stable on short clips. Falls back to one
    window for very short clips.
    """
    import librosa

    n = len(y)
    win = int(win_s * sr)
    hop = int(hop_s * sr)
    if n < win:
        starts = [0]
        win = n
    else:
        starts = list(range(0, n - win + 1, hop)) or [0]

    rows = []
    for s in starts:
        seg = y[s : s + win]
        if seg.size < sr // 4:  # < 0.25 s — too short to characterise
            continue
        mfcc = librosa.feature.mfcc(y=seg, sr=sr, n_mfcc=13)  # (13, T); [0] = energy, dropped
        cen = librosa.feature.spectral_centroid(y=seg, sr=sr)[0]
        bw = librosa.feature.spectral_bandwidth(y=seg, sr=sr)[0]
        rows.append(
            np.concatenate(
                [mfcc[1:].mean(axis=1), mfcc[1:].std(axis=1), [np.median(cen), np.median(bw)]]
            )
        )
    if not rows:
        rows = [np.zeros(12 + 12 + 2)]  # 12 mfcc mean + 12 mfcc std + centroid + bandwidth
    return np.asarray(rows, dtype=float)


class SpeakerReference:
    """A z-space model of the cloned reference voice.

    Built by chunking the reference clip into windows and fitting a per-feature
    standardiser. `drift(clip)` returns how far a candidate clip's average timbre
    sits from the reference centroid, expressed as a multiple of the reference's
    OWN internal spread — so a value near 1.0 is "as close as the reference is to
    itself", and large values mean the voice wandered.
    """

    def __init__(self, ref_audio: np.ndarray, sr: int = SR):
        from sklearn.preprocessing import StandardScaler

        feats = _window_features(ref_audio, sr)
        self._scaler = StandardScaler().fit(feats)
        z = self._scaler.transform(feats)
        self._centroid = z.mean(axis=0)
        # internal radius: typical distance of a reference window to the centroid.
        dists = np.linalg.norm(z - self._centroid, axis=1)
        self._radius = float(np.median(dists)) or 1.0

    def drift(self, clip_audio: np.ndarray, sr: int = SR) -> float:
        """Timbre distance of a clip to the reference voice, in units of the
        reference's internal radius. ~1 = indistinguishable; higher = drifted."""
        feats = _window_features(clip_audio, sr)
        z = self._scaler.transform(feats)
        return float(np.linalg.norm(z.mean(axis=0) - self._centroid) / self._radius)


def terminal_intonation_semitones(y: np.ndarray, sr: int = SR) -> Optional[float]:
    """Pitch of the clip's tail vs its body, in semitones. Positive = ends HIGHER
    (the "unresolved, resolution-never-comes" sound). None if not enough voiced
    pitch to judge."""
    import librosa

    f0, _, _ = librosa.pyin(y, sr=sr, fmin=70, fmax=400, frame_length=1024)
    voiced = f0[~np.isnan(f0)]
    if voiced.size < 8:
        return None
    body = float(np.median(voiced))
    tail = voiced[max(0, int(voiced.size * 0.78)) :]
    if tail.size < 3 or body <= 0:
        return None
    return float(12.0 * np.log2(float(np.median(tail)) / body))


# ---------------------------------------------------------------------------
# Text-based checks (require an ASR transcript)
# ---------------------------------------------------------------------------

_WORD_RE = re.compile(r"[a-z0-9']+")
# Numeral folding so ASR digits don't spuriously diverge from the spelled-out script.
# Whisper writes "500"/"85"/"90%"; the script says "five hundred"/"eighty-five"/
# "ninety percent". We collapse number-WORD runs to their integer ("five hundred" ->
# "500") and leave existing digit tokens alone, applied to BOTH sides, so the WER gate
# compares meaning not spelling. Real word errors (e.g. s04_06 "Oomon already checked"
# -> "I'm gonna check") still score high; the original miss was s04_02 "five hundred"
# == ASR "500" being counted as wrong.
_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: (i + 2) * 10 for i, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split())}
_SCALES = {"hundred": 100, "thousand": 1000}
_NUMWORDS = set(_UNITS) | set(_TENS) | set(_SCALES)


def _parse_number(words):
    """A run of number-words → int, or None if not a clean number phrase."""
    total = cur = 0
    seen = False
    for w in words:
        if w in _UNITS:
            cur += _UNITS[w]
        elif w in _TENS:
            cur += _TENS[w]
        elif w == "hundred":
            cur = (cur or 1) * 100
        elif w == "thousand":
            total += (cur or 1) * 1000
            cur = 0
        elif w == "and":
            continue
        else:
            return None
        seen = True
    return (total + cur) if seen else None


def _fold_numbers(tokens):
    """Replace maximal runs of number-words with the digit string of their value."""
    out, i, n = [], 0, len(tokens)
    while i < n:
        if tokens[i] in _NUMWORDS:
            j = i
            while j < n and (tokens[j] in _NUMWORDS or tokens[j] == "and"):
                j += 1
            run = tokens[i:j]
            while run and run[-1] == "and":  # don't swallow a trailing conjunction
                run.pop()
                j -= 1
            val = _parse_number(run)
            out.append(str(val) if val is not None else " ".join(run))
            i = j
        else:
            out.append(tokens[i])
            i += 1
    return out


# The brand name has no fixed spelling — the user pronounces it ~"oo-mon", and ASR
# variously hears Oomon/Umon/Uman/Oman/Ooman. All mean the brand, so they must not
# count as word errors. Canonicalised to "oomon".
_BRAND = {"oomon", "umon", "uman", "oman", "ooman", "oomons", "umons", "umon's", "oomon's"}


_NOT_ACRONYM = {"a", "i"}  # real words — never fold these into an acronym run


def _collapse_acronyms(tokens):
    """Merge runs of single letters into one token: 'c','v' -> 'cv'. Excludes the
    standalone words 'a'/'i' so the article in 'a C V' stays separate ('a','cv') rather
    than becoming 'acv'. (AI matches directly as 'ai' on both sides without folding.)"""
    out, i, n = [], 0, len(tokens)

    def is_letter(t):
        return len(t) == 1 and t.isalpha() and t not in _NOT_ACRONYM

    while i < n:
        if is_letter(tokens[i]):
            j = i
            while j < n and is_letter(tokens[j]):
                j += 1
            if j - i >= 2:
                out.append("".join(tokens[i:j]))
                i = j
                continue
        out.append(tokens[i])
        i += 1
    return out


def normalize_words(text: str) -> list[str]:
    """Lowercase → word tokens, folding number-words to digits, %/& to words, spelled
    acronyms together, and the brand to a canonical token — so WER and repeat detection
    compare on meaning not spelling. Applied to both the intended script and the ASR
    transcript."""
    t = text.lower().replace("%", " percent ").replace("&", " and ")
    toks = _collapse_acronyms(_fold_numbers(_WORD_RE.findall(t)))
    return ["oomon" if w in _BRAND else w for w in toks]


def word_error_rate(reference: str, hypothesis: str) -> float:
    """Levenshtein WER between intended text and ASR transcript. Lenient by design
    — ASR is imperfect, so only egregiously mangled clips should cross a 0.4+ gate."""
    r, h = normalize_words(reference), normalize_words(hypothesis)
    if not r:
        return 0.0 if not h else 1.0
    # classic DP edit distance over word lists
    prev = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        cur = [i]
        for j, hw in enumerate(h, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (rw != hw)))
        prev = cur
    return prev[-1] / len(r)


def find_repeated_ngram(text: str, min_n: int = 3, max_n: int = 8) -> Optional[str]:
    """Detect a back-to-back repeated phrase (the 'tail echoed into the next
    sentence' artifact). Returns the repeated phrase, or None. Scans longest-first
    so it reports the most significant repeat."""
    w = normalize_words(text)
    for n in range(min(max_n, len(w) // 2), min_n - 1, -1):
        for i in range(len(w) - 2 * n + 1):
            if w[i : i + n] == w[i + n : i + 2 * n]:
                return " ".join(w[i : i + n])
    return None


# ---------------------------------------------------------------------------
# ASR backend (optional — graceful if faster-whisper is absent)
# ---------------------------------------------------------------------------

_ASR_MODEL = None
_ASR_TRIED = False


def get_asr():
    """Lazily load a small faster-whisper model (CPU/int8), memoized. Returns None
    if faster-whisper is not installed so the pipeline degrades to acoustic-only QC."""
    global _ASR_MODEL, _ASR_TRIED
    if _ASR_TRIED:
        return _ASR_MODEL
    _ASR_TRIED = True
    try:
        from faster_whisper import WhisperModel

        _ASR_MODEL = WhisperModel("base.en", device="cpu", compute_type="int8")
    except Exception:
        _ASR_MODEL = None
    return _ASR_MODEL


def transcribe(audio: np.ndarray, sr: int = SR) -> Optional[str]:
    """ASR transcript of a clip, or None if no backend. Resamples to 16 kHz which
    is what Whisper expects."""
    model = get_asr()
    if model is None:
        return None
    import librosa

    a16 = librosa.resample(np.asarray(audio, dtype=np.float32), orig_sr=sr, target_sr=16_000)
    segments, _ = model.transcribe(a16, language="en", beam_size=1)
    return " ".join(seg.text for seg in segments).strip()


def _words_from_segments(segments) -> list[dict]:
    """Flatten faster-whisper segments (produced with word_timestamps=True) into a list of
    {word, start, end} dicts in spoken order. Pure — no model, no IO — so the alignment
    reshaping is unit-testable with fake segments (see test_voiceover_qc.py).

    `start`/`end` are seconds from clip start, rounded to millisecond precision. Whisper
    emits each word token with a leading space, so we strip it. A segment whose `.words`
    is falsy (alignment disabled, or a silence-only segment) contributes nothing."""
    out: list[dict] = []
    for seg in segments:
        for w in (getattr(seg, "words", None) or []):
            out.append({"word": w.word.strip(),
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3)})
    return out


def word_timestamps(audio: np.ndarray, sr: int = SR) -> list[dict]:
    """Per-word start/end times (seconds) for a clip, or [] if no ASR backend.

    Mirrors `transcribe` but turns on faster-whisper's word alignment so a caller can
    synchronize a visual reader to the spoken audio — this is exactly the data Splitter's
    'karaoke' (mode B) reader needs, surfaced by the playground's POST /api/speak. Resamples
    to 16 kHz (what Whisper expects). Returns [{word, start, end}, ...]; English only, which
    matches the base model's single supported language."""
    model = get_asr()
    if model is None:
        return []
    import librosa

    a16 = librosa.resample(np.asarray(audio, dtype=np.float32), orig_sr=sr, target_sr=16_000)
    segments, _ = model.transcribe(a16, language="en", beam_size=1, word_timestamps=True)
    return _words_from_segments(segments)


# ---------------------------------------------------------------------------
# Aggregate verdict
# ---------------------------------------------------------------------------


@dataclass
class Check:
    """One QC verdict on one clip. `ok` gates the retry loop; the rest is recorded
    in the manifest so every accept/reject is auditable."""

    ok: bool
    drift: Optional[float] = None
    terminal_st: Optional[float] = None
    wer: Optional[float] = None
    repeat: Optional[str] = None
    transcript: Optional[str] = None
    reasons: list[str] = field(default_factory=list)


def evaluate(
    audio: np.ndarray,
    intended_text: str,
    speaker_ref: SpeakerReference,
    sr: int = SR,
    *,
    max_drift: float = 2.5,
    max_terminal_st: float = 1.5,
    max_wer: float = 0.45,
) -> Check:
    """Run every QC check on a clip and return a single verdict.

    Thresholds are deliberately lenient (catch the egregious, not the marginal):
      max_drift 2.5      — 2.5× the reference's own internal timbre spread
      max_terminal_st 1.5— allow mild upspeak, reject clear unresolved rises
      max_wer 0.45       — only flag badly mangled speech (ASR is itself noisy)
    """
    reasons: list[str] = []

    drift = speaker_ref.drift(audio, sr)
    if drift > max_drift:
        reasons.append(f"voice drift {drift:.2f}>{max_drift} (sounds like a different voice)")

    term = terminal_intonation_semitones(audio, sr)
    if term is not None and term > max_terminal_st:
        reasons.append(f"rising ending +{term:.1f}st (unresolved)")

    transcript = transcribe(audio, sr)
    wer = repeat = None
    if transcript is not None:
        wer = word_error_rate(intended_text, transcript)
        if wer > max_wer:
            reasons.append(f"word error {wer:.0%}>{max_wer:.0%} (illegible/wrong words)")
        repeat = find_repeated_ngram(transcript)
        if repeat:
            reasons.append(f"repeated phrase {repeat!r}")

    return Check(
        ok=not reasons,
        drift=round(drift, 2),
        terminal_st=round(term, 2) if term is not None else None,
        wer=round(wer, 3) if wer is not None else None,
        repeat=repeat,
        transcript=transcript,
        reasons=reasons,
    )
