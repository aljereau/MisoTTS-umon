"""Compare two voiceover renders (old vs new) on the QC metrics, against the same
reference voice. Proves whether the rolling-context rebuild reduced speaker drift and
unresolved rising endings, and surfaces the real-audio drift distribution so the
--max-drift gate can be calibrated (the synthetic test can't set an absolute scale).

Run:
  .venv/bin/python scripts/compare_voiceover.py --pattern 's01_*'
  .venv/bin/python scripts/compare_voiceover.py            # all clips, with ASR WER
"""
import argparse
import glob
import os
import sys

import numpy as np

REPO = "/home/aljereau/git/MisoTTS-umon"
sys.path.insert(0, os.path.join(REPO, "scripts"))
import voiceover_qc as qc  # noqa: E402

SR = qc.SR


def load(path):
    import librosa

    y, _ = librosa.load(path, sr=SR, mono=True)
    return y


def measure(path, spk, with_asr):
    y = load(path)
    row = dict(
        dur=round(len(y) / SR, 2),
        drift=round(spk.drift(y), 2),
        term=(round(qc.terminal_intonation_semitones(y), 2)
              if qc.terminal_intonation_semitones(y) is not None else None),
    )
    if with_asr:
        tr = qc.transcribe(y)
        row["repeat"] = qc.find_repeated_ngram(tr) if tr else None
        row["transcript"] = tr
    return row


def summarize(label, rows):
    drifts = [r["drift"] for r in rows.values()]
    terms = [r["term"] for r in rows.values() if r["term"] is not None]
    rising = [sid for sid, r in rows.items() if r["term"] is not None and r["term"] > 1.5]
    print(f"  {label:6s}  n={len(rows)}  mean_drift={np.mean(drifts):.2f} "
          f"max_drift={np.max(drifts):.2f}  rising_endings={len(rising)}/{len(terms)} "
          f"({100*len(rising)/max(1,len(terms)):.0f}%)  {sorted(rising)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", default=f"{REPO}/output/voiceover/sentences")
    ap.add_argument("--new", default=f"{REPO}/output/voiceover_lively/sentences")
    ap.add_argument("--pattern", default="*")
    ap.add_argument("--asr", action="store_true", help="also transcribe (slower) for WER/repeats")
    args = ap.parse_args()

    print("building SpeakerReference from reference.wav ...")
    ref = load(f"{REPO}/reference.wav")
    spk = qc.SpeakerReference(ref)
    # self-distance: how far the reference's own halves sit from its centroid → the
    # natural 'same speaker' floor that the gate threshold should sit above.
    half = len(ref) // 2
    self_d = max(spk.drift(ref[:half]), spk.drift(ref[half:]))
    print(f"reference self-drift (same-speaker floor): {self_d:.2f}\n")

    old_rows, new_rows = {}, {}
    for label, d, store in [("OLD", args.old, old_rows), ("NEW", args.new, new_rows)]:
        for f in sorted(glob.glob(f"{d}/{args.pattern}.wav")):
            sid = os.path.basename(f)[:-4]
            store[sid] = measure(f, spk, args.asr)

    ids = sorted(set(old_rows) | set(new_rows))
    print(f"{'id':9s} {'OLD drift':>9s} {'OLD term':>9s}   {'NEW drift':>9s} {'NEW term':>9s}")
    for sid in ids:
        o = old_rows.get(sid, {})
        n = new_rows.get(sid, {})
        print(f"{sid:9s} {str(o.get('drift','-')):>9s} {str(o.get('term','-')):>9s}   "
              f"{str(n.get('drift','-')):>9s} {str(n.get('term','-')):>9s}"
              + (f"   repeat={n.get('repeat')}" if n.get("repeat") else ""))
    print()
    if old_rows:
        summarize("OLD", old_rows)
    if new_rows:
        summarize("NEW", new_rows)
    print(f"\nSuggested --max-drift: between same-speaker floor ({self_d:.2f}) and the "
          f"old outliers. A value near {max(self_d*1.5, (np.mean([r['drift'] for r in new_rows.values()])*1.3 if new_rows else self_d*1.8)):.1f} "
          f"gates drift without rejecting good takes.")


if __name__ == "__main__":
    main()
