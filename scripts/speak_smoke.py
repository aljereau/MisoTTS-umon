"""End-to-end smoke test / reference client for the Splitter voice bridge (POST /api/speak).

Proves the contract Splitter depends on — text -> {wav, per-word timestamps} — against a
running playground server. It synthesizes one line in a chosen voice, downloads the wav, prints
the karaoke word-timeline, and ASSERTS the response shape + timing invariants so a regression in
/api/speak fails loudly here instead of surfacing later in the Swift client.

Deliberately stdlib-only (urllib + json, no torch/numpy): it exercises the bridge exactly the
way Splitter will — a thin HTTP client with none of the ML stack. It is the Python analogue of
the Swift `VoiceService` in ~/git/splitter/docs/HANDOFF-misotts-to-splitter.md §B: same call,
same fields, same invariants.

Run (from repo root, server already warm on :7860):
    .venv/bin/python scripts/speak_smoke.py                         # first available voice
    .venv/bin/python scripts/speak_smoke.py --text "Hello there." --voice my-voice --max-ms 6000

Exit code 0 = contract satisfied; non-zero = a contract violation (prints which one). Word times
being empty is a WARNING (mode A audio still valid), not a failure — ASR alignment can legitimately
yield nothing on a very short/garbled clip; mode B just needs a take that does align.
"""
import argparse
import json
import struct
import sys
import time
import urllib.error
import urllib.request

# Timing slack: ASR word boundaries come from Whisper run on the 16 kHz-resampled audio, so an
# end time can land a hair past the reported clip duration. Allow a small tolerance before we call
# it a contract violation.
_TIME_SLACK_S = 0.6


def _get(base, path, timeout=10):
    with urllib.request.urlopen(base + path, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _post(base, path, body, timeout):
    data = json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data,
                                 headers={"content-type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _fail(msg):
    print(f"  FAIL  {msg}")
    sys.exit(1)


def validate_speak(resp, out_path, base):
    """Assert the /api/speak response honors the contract Splitter builds on. Returns the
    downloaded wav byte count on success; calls _fail() (exit 1) on any violation."""
    # --- shape ---
    for k in ("wav", "duration", "sample_rate", "words"):
        if k not in resp:
            _fail(f"response missing required field '{k}'")
    if not isinstance(resp["words"], list):
        _fail("'words' is not a list")
    dur = float(resp["duration"])
    if dur <= 0:
        _fail(f"non-positive duration {dur}")

    # --- word timing invariants (the karaoke contract) ---
    words = resp["words"]
    if words:
        prev_start = -1.0
        for i, w in enumerate(words):
            if not all(k in w for k in ("word", "start", "end")):
                _fail(f"word[{i}] missing word/start/end: {w!r}")
            s, e = float(w["start"]), float(w["end"])
            if s > e:
                _fail(f"word[{i}] start {s} > end {e} ({w['word']!r})")
            if s < prev_start - 1e-6:
                _fail(f"word[{i}] start {s} goes backwards (prev {prev_start}) — not monotonic")
            if e > dur + _TIME_SLACK_S:
                _fail(f"word[{i}] end {e} exceeds clip duration {dur} (+slack) — sync would run off the end")
            prev_start = s
    else:
        print("  WARN  words=[] — ASR alignment produced nothing; mode A (audio) OK, mode B needs a take that aligns")

    # --- audio is real and fetchable ---
    wav_url = resp["wav"]
    if not wav_url.startswith("/"):
        _fail(f"'wav' is not a server path: {wav_url!r}")
    try:
        with urllib.request.urlopen(base + wav_url, timeout=30) as r:
            raw = r.read()
    except urllib.error.HTTPError as ex:
        _fail(f"could not fetch wav {wav_url}: HTTP {ex.code}")
    if len(raw) < 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        _fail(f"fetched bytes are not a WAV (len={len(raw)}, head={raw[:12]!r})")
    with open(out_path, "wb") as f:
        f.write(raw)
    return len(raw)


def main():
    ap = argparse.ArgumentParser(description="Smoke-test the Splitter voice bridge (/api/speak).")
    ap.add_argument("--base", default="http://localhost:7860", help="server base URL")
    ap.add_argument("--voice", default=None, help="voice_id (default: first from /api/voices)")
    ap.add_argument("--text", default="Hello there. This is your reader, speaking one word at a time.")
    ap.add_argument("--out", default="/tmp/speak_smoke.wav", help="where to save the wav")
    ap.add_argument("--max-ms", type=int, default=8000, help="hard length cap (keep small on CPU boxes)")
    ap.add_argument("--timeout", type=int, default=1200, help="POST timeout secs (CPU synth is minutes)")
    args = ap.parse_args()

    print(f"bridge smoke test -> {args.base}")

    # 1. health gate
    try:
        h = _get(args.base, "/api/health")
    except Exception as e:
        _fail(f"server unreachable at {args.base} ({type(e).__name__}: {e}) — is it running?")
    if not h.get("ready"):
        _fail(f"model not ready: {h}")
    print(f"  ok    health ready, sr={h.get('sr')}")

    # 2. resolve voice
    voice = args.voice
    if not voice:
        voices = _get(args.base, "/api/voices")
        if not voices:
            _fail("no voices on the server — add one first (POST /api/voices)")
        voice = voices[0]["id"]
    print(f"  ok    voice = {voice}")

    # 3. speak (the slow part on CPU)
    print(f"  ...   POST /api/speak  ({len(args.text.split())} words, max_ms={args.max_ms}) — may take minutes on CPU")
    t0 = time.time()
    try:
        resp = _post(args.base, "/api/speak",
                     {"text": args.text, "voice_id": voice, "max_ms": args.max_ms}, args.timeout)
    except urllib.error.HTTPError as ex:
        _fail(f"/api/speak returned HTTP {ex.code}: {ex.read().decode()[:200]}")
    except Exception as e:
        _fail(f"/api/speak failed: {type(e).__name__}: {e}")
    elapsed = time.time() - t0

    # 4. validate + download
    n = validate_speak(resp, args.out, args.base)
    print(f"  ok    contract valid: {resp['duration']}s wav, {len(resp['words'])} words, "
          f"sim={resp.get('similarity')}, {n} bytes -> {args.out}")
    print(f"  ok    synthesized in {elapsed:.0f}s (realtime factor {elapsed / resp['duration']:.1f}x)")

    # 5. show the karaoke timeline (what mode B drives the RSVP display from)
    if resp["words"]:
        print("\n  word timeline (start -> end s):")
        for w in resp["words"]:
            bar = "#" * max(1, round((w["end"] - w["start"]) * 20))
            print(f"    {w['start']:6.2f} {w['end']:6.2f}  {bar:<24} {w['word']}")
    print("\nPASS — text -> audio + word timestamps works end to end.")


if __name__ == "__main__":
    main()
