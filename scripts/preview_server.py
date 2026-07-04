"""Warm preview server — loads the MisoTTS 8B model ONCE and serves single-clip
preview requests dropped as JSON files. This makes voice tuning interactive: each
take is just its generation time (~1-2 min on CPU), not a ~48s reload every time.

Run it persistently in the background, then fire requests with scripts/preview.py.

  request : output/voiceover_lively/preview/req/<id>.json
            {"id","text","temperature","topk","seed","ref","ref_text","max_ms"}
  result  : output/voiceover_lively/preview/<id>.wav + <id>.result.json

The reference clip (`ref`) is the dominant lever — swap it to change the vocal
character. temperature/topk/seed only vary delivery *within* the cloned voice.
"""
import glob
import json
import os
import sys
import time

REPO = "/home/aljereau/git/MisoTTS-umon"
sys.path.insert(0, os.path.join(REPO, "scripts"))

import torch  # noqa: E402
import torchaudio  # noqa: E402
import generate_voiceover as gv  # noqa: E402
import voiceover_qc as qc  # noqa: E402

PREVIEW = f"{gv.OUTDIR}/preview"
REQ = f"{PREVIEW}/req"


def main():
    os.makedirs(REQ, exist_ok=True)
    gv.log("preview.load", device="cpu", dtype="float32")
    gen = gv.load_miso_8b(device="cpu", model_path_or_repo_id="MisoLabs/MisoTTS", dtype=torch.float32)
    gv.SR = gen.sample_rate
    gv.WindowCache(gen)  # memoize reference encodes so repeat previews don't re-encode

    refs = {}  # ref_path -> (ref_segment, SpeakerReference)

    def get_ref(path, text):
        if path not in refs:
            r, sr = torchaudio.load(path)
            r = r.mean(dim=0)
            if sr != gv.SR:
                r = torchaudio.functional.resample(r, sr, gv.SR)
            seg = gv.keyed_segment(0, text, r, f"__ref__{path}")
            refs[path] = (seg, qc.SpeakerReference(gv.to_np(r)))
            gv.log("preview.ref", path=os.path.basename(path), seconds=round(r.shape[0] / gv.SR, 1))
        return refs[path]

    qc.get_asr()  # warm the ASR model too
    gv.log("preview.ready", watching=REQ, asr="on")

    while True:
        for rf in sorted(glob.glob(f"{REQ}/*.json")):
            try:
                r = json.load(open(rf))
            except Exception:
                continue
            finally:
                try:
                    os.remove(rf)
                except OSError:
                    pass
            rid = r.get("id", f"p{int(time.time())}")
            ref_path = r.get("ref") or gv.REF_WAV
            ref_text = r.get("ref_text") or gv.REF_TEXT
            try:
                ref_seg, spk = get_ref(ref_path, ref_text)
                torch.manual_seed(int(r.get("seed", 7000)))
                t0 = time.time()
                raw = gen.generate(
                    text=r["text"], speaker=0, context=[ref_seg],
                    max_audio_length_ms=int(r.get("max_ms", 12_000)),
                    temperature=float(r.get("temperature", 0.9)), topk=int(r.get("topk", 50)),
                ).cpu()
                proc = gv.post_process(raw)
                c = qc.evaluate(gv.to_np(proc), r["text"], spk, max_drift=2.2)
                wav = f"{PREVIEW}/{rid}.wav"
                torchaudio.save(wav, proc.unsqueeze(0), gv.SR)
                res = dict(
                    id=rid, wav=wav, ok=c.ok, dur=round(proc.shape[0] / gv.SR, 2),
                    temperature=r.get("temperature", 0.9), topk=r.get("topk", 50),
                    seed=r.get("seed", 7000), ref=os.path.basename(ref_path),
                    drift=c.drift, term=c.terminal_st, wer=c.wer, repeat=c.repeat,
                    reasons=c.reasons, transcript=c.transcript, secs=round(time.time() - t0, 0),
                )
                gv.log("preview.done", id=rid, temp=res["temperature"], topk=res["topk"],
                       seed=res["seed"], dur=res["dur"], drift=c.drift, ok=c.ok, secs=res["secs"])
            except Exception as e:
                res = dict(id=rid, error=f"{type(e).__name__}: {e}")
                gv.log("preview.error", id=rid, err=res["error"])
            json.dump(res, open(f"{PREVIEW}/{rid}.result.json", "w"), indent=2)
        time.sleep(1)


if __name__ == "__main__":
    main()
