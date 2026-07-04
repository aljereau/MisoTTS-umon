"""Fire ONE preview at the warm preview_server and wait for the result.

The server (scripts/preview_server.py) must be running. Each call generates a single
clip with the given knobs and prints where to listen + the QC numbers. Omit --seed to
get a fresh random take each time (so repeated calls give VARIETY, not the same clip).

Examples:
  .venv/bin/python scripts/preview.py --text "Now the part recruiters love." --temp 1.0
  .venv/bin/python scripts/preview.py --text "Ten seconds." --temp 0.95 --topk 80 --seed 5
  .venv/bin/python scripts/preview.py --text "..." --ref reference_lively.wav --ref-text "..."
"""
import argparse
import json
import os
import time

REPO = "/home/aljereau/git/MisoTTS-umon"
PREVIEW = f"{REPO}/output/voiceover_lively/preview"
REQ = f"{PREVIEW}/req"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--temp", type=float, default=0.9, help="randomness/energy ~0.6-1.2")
    ap.add_argument("--topk", type=int, default=50, help="prosodic variety ~20-100")
    ap.add_argument("--seed", type=int, default=None, help="omit = fresh take each call")
    ap.add_argument("--ref", default=f"{REPO}/reference.wav", help="reference voice clip (the big lever)")
    ap.add_argument("--ref-text", default=None, help="transcript of --ref (required if you swap it)")
    ap.add_argument("--ref-text-file", default=None, help="read --ref-text from a file (avoids shell quoting)")
    a = ap.parse_args()
    if a.ref_text_file:
        a.ref_text = open(a.ref_text_file).read().strip()

    os.makedirs(REQ, exist_ok=True)
    seed = a.seed if a.seed is not None else int(time.time() * 7) % 100000
    rid = f"p{int(time.time() * 1000) % 100000000}"
    req = dict(id=rid, text=a.text, temperature=a.temp, topk=a.topk, seed=seed, ref=a.ref)
    if a.ref_text:
        req["ref_text"] = a.ref_text
    json.dump(req, open(f"{REQ}/{rid}.json", "w"))
    print(f"queued {rid}: temp={a.temp} topk={a.topk} seed={seed} ref={os.path.basename(a.ref)}")
    print("(waiting for the warm server to render — ~1-2 min on CPU)")

    result = f"{PREVIEW}/{rid}.result.json"
    for _ in range(900):  # up to ~30 min safety
        if os.path.exists(result):
            r = json.load(open(result))
            if r.get("error"):
                print(f"\n!! server error: {r['error']}")
                return
            print(f"\n♪  play:  {r['wav']}")
            print(f"   dur={r['dur']}s  drift={r['drift']}  term={r['term']}st  wer={r['wer']}  "
                  f"ok={r['ok']}  ({r['secs']}s)")
            if r.get("transcript"):
                print(f"   heard: {r['transcript']!r}")
            if r.get("reasons"):
                print(f"   flags: {r['reasons']}")
            return
        time.sleep(2)
    print("timed out — is preview_server.py running? check its log.")


if __name__ == "__main__":
    main()
