"""Final independent verification of a voiceover render.

Re-transcribes EVERY clip with ASR and flags any that aren't clean — wrong/missing
words (WER over threshold, after brand/numeral/acronym normalization) or an unresolved
rising ending. Independent of the generator's own in-loop QC, so it's a true final gate.

  --list-failures : print only the failing sentence ids (for the re-pass loop)
  (default)       : print a full per-clip report + write verification_report.json,
                    exit 1 if anything fails (so a shell loop can react)
"""
import argparse
import json
import os
import sys

REPO = "/home/aljereau/git/MisoTTS-umon"
sys.path.insert(0, os.path.join(REPO, "scripts"))

import librosa  # noqa: E402
import generate_voiceover as gv  # noqa: E402  (provides the one-sentence SENTENCES = intended text)
import voiceover_qc as qc  # noqa: E402

SENT_DIR = f"{gv.OUTDIR}/sentences"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-failures", action="store_true")
    ap.add_argument("--max-wer", type=float, default=0.4)
    ap.add_argument("--max-terminal-st", type=float, default=1.5)
    args = ap.parse_args()

    texts = {u[0]: u[3] for u in gv.SENTENCES}
    spk = qc.SpeakerReference(librosa.load(f"{REPO}/reference_lively.wav", sr=qc.SR, mono=True)[0])

    rows, fails = [], []
    for sid, text in texts.items():
        path = f"{SENT_DIR}/{sid}.wav"
        if not os.path.exists(path):
            fails.append(sid)
            rows.append(dict(id=sid, status="MISSING", wer=None, term=None, drift=None,
                             intended=text, heard=""))
            continue
        y = librosa.load(path, sr=qc.SR, mono=True)[0]
        tr = qc.transcribe(y)
        wer = qc.word_error_rate(text, tr) if tr is not None else 1.0
        term = qc.terminal_intonation_semitones(y)
        reasons = []
        if wer > args.max_wer:
            reasons.append(f"wer={wer:.2f}")
        if term is not None and term > args.max_terminal_st:
            reasons.append(f"rise+{term:.1f}st")
        if reasons:
            fails.append(sid)
        rows.append(dict(id=sid, status=("FAIL" if reasons else "ok"),
                         wer=round(wer, 2), term=round(term, 1) if term is not None else None,
                         drift=round(spk.drift(y), 2), intended=text, heard=tr or "",
                         reasons=reasons))

    if args.list_failures:
        print(" ".join(fails))
        return

    for r in rows:
        mark = "   <<<" if r["status"] != "ok" else ""
        print(f"{r['id']:9s} {r['status']:7s} wer={r['wer']} term={r['term']} drift={r['drift']}{mark}")
        if r["status"] != "ok":
            print(f"            want: {r['intended']!r}")
            print(f"            got : {r['heard']!r}")
    clean = len(rows) - len(fails)
    print(f"\n{clean}/{len(rows)} clean   |   failures: {fails or 'NONE'}")
    json.dump(dict(clean=clean, total=len(rows), failures=fails, rows=rows),
              open(f"{gv.OUTDIR}/verification_report.json", "w"), indent=2)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
