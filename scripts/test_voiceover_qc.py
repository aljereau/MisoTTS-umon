"""Fast, model-free tests for the voiceover QC gate (scripts/voiceover_qc.py).

These lock the *logic* of each check with synthetic inputs so we can trust the gate
before spending hours of CPU generation behind it. No TTS model, no ASR download —
runs in a few seconds.

Run:  .venv/bin/python scripts/test_voiceover_qc.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voiceover_qc as qc

SR = qc.SR
FAILS = []


def check(name, cond, detail=""):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    if not cond:
        FAILS.append(name)


def synth(f0_curve, dur=2.0, n_harm=8, timbre=0.7, seed=0):
    """A crude voiced-speech-like signal: harmonics of a (possibly time-varying)
    f0, with `timbre` shaping the harmonic rolloff so we can fake 'different voices'."""
    rng = np.random.default_rng(seed)
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    curve = np.atleast_1d(f0_curve).astype(float)
    f0 = np.interp(np.linspace(0, 1, t.size), np.linspace(0, 1, curve.size), curve)
    phase = 2 * np.pi * np.cumsum(f0) / SR
    y = sum((timbre ** h) * np.sin(h * phase) / h for h in range(1, n_harm + 1))
    y += 0.001 * rng.standard_normal(t.size)
    return (y / np.max(np.abs(y))).astype(np.float32)


# --- word_error_rate ---------------------------------------------------------
print("word_error_rate:")
check("identical → 0", qc.word_error_rate("the cat sat", "the cat sat") == 0.0)
check("one deletion in three → 1/3", abs(qc.word_error_rate("the cat sat", "the cat")) - 1 / 3 < 1e-9)
check("empty ref, empty hyp → 0", qc.word_error_rate("", "") == 0.0)
check("numeral folding '85'~'eighty five' → 0",
      qc.word_error_rate("it is eighty five percent", "it is 85 percent") == 0.0,
      f"wer={qc.word_error_rate('it is eighty five percent', 'it is 85 percent'):.2f}")
check("multi-word 'five hundred' folds to '500'",
      qc.normalize_words("five hundred people") == ["500", "people"],
      repr(qc.normalize_words("five hundred people")))
check("real word-swap still scores high",
      qc.word_error_rate("Oomon already checked who's free", "I'm gonna check if it's free") > 0.45,
      f"wer={qc.word_error_rate(chr(34)+'Oomon already checked'+chr(34), 'gonna check'):.2f}")
check("brand variants count as correct",
      qc.word_error_rate("when a recruiter logs into Oomon", "when a recruiter logs into Uman") == 0.0,
      f"wer={qc.word_error_rate('logs into Oomon', 'logs into Uman'):.2f}")
check("'AI' matches 'AI' directly", qc.normalize_words("Run AI Matching") == ["run", "ai", "matching"])
check("'C.V.' folds to 'cv'", qc.normalize_words("a C.V. ready") == ["a", "cv", "ready"],
      repr(qc.normalize_words("a C.V. ready")))
check("'C V' == 'CV', article kept", qc.normalize_words("tailor a CV") == qc.normalize_words("tailor a C V")
      == ["tailor", "a", "cv"], repr(qc.normalize_words("tailor a C V")))
check("percent symbol folded",
      qc.normalize_words("ninety percent") == qc.normalize_words("90%")[:1] + ["percent"] or
      "percent" in qc.normalize_words("90%"))

# --- find_repeated_ngram -----------------------------------------------------
print("find_repeated_ngram:")
check("detects back-to-back repeat",
      qc.find_repeated_ngram("we ship the product we ship the product now") == "we ship the product",
      repr(qc.find_repeated_ngram("we ship the product we ship the product now")))
check("no repeat → None", qc.find_repeated_ngram("the quick brown fox jumps") is None)

# --- terminal_intonation_semitones -------------------------------------------
print("terminal_intonation_semitones:")
rising = qc.terminal_intonation_semitones(synth([150, 150, 150, 230], seed=1))
falling = qc.terminal_intonation_semitones(synth([150, 150, 150, 105], seed=2))
check("rising tail → positive st", rising is not None and rising > 1.0, f"+{rising}")
check("falling tail → negative st", falling is not None and falling < 0.0, f"{falling}")

# --- SpeakerReference.drift --------------------------------------------------
# Reference has natural pitch variation (like real speech) so its internal radius is
# non-degenerate. The "same voice" clip is drawn from the same timbre+pitch range.
print("SpeakerReference.drift:")
REF_CURVE = [140, 158, 146, 162, 150, 144]
ref = synth(REF_CURVE, dur=6.0, n_harm=8, timbre=0.7, seed=10)
spk = qc.SpeakerReference(ref)
same = spk.drift(synth([148, 152, 145, 150], dur=3.0, n_harm=8, timbre=0.7, seed=11))   # same 'voice'
diff = spk.drift(synth([250, 260, 255, 248], dur=3.0, n_harm=3, timbre=0.35, seed=12))  # diff timbre+pitch
check("same-voice drift < different-voice drift", same < diff, f"same={same:.2f} diff={diff:.2f}")
check("same-voice drift within gate (2.5)", same < 2.5, f"same={same:.2f}")

# --- word_timestamps / _words_from_segments (model-free) ---------------------
# word_timestamps() itself needs faster-whisper, but the *reshaping* of aligned
# segments into [{word,start,end}] is pure — that's the behavior we lock here. We fake
# faster-whisper's shape: a segment exposes `.words`, a list of objects with .word
# (leading-space-prefixed, as the tokenizer emits) / .start / .end (seconds).
print("word_timestamps:")
from types import SimpleNamespace as _NS


def _w(word, start, end):
    return _NS(word=word, start=start, end=end)


_segs = [_NS(words=[_w(" Hello", 0.0, 0.42), _w(" world", 0.42, 0.88)]),
         _NS(words=[_w(" again", 0.90, 1.311111)])]
_flat = qc._words_from_segments(_segs)
check("flattens segments into words in spoken order",
      [d["word"] for d in _flat] == ["Hello", "world", "again"], repr(_flat))
check("strips whisper's leading space", all(not d["word"].startswith(" ") for d in _flat))
check("carries start/end seconds, rounded to ms",
      _flat[0] == {"word": "Hello", "start": 0.0, "end": 0.42} and _flat[2]["end"] == 1.311,
      repr(_flat[2]))
check("empty segment list -> []", qc._words_from_segments([]) == [])
check("segment with words=None contributes nothing",
      qc._words_from_segments([_NS(words=None)]) == [])
qc._ASR_TRIED, qc._ASR_MODEL = True, None  # force ASR-absent path for determinism
check("word_timestamps returns [] when no ASR backend",
      qc.word_timestamps(synth([150, 150, 150, 150], dur=1.0)) == [])

# --- evaluate aggregate (no ASR needed: drift+pitch only when ASR absent) -----
print("evaluate (aggregate):")
good = qc.SpeakerReference(synth(REF_CURVE, dur=6.0, n_harm=8, timbre=0.7, seed=20))
qc._ASR_TRIED, qc._ASR_MODEL = True, None  # force ASR-absent path for determinism
# clean = same timbre/pitch range, mild falling tail
res = qc.evaluate(synth([150, 150, 148, 132], dur=3.0, n_harm=8, timbre=0.7, seed=21), "anything", good)
check("clean clip passes drift+pitch", res.ok, f"drift={res.drift} term={res.terminal_st} reasons={res.reasons}")
# bad = different timbre AND rising tail
bad = qc.evaluate(synth([150, 150, 150, 260], dur=3.0, n_harm=3, timbre=0.3, seed=22), "anything", good)
check("drifted+rising clip flagged", not bad.ok, f"reasons={bad.reasons}")

print()
if FAILS:
    print(f"FAILED: {len(FAILS)} -> {FAILS}")
    sys.exit(1)
print("ALL QC TESTS PASSED")
