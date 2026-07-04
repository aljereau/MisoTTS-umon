"""MisoTTS voiceover generator — rolling-context + QC-gated (the "lively" rebuild).

WHY THIS EXISTS
---------------
The first overnight job (`$CLAUDE_JOB_DIR/tmp/gen_voiceover.py`) generated each of the
52 sentences INDEPENDENTLY, conditioned only on the reference clip, at temperature 0.9,
and validated only loudness/length. Measured result: the voice drifted between clips
(clips clustered into 2+ distinct timbres), ~21% of clips ended on an unresolved rising
pitch, and repeated-tail/slur artifacts slipped through because nothing checked the words.

This rebuild fixes the *method*, not just the knobs:
  * ROLLING SLIDING-WINDOW CONTEXT — each sentence is conditioned on the reference voice
    PLUS the last N accepted sentences, so timbre and pitch register carry forward and
    endings resolve. The reference is always present as an identity anchor.
  * COOLER SAMPLING — temperature ~0.75 (lively-but-controlled), tunable.
  * A REAL QC GATE (scripts/voiceover_qc.py) — timbre drift vs the reference, terminal
    intonation, ASR word-accuracy, and repeated-phrase detection; auto-retry on failure.
    A rejected take NEVER becomes the anchor for the next sentence.

Output goes to output/voiceover_lively/ — the original output/voiceover/ is left untouched
as a backup. Per-clip audio is watermarked by generate(); full-file watermark VERIFY is
skipped by default (it is O(samples·phases) on CPU — the first run wasted ~5h on it and it
returns False anyway because the assembled patchwork isn't one continuous stream).

Usage:
  .venv/bin/python scripts/generate_voiceover.py --scene 1 --no-assemble   # validate slice
  .venv/bin/python scripts/generate_voiceover.py                           # full run
"""
import argparse
import fnmatch
import glob
import json
import os
import re
import sys
import time

os.environ["NO_TORCH_COMPILE"] = "1"
os.environ.setdefault("HF_HUB_ETAG_TIMEOUT", "60")
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "60")

import numpy as np
import torch
import torchaudio

REPO = "/home/aljereau/git/MisoTTS-umon"
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "scripts"))

REF_WAV = f"{REPO}/reference.wav"
OUTDIR = f"{REPO}/output/voiceover_lively"
SENT_DIR = f"{OUTDIR}/sentences"
SCENE_DIR = f"{OUTDIR}/scenes"

# Reference transcript — must match reference.wav's spoken content. "Umon" is written
# "Oomon" to match the pronunciation the model produces.
REF_TEXT = (
    "If you run a staffing agency, your real asset isn't your job board. "
    "It's your people. The contractors and candidates you already know. "
    "The problem is, when a client sends over a vacancy, finding the right "
    "three out of five hundred is a memory game. You're scrolling spreadsheets, "
    "half-remembering who's good at what, who's free, who's nearby. "
    "Let me show you how Oomon turns that into about ten seconds of work."
)

# (id, scene, scene_title, text) — the approved 52-line script.
SENTENCES = [
    ("s01_01", 1, "The problem", "If you run a staffing agency, your real asset isn't your job board."),
    ("s01_02", 1, "The problem", "It's your people, the contractors and candidates you already know."),
    ("s01_03", 1, "The problem", "The problem is, when a client sends over a vacancy, finding the right three out of five hundred is a memory game."),
    ("s01_04", 1, "The problem", "You're scrolling spreadsheets, half-remembering who's good at what, who's free, who's nearby."),
    ("s01_05", 1, "The problem", "Let me show you how Oomon turns that into about ten seconds of work."),
    ("s02_01", 2, "Open the vacancy", "Here's a live vacancy from one of our clients."),
    ("s02_02", 2, "Open the vacancy", "Senior React developer, starts next month."),
    ("s02_03", 2, "Open the vacancy", "It's got everything a real brief has. Must-have skills, nice-to-haves, certifications, languages, a start date, a location."),
    ("s02_04", 2, "Open the vacancy", "I'm going to open the Matches tab."),
    ("s03_01", 3, "Run it", "First time on a vacancy, Oomon asks if you want to run it."),
    ("s03_02", 3, "Run it", "So I hit Run A.I. Matching."),
    ("s03_03", 3, "Run it", "And while that's working, here's what's actually happening under the hood, because this is the part that matters."),
    ("s03_04", 3, "Run it", "Oomon isn't keyword-matching."),
    ("s03_05", 3, "Run it", "It reads the whole vacancy and compares it against every person in your pool."),
    ("s03_06", 3, "Run it", "It scores them on skills, certifications, languages, availability, and location."),
    ("s03_07", 3, "Run it", "Then it does one more thing most tools skip."),
    ("s03_08", 3, "Run it", "It reads each top candidate the way a recruiter would, and weighs that judgment at sixty percent of the final score."),
    ("s03_09", 3, "Run it", "So the number you get is math you can audit, plus a human-style read on top."),
    ("s04_01", 4, "The results", "Ten seconds."),
    ("s04_02", 4, "The results", "Five hundred people down to a ranked shortlist."),
    ("s04_03", 4, "The results", "Every candidate gets a score and a tier."),
    ("s04_04", 4, "The results", "Excellent is eighty-five and up, then Strong, Moderate, and Weak. Colour-coded, so you can read the page at a glance."),
    ("s04_05", 4, "The results", "And notice the two tabs up top, Available and Unavailable."),
    ("s04_06", 4, "The results", "Oomon already checked who's actually free by the start date."),
    ("s04_07", 4, "The results", "Someone who frees up in two weeks shows as Planned, available from the seventh, instead of being silently dropped."),
    ("s04_08", 4, "The results", "You decide if that's worth waiting for."),
    ("s05_01", 5, "Open a card", "Now the part recruiters love."),
    ("s05_02", 5, "Open a card", "I'll open Sarah's card."),
    ("s05_03", 5, "Open a card", "This isn't a black-box score."),
    ("s05_04", 5, "Open a card", "Oomon shows the receipts."),
    ("s05_05", 5, "Open a card", "Skills match, ninety percent. Here's what she has, and here's the one she's missing."),
    ("s05_06", 5, "Open a card", "Look at this. It caught TypeScript from her JavaScript experience, even though she never listed it."),
    ("s05_07", 5, "Open a card", "Certifications, languages, availability, location. Each one scored, each one explained."),
    ("s06_01", 6, "Highlights, concerns, fit", "Underneath, Oomon gives you the recruiter summary."),
    ("s06_02", 6, "Highlights, concerns, fit", "Highlights, why she's strong."),
    ("s06_03", 6, "Highlights, concerns, fit", "Concerns, where the gaps are, so you're never blindsided on the client call."),
    ("s06_04", 6, "Highlights, concerns, fit", "And this one's important to us. If a candidate has a note, say they need standing breaks for a back issue, Oomon doesn't quietly down-rank them for it."),
    ("s06_05", 6, "Highlights, concerns, fit", "It gives you a clear verdict."),
    ("s06_06", 6, "Highlights, concerns, fit", "No conflict, accommodation may be needed, or likely conflict, with the reasoning."),
    ("s06_07", 6, "Highlights, concerns, fit", "Fairer for the candidate, and it keeps you compliant."),
    ("s07_01", 7, "Act on it", "From here you act, without leaving the page."),
    ("s07_02", 7, "Act on it", "Open the full profile."),
    ("s07_03", 7, "Act on it", "Tailor a C.V., where Oomon rewrites her C.V. to speak directly to this vacancy, ready to send to the client."),
    ("s07_04", 7, "Act on it", "Or add her straight to your pitch list."),
    ("s07_05", 7, "Act on it", "I'll pitch my top three."),
    ("s07_06", 7, "Act on it", "That's my shortlist built."),
    ("s07_07", 7, "Act on it", "Those three are now ready to present, with tailored C.V.s, in the time it used to take to open the spreadsheet."),
    ("s08_01", 8, "Re-run / close", "And if the client changes the brief, you don't start over."),
    ("s08_02", 8, "Re-run / close", "Edit the vacancy, hit re-run, and Oomon re-ranks everyone against the new requirements in seconds."),
    ("s08_03", 8, "Re-run / close", "It even logs who ran it and when, so the whole team stays in sync."),
    ("s08_04", 8, "Re-run / close", "That's matching in Oomon."),
    ("s08_05", 8, "Re-run / close", "Your pool, ranked, explained, and shortlist-ready, before the coffee's cold."),
]


# --- one-full-sentence-per-take + phonetic rewrites -------------------------
# Each generation must be a COMPLETE sentence (never a cut-up fragment), and the script
# is written phonetically so the model pronounces tricky tokens. Removing the
# abbreviation periods (A.I./C.V.) also stops them faking sentence boundaries on split.
# Brand "Oomon" is kept — the model says it the way the reference does.
PHONETIC = [("A.I.", "AI"), ("C.V.s", "CVs"), ("C.V.", "CV")]


def _phonetic(text):
    for a, b in PHONETIC:
        text = text.replace(a, b)
    return text


def build_one_sentence_units(rows):
    """Expand each script line into one or more COMPLETE sentences (one per take)."""
    units = []
    for sid, scene, title, text in rows:
        parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", _phonetic(text).strip()) if p.strip()]
        if len(parts) == 1:
            units.append((sid, scene, title, parts[0]))
        else:
            for k, p in enumerate(parts):
                units.append((f"{sid}{chr(ord('a') + k)}", scene, title, p))
    return units


SENTENCES = build_one_sentence_units(SENTENCES)


def log(stage, **kw):
    """Structured one-line log at every IO/decision boundary (LOGS rule)."""
    fields = " ".join(f"{k}={v}" for k, v in kw.items())
    print(f"[{time.strftime('%H:%M:%S')}] {stage:14s} {fields}", flush=True)


# --- tokenizer mirror (ungated, byte-identical Llama-3.2) --------------------
import generator as generator_mod  # noqa: E402
from transformers import AutoTokenizer  # noqa: E402
from tokenizers.processors import TemplateProcessing  # noqa: E402


def _mirror_tokenizer():
    tok = AutoTokenizer.from_pretrained("unsloth/Llama-3.2-1B")
    bos, eos = tok.bos_token, tok.eos_token
    tok._tokenizer.post_processor = TemplateProcessing(
        single=f"{bos}:0 $A:0 {eos}:0",
        pair=f"{bos}:0 $A:0 {eos}:0 {bos}:1 $B:1 {eos}:1",
        special_tokens=[(bos, tok.bos_token_id), (eos, tok.eos_token_id)],
    )
    return tok


generator_mod.load_llama3_tokenizer = _mirror_tokenizer
from generator import Segment, load_miso_8b  # noqa: E402
import voiceover_qc as qc  # noqa: E402

SR = 24_000  # overwritten with gen.sample_rate after load


# --- audio helpers (trim/normalize reused from the original driver) ----------
def _rms(x):
    return float(x.pow(2).mean().sqrt()) if x.numel() else 0.0


def _peak(x):
    return float(x.abs().max()) if x.numel() else 0.0


def trim_silence(x, pad_ms=70, ratio=0.02):
    if x.numel() == 0:
        return x
    pk = _peak(x)
    if pk <= 0:
        return x
    thr = max(pk * ratio, 0.003)
    idx = (x.abs() > thr).nonzero().flatten()
    if idx.numel() == 0:
        return x
    pad = int(SR * pad_ms / 1000)
    a = max(0, int(idx[0]) - pad)
    b = min(x.shape[0], int(idx[-1]) + pad)
    return x[a:b].clone()


def normalize_loudness(x, target=0.07, ceiling=0.95):
    r = _rms(x)
    if r < 1e-6:
        return x
    g = target / r
    if _peak(x) * g > ceiling:
        g = ceiling / _peak(x)
    return x * g


def post_process(audio):
    """Trim leading/trailing silence then RMS-normalize — the artifact the listener
    hears AND the audio the QC judges AND the audio that anchors the next sentence."""
    return normalize_loudness(trim_silence(audio.squeeze()))


def to_np(t):
    """torch 1-D tensor → float32 numpy for the QC gate."""
    a = t.detach().cpu().squeeze().float().numpy()
    assert a.ndim == 1, f"expected mono 1-D audio, got shape {a.shape}"
    return a


# --- content-keyed memoization of context segment tokenization ---------------
class WindowCache:
    """Memoizes `Generator._tokenize_segment` (the expensive Mimi-encode of context
    audio) by a STABLE string key attached to each Segment. The original driver used
    an id()-keyed cache, which is unsafe with a rolling window (object ids get reused).
    Here the reference is keyed "__ref__" (encoded once, ever) and each accepted clip
    is keyed by its sentence id (encoded once while it sits in the window, then evicted).
    """

    def __init__(self, gen):
        self.store = {}
        self._orig = gen._tokenize_segment
        gen._tokenize_segment = self._patched

    def _patched(self, segment):
        key = getattr(segment, "_cache_key", None)
        if key is None:
            return self._orig(segment)
        if key not in self.store:
            self.store[key] = self._orig(segment)
        return self.store[key]

    def evict_all_except(self, keep):
        for k in list(self.store):
            if k not in keep:
                del self.store[k]


def keyed_segment(speaker, text, audio, key):
    seg = Segment(speaker=speaker, text=text, audio=audio)
    seg._cache_key = key  # plain dataclass → attribute assignment is allowed
    return seg


def severity(check):
    """Total badness of a QC verdict, for picking the 'least bad' take when all
    attempts fail. Weighted so wrong words and lost voice identity dominate."""
    s = 0.0
    if check.drift is not None:
        s += max(0.0, check.drift - 2.5) * 2.0
    if check.terminal_st is not None:
        s += max(0.0, check.terminal_st - 1.5) * 1.0
    if check.wer is not None:
        s += max(0.0, check.wer - 0.45) * 3.0
    if check.repeat:
        s += 1.0
    return s


def generate_one(gen, sid, text, speaker_ref, context, max_ms, args, base_seed):
    """Generate one sentence, QC-gated with up to `args.attempts` retries on fresh
    seeds. Returns (processed_audio_tensor, Check, meta). If every attempt fails the
    gate, returns the least-bad take (and meta['accepted'] is False)."""
    candidates = []
    for attempt in range(args.attempts):
        seed = base_seed + attempt * 9173
        torch.manual_seed(seed)
        t0 = time.time()
        try:
            raw = gen.generate(
                text=text, speaker=0, context=context,
                max_audio_length_ms=max_ms, temperature=args.temperature, topk=args.topk,
            ).cpu()
        except Exception as e:  # generation can OOM/raise; log and try next seed
            log("gen.error", sid=sid, attempt=attempt, err=f"{type(e).__name__}:{e}")
            continue
        proc = post_process(raw)
        check = qc.evaluate(
            to_np(proc), text, speaker_ref,
            max_drift=args.max_drift, max_terminal_st=args.max_terminal_st, max_wer=args.max_wer,
        )
        dur = proc.shape[0] / SR
        log(
            "qc", sid=sid, attempt=attempt, seed=seed, dur=round(dur, 2),
            drift=check.drift, term=check.terminal_st, wer=check.wer,
            repeat=bool(check.repeat), ok=check.ok, secs=round(time.time() - t0, 0),
        )
        meta = dict(seed=seed, attempt=attempt, dur=round(dur, 2),
                    rms=round(_rms(proc), 4), peak=round(_peak(proc), 3))
        candidates.append((check, proc, meta))
        if check.ok:
            return proc, check, {**meta, "accepted": True, "attempts_used": attempt + 1}
    # all attempts failed the gate → keep the least-bad take, flag for review
    check, proc, meta = min(candidates, key=lambda c: severity(c[0]))
    log("qc.best_of_failed", sid=sid, seed=meta["seed"], severity=round(severity(check), 2),
        reasons="|".join(check.reasons))
    return proc, check, {**meta, "accepted": False, "attempts_used": args.attempts}


def select_sentences(args):
    if args.only:
        return [s for s in SENTENCES if fnmatch.fnmatch(s[0], args.only)]
    if args.scene is not None:
        return [s for s in SENTENCES if s[1] == args.scene]
    return list(SENTENCES)


def assemble(processed, picked, manifest, args):
    """Stitch accepted clips into per-scene files (0.35s gaps) and the full VO
    (0.8s gaps). Assembles only what is present in `processed`."""
    gap_in = torch.zeros(int(SR * 0.35))
    gap_sc = torch.zeros(int(SR * 0.80))
    scenes = {}
    for sid, scene, title, text in picked:
        if sid in processed:
            scenes.setdefault(scene, []).append(sid)
    scene_wavs = {}
    for sc in sorted(scenes):
        parts = []
        for i, sid in enumerate(scenes[sc]):
            if i:
                parts.append(gap_in)
            parts.append(processed[sid])
        w = torch.cat(parts)
        scene_wavs[sc] = w
        torchaudio.save(f"{SCENE_DIR}/scene_{sc}.wav", w.unsqueeze(0), SR)
        log("assemble.scene", scene=sc, lines=len(scenes[sc]), dur=round(w.shape[0] / SR, 1))
    if not scene_wavs:
        return 0.0
    full_parts = []
    for i, sc in enumerate(sorted(scene_wavs)):
        if i:
            full_parts.append(gap_sc)
        full_parts.append(scene_wavs[sc])
    full = torch.cat(full_parts)
    torchaudio.save(f"{OUTDIR}/voiceover_full.wav", full.unsqueeze(0), SR)
    full_dur = full.shape[0] / SR
    log("assemble.full", dur=round(full_dur, 1))
    return full_dur


def main():
    global SR
    ap = argparse.ArgumentParser(description="MisoTTS rolling-context QC-gated voiceover")
    ap.add_argument("--scene", type=int, default=None, help="generate only this scene number")
    ap.add_argument("--only", type=str, default=None, help="glob on sentence id, e.g. 's01_*'")
    ap.add_argument("--ref", default=f"{REPO}/reference_lively.wav", help="reference voice clip")
    ap.add_argument("--ref-text-file", default=f"{REPO}/reference_lively.txt", dest="ref_text_file",
                    help="transcript of the reference clip")
    ap.add_argument("--ref-seconds", type=float, default=0.0,
                    help="trim reference to N seconds (0=full; trimming risks text/audio misalignment)")
    ap.add_argument("--temperature", type=float, default=0.75)
    ap.add_argument("--topk", type=int, default=40)
    ap.add_argument("--attempts", type=int, default=5)
    ap.add_argument("--seed-offset", type=int, default=0, dest="seed_offset",
                    help="shift the seed schedule (use on re-passes to get fresh takes)")
    ap.add_argument("--max-drift", type=float, default=3.2, dest="max_drift")
    ap.add_argument("--max-terminal-st", type=float, default=1.5, dest="max_terminal_st")
    ap.add_argument("--max-wer", type=float, default=0.4, dest="max_wer")
    ap.add_argument("--window-max", type=int, default=2, dest="window_max")
    ap.add_argument("--window-max-seconds", type=float, default=16.0, dest="window_max_seconds")
    ap.add_argument("--no-assemble", action="store_true")
    ap.add_argument("--force", action="store_true", help="regenerate even if the .wav exists")
    ap.add_argument("--no-resume", action="store_true", help="do not skip/reuse existing clips")
    args = ap.parse_args()

    os.makedirs(SENT_DIR, exist_ok=True)
    os.makedirs(SCENE_DIR, exist_ok=True)
    picked = select_sentences(args)
    log("config", n=len(picked), temp=args.temperature, topk=args.topk, attempts=args.attempts,
        max_drift=args.max_drift, max_term=args.max_terminal_st, max_wer=args.max_wer,
        window=args.window_max, ref_s=args.ref_seconds or "full")

    log("model.load", device="cpu", dtype="float32")
    t0 = time.time()
    gen = load_miso_8b(device="cpu", model_path_or_repo_id="MisoLabs/MisoTTS", dtype=torch.float32)
    SR = gen.sample_rate
    log("model.ready", secs=round(time.time() - t0, 0), sr=SR)

    # reference voice (defaults to the lively re-recorded reference)
    ref_text = open(args.ref_text_file).read().strip() if args.ref_text_file else REF_TEXT
    ref, sr = torchaudio.load(args.ref)
    ref = ref.mean(dim=0)
    if sr != SR:
        ref = torchaudio.functional.resample(ref, sr, SR)
    if args.ref_seconds and args.ref_seconds > 0:
        ref = ref[: int(args.ref_seconds * SR)]
    ref_seg = keyed_segment(0, ref_text, ref, "__ref__")
    speaker_ref = qc.SpeakerReference(to_np(ref))
    log("ref.ready", path=os.path.basename(args.ref), seconds=round(ref.shape[0] / SR, 1),
        asr=("on" if qc.get_asr() else "OFF"))

    cache = WindowCache(gen)

    window = []  # list of {sid, seg, secs} — ACCEPTED clips only
    processed = {}  # sid -> processed tensor (for assembly)
    manifest = []
    run_t0 = time.time()

    for gi, (sid, scene, title, text) in enumerate(picked, 1):
        out = f"{SENT_DIR}/{sid}.wav"

        # resume: reuse an already-generated clip and re-seat it in the window
        if os.path.exists(out) and not args.force and not args.no_resume:
            w, _ = torchaudio.load(out)
            w = w.mean(dim=0)
            processed[sid] = w
            window.append({"sid": sid, "seg": keyed_segment(0, text, w, sid), "secs": w.shape[0] / SR})
            while len(window) > args.window_max or sum(x["secs"] for x in window) > args.window_max_seconds:
                window.pop(0)
            cache.evict_all_except({"__ref__"} | {x["sid"] for x in window})
            manifest.append(dict(id=sid, scene=scene, scene_title=title, text=text,
                                 file=f"sentences/{sid}.wav", status="reused",
                                 duration_s=round(w.shape[0] / SR, 2)))
            log("reuse", sid=sid, dur=round(w.shape[0] / SR, 2))
            continue

        words = len(text.split())
        expected = max(1.5, words / 2.2)
        max_ms = int(min(20_000, max(4_000, (expected * 1.6 + 2.0) * 1000)))
        context = [ref_seg] + [x["seg"] for x in window]
        anchored_on = [x["sid"] for x in window]
        log("sentence", idx=f"{gi}/{len(picked)}", sid=sid, words=words,
            cap_s=round(max_ms / 1000, 1), anchored_on=",".join(anchored_on) or "ref-only")

        proc, check, meta = generate_one(gen, sid, text, speaker_ref, context, max_ms, args,
                                         base_seed=7000 + gi * 7 + args.seed_offset)
        torchaudio.save(out, proc.unsqueeze(0), SR)
        processed[sid] = proc

        # only ACCEPTED clips anchor the next sentence (rejected never poison the chain)
        if meta["accepted"]:
            window.append({"sid": sid, "seg": keyed_segment(0, text, proc, sid),
                           "secs": proc.shape[0] / SR})
            while len(window) > args.window_max or sum(x["secs"] for x in window) > args.window_max_seconds:
                window.pop(0)
        cache.evict_all_except({"__ref__"} | {x["sid"] for x in window})

        manifest.append(dict(
            id=sid, scene=scene, scene_title=title, text=text, file=f"sentences/{sid}.wav",
            status="ok" if meta["accepted"] else "best_of_failed",
            accepted=meta["accepted"], attempts_used=meta["attempts_used"], seed=meta["seed"],
            duration_s=meta["dur"], rms=meta["rms"], peak=meta["peak"], anchored_on=anchored_on,
            needs_review=not meta["accepted"],
            qc=dict(ok=check.ok, drift=check.drift, terminal_st=check.terminal_st, wer=check.wer,
                    repeat=check.repeat, severity=round(severity(check), 2),
                    reasons=check.reasons, transcript=check.transcript),
        ))
        log("saved", sid=sid, status=("ok" if meta["accepted"] else "REVIEW"),
            dur=meta["dur"], elapsed_min=round((time.time() - run_t0) / 60, 1))

    full_dur = 0.0
    if not args.no_assemble:
        full_dur = assemble(processed, picked, manifest, args)

    review = [m["id"] for m in manifest if m.get("needs_review")]
    meta = dict(
        settings=dict(temperature=args.temperature, topk=args.topk, attempts=args.attempts,
                      ref_seconds=args.ref_seconds or "full", window_max=args.window_max,
                      window_max_seconds=args.window_max_seconds, dtype="float32", device="cpu",
                      qc=dict(max_drift=args.max_drift, max_terminal_st=args.max_terminal_st,
                              max_wer=args.max_wer),
                      tokenizer="unsloth/Llama-3.2-1B (mirror)", reference=os.path.basename(args.ref),
                      asr=("base.en" if qc.get_asr() else None)),
        total=len(picked), accepted=sum(1 for m in manifest if m.get("accepted")),
        needs_review=review, full_duration_s=round(full_dur, 1),
        generated_minutes=round((time.time() - run_t0) / 60, 1), sentences=manifest,
    )
    mpath = f"{OUTDIR}/manifest_{args.scene if args.scene else (args.only or 'full')}.json".replace("*", "")
    with open(mpath, "w") as f:
        json.dump(meta, f, indent=2)
    log("done", accepted=meta["accepted"], review=review or "none",
        minutes=meta["generated_minutes"], manifest=os.path.basename(mpath))


if __name__ == "__main__":
    main()
