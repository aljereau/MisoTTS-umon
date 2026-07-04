"""Energy A/B sweep — render the same sentence(s) at several temperatures so the
lively-but-controlled level can be chosen by ear before committing the full run.

Holds seed, context (reference-only), and topk fixed so TEMPERATURE is the only
variable. Writes output/voiceover_lively/tuning/<id>__t<temp>.wav and prints the QC
numbers for each take.

Run:
  .venv/bin/python scripts/tune_energy.py
  .venv/bin/python scripts/tune_energy.py --ids s01_05 s05_01 --temps 0.75 0.85 0.95
"""
import argparse
import os
import sys
import time

REPO = "/home/aljereau/git/MisoTTS-umon"
sys.path.insert(0, os.path.join(REPO, "scripts"))

import torch  # noqa: E402
import torchaudio  # noqa: E402
import generate_voiceover as gv  # noqa: E402  (sets up tokenizer mirror + imports on load)
import voiceover_qc as qc  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="+", default=["s01_05", "s05_01"],
                    help="sentence ids to render (expressive lines are best for judging energy)")
    ap.add_argument("--temps", nargs="+", type=float, default=[0.75, 0.85, 0.95])
    ap.add_argument("--topk", type=int, default=50)
    ap.add_argument("--seed", type=int, default=7000)
    args = ap.parse_args()

    tune_dir = f"{gv.OUTDIR}/tuning"
    os.makedirs(tune_dir, exist_ok=True)
    texts = {s[0]: s[3] for s in gv.SENTENCES}
    for sid in args.ids:
        if sid not in texts:
            raise SystemExit(f"unknown sentence id: {sid}")

    gv.log("model.load", device="cpu", dtype="float32")
    gen = gv.load_miso_8b(device="cpu", model_path_or_repo_id="MisoLabs/MisoTTS", dtype=torch.float32)
    gv.SR = gen.sample_rate

    ref, sr = torchaudio.load(gv.REF_WAV)
    ref = ref.mean(dim=0)
    if sr != gv.SR:
        ref = torchaudio.functional.resample(ref, sr, gv.SR)
    ref_seg = gv.keyed_segment(0, gv.REF_TEXT, ref, "__ref__")
    speaker_ref = qc.SpeakerReference(gv.to_np(ref))
    gv.log("ready", asr=("on" if qc.get_asr() else "off"), temps=",".join(map(str, args.temps)))

    for sid in args.ids:
        text = texts[sid]
        for temp in args.temps:
            torch.manual_seed(args.seed)  # same draw across temps → isolate the energy effect
            t0 = time.time()
            raw = gen.generate(text=text, speaker=0, context=[ref_seg],
                               max_audio_length_ms=12_000, temperature=temp, topk=args.topk).cpu()
            proc = gv.post_process(raw)
            c = qc.evaluate(gv.to_np(proc), text, speaker_ref, max_drift=2.2)
            out = f"{tune_dir}/{sid}__t{int(round(temp * 100)):03d}.wav"
            torchaudio.save(out, proc.unsqueeze(0), gv.SR)
            gv.log("take", sid=sid, temp=temp, dur=round(proc.shape[0] / gv.SR, 2),
                   drift=c.drift, term=c.terminal_st, wer=c.wer, ok=c.ok,
                   secs=round(time.time() - t0, 0), file=os.path.basename(out))
    gv.log("done", dir=tune_dir, listen="output/voiceover_lively/tuning/")


if __name__ == "__main__":
    main()
