"""Gemini text-to-speech — the voice source for prompt-designed voices.

WHY THIS EXISTS
---------------
MisoTTS clones a voice from reference audio; it cannot conjure a voice from a text
description, and it is English-only. Gemini's TTS models can: ~30 prebuilt voices,
natural-language style steering, and ~24 languages (incl. Dutch). So the "design a
voice by prompting" feature uses Gemini TTS as the voice SOURCE — synthesize a sample
in a chosen voice/style, which becomes a normal voice in the library (engine="gemini",
spoken instantly via Gemini; optionally "baked" into a MisoTTS clone later).

Output is 24 kHz mono 16-bit PCM (audio/L16) — the SAME rate MisoTTS uses — wrapped here
into a WAV container so callers can save/serve it directly.

Key travels in the x-goog-api-key HEADER, never the URL (see gemini_script for why).

Public API:
    PREBUILT_VOICES                              -> palette [{name, vibe}]
    synthesize(text, voice, style=None) -> bytes  (WAV)
"""
import base64
import io
import os
import time
import wave

import requests

from gemini_script import load_key  # shared .env loader

# Flash TTS: free-tier eligible, fast, ample quality. (Pro TTS is paid-only.)
TTS_MODEL = "gemini-2.5-flash-preview-tts"
_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_TIMEOUT_S = 120
SR = 24_000  # Gemini TTS returns 24 kHz mono PCM — matches MisoTTS's rate

# Curated palette (Google's prebuilt voices + a short human vibe). Each maps to a real
# voiceName the API accepts; the user's description further steers tone via `style`.
PREBUILT_VOICES = [
    {"name": "Kore", "vibe": "Firm, confident"},
    {"name": "Puck", "vibe": "Upbeat, energetic"},
    {"name": "Charon", "vibe": "Deep, informative"},
    {"name": "Aoede", "vibe": "Breezy, light"},
    {"name": "Leda", "vibe": "Youthful, bright"},
    {"name": "Orus", "vibe": "Strong, steady"},
    {"name": "Callirrhoe", "vibe": "Easy-going, relaxed"},
    {"name": "Enceladus", "vibe": "Soft, breathy"},
    {"name": "Sulafat", "vibe": "Warm, friendly"},
    {"name": "Gacrux", "vibe": "Mature, measured"},
    {"name": "Zephyr", "vibe": "Bright, clear"},
    {"name": "Fenrir", "vibe": "Lively, intense"},
]
_VOICE_NAMES = {v["name"] for v in PREBUILT_VOICES}


def _log(stage, **kw):
    """Structured one-line log at the IO boundary (LOGS rule). Never logs the key."""
    fields = " ".join(f"{k}={v}" for k, v in kw.items())
    print(f"[{time.strftime('%H:%M:%S')}] {stage:18s} {fields}", flush=True)


def _pcm_to_wav(pcm: bytes, rate: int = SR) -> bytes:
    """Wrap raw 16-bit mono PCM (what Gemini TTS returns) in a WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def _extract_audio(payload: dict) -> bytes:
    """Pull the base64 PCM out of a TTS generateContent response."""
    parts = (payload.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    for p in parts:
        inline = p.get("inlineData") or p.get("inline_data")
        if inline and inline.get("data"):
            return base64.b64decode(inline["data"])
    raise RuntimeError("no audio in tts response")


def synthesize(text: str, voice: str, style: str | None = None, *,
               model: str = TTS_MODEL, key: str | None = None) -> bytes:
    """Synthesize speech and return WAV bytes (24 kHz mono).

    Args:
        text: the words to speak (any supported language — Gemini auto-detects, incl Dutch).
        voice: a prebuilt voice name (must be in PREBUILT_VOICES).
        style: optional natural-language tone steering, prepended as an instruction.

    Errors: ValueError (empty text / unknown voice / no key), RuntimeError (HTTP / no audio).
    """
    text = (text or "").strip()
    if not text:
        raise ValueError("empty text")
    if voice not in _VOICE_NAMES:
        raise ValueError(f"unknown voice: {voice}")
    key = key or load_key()
    if not key:
        raise ValueError("no GEMINI_API_KEY available")

    # Style steering: Gemini reads a leading natural-language instruction and complies.
    prompt = f"{style.strip()}: {text}" if style and style.strip() else text
    url = _ENDPOINT.format(model=model)
    headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    t0 = time.time()
    r = requests.post(url, json=body, headers=headers, timeout=_TIMEOUT_S)
    ms = round((time.time() - t0) * 1000)
    if r.status_code != 200:
        _log("tts.error", model=model, voice=voice, status=r.status_code, ms=ms, body=r.text[:200])
        raise RuntimeError(f"gemini tts {r.status_code}")
    pcm = _extract_audio(r.json())
    wav = _pcm_to_wav(pcm)
    _log("tts.ok", model=model, voice=voice, ms=ms, secs=round(len(pcm) / 2 / SR, 1), bytes=len(wav))
    return wav
