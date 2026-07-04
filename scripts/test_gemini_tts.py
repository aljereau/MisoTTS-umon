"""Fast, network-free tests for gemini_tts.py (mocked requests.post).

Locks the request shape (voice, style steering, key-in-header) and the PCM→WAV wrap
without a live call or key. Run: .venv/bin/python scripts/test_gemini_tts.py
"""
import base64
import os
import struct
import sys
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gemini_tts as gt

FAILS = []


def check(name, cond, detail=""):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    if not cond:
        FAILS.append(name)


def _fake_audio_response(status=200, pcm=b"\x00\x01" * 1000):
    resp = MagicMock()
    resp.status_code = status
    resp.text = "err" if status != 200 else "ok"
    resp.json.return_value = {
        "candidates": [{"content": {"parts": [
            {"inlineData": {"mimeType": "audio/L16;rate=24000", "data": base64.b64encode(pcm).decode()}}
        ]}}]
    }
    return resp


print("palette:")
check("non-empty", len(gt.PREBUILT_VOICES) >= 6)
check("each has name + vibe", all(v.get("name") and v.get("vibe") for v in gt.PREBUILT_VOICES))

print("_pcm_to_wav:")
wav = gt._pcm_to_wav(b"\x00\x01" * 100)
check("RIFF/WAVE header", wav[:4] == b"RIFF" and wav[8:12] == b"WAVE")
check("24kHz mono 16-bit in fmt", struct.unpack("<I", wav[24:28])[0] == 24000)

print("synthesize validation:")
for bad, label in [("", "empty text")]:
    try:
        gt.synthesize(bad, "Kore", key="k"); check(f"{label} raises", False)
    except ValueError:
        check(f"{label} raises", True)
try:
    gt.synthesize("hi", "NotARealVoice", key="k"); check("unknown voice raises", False)
except ValueError:
    check("unknown voice raises", True)
with patch.object(gt, "load_key", return_value=None):
    try:
        gt.synthesize("hi", "Kore"); check("missing key raises", False)
    except ValueError:
        check("missing key raises", True)

print("synthesize happy path (mocked):")
with patch.object(gt.requests, "post", return_value=_fake_audio_response()) as mpost:
    out = gt.synthesize("Hallo wereld", "Charon", style="Speak calmly", key="SECRET")
    check("returns WAV bytes", out[:4] == b"RIFF", str(out[:4]))
    url = mpost.call_args.args[0] if mpost.call_args.args else mpost.call_args.kwargs.get("url", "")
    check("URL targets the TTS model", "generateContent" in url)
    check("key in header not URL", mpost.call_args.kwargs.get("headers", {}).get("x-goog-api-key") == "SECRET"
          and "SECRET" not in url)
    body = mpost.call_args.kwargs.get("json", {})
    check("AUDIO modality requested", body["generationConfig"]["responseModalities"] == ["AUDIO"])
    check("voiceName sent", body["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Charon")
    check("style steering prepended", body["contents"][0]["parts"][0]["text"].startswith("Speak calmly:"))

print("synthesize error:")
with patch.object(gt.requests, "post", return_value=_fake_audio_response(status=429)):
    try:
        gt.synthesize("hi", "Kore", key="k"); check("non-200 raises RuntimeError", False)
    except RuntimeError:
        check("non-200 raises RuntimeError", True)

print()
if FAILS:
    print(f"FAILED ({len(FAILS)}): {', '.join(FAILS)}")
    sys.exit(1)
print("ALL PASS")
