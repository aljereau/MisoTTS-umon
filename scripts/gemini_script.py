"""Gemini-backed voiceover script generator.

WHY THIS EXISTS
---------------
The playground lets you type what a voice should say. This module turns a one-line
brief ("a 20-second ad for a coffee subscription") into a clean, speakable script via
Google's Gemini generativelanguage API. OpenAI is billing-dead in this project (see
.env), so Gemini is the text backend — same key/endpoint family already used by
scripts/gen_logo.py for Imagen.

It is a thin, pure-ish wrapper kept SEPARATE from the FastAPI server so it can be
unit-tested without booting the 8B model or restarting the server: the HTTP shape and
response parsing are tested by mocking requests.post (see test_gemini_script.py).

Public API:
    generate_script(prompt, *, max_words=90, model=DEFAULT_MODEL, key=None) -> str

Errors (all raise, never return a half-baked string):
    ValueError       — empty prompt, or no GEMINI_API_KEY available
    RuntimeError     — non-200 from Gemini, or a response with no usable text
"""
import os
import re
import time

import requests

# gemini-2.5-flash: current stable flash tier — fast + cheap, ample for a few-sentence
# script. (gemini-2.0-flash was RETIRED: its call 404s "no longer available".) Caller
# can override; a future retirement surfaces as a clear 404 and is a one-line bump here.
DEFAULT_MODEL = "gemini-2.5-flash"
# Key goes in the x-goog-api-key HEADER, never the URL query string — so it can't leak
# into requests' exception strings (ConnectionError/Timeout embed the URL), access logs,
# or referer headers. (Security review, 2026-06-25.)
_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_TIMEOUT_S = 60

# Reuse the repo .env loader shape from gen_logo.py (keys never echoed in logs).
_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _log(stage, **kw):
    """Structured one-line log at the IO boundary (LOGS rule). Never logs the key."""
    fields = " ".join(f"{k}={v}" for k, v in kw.items())
    print(f"[{time.strftime('%H:%M:%S')}] {stage:18s} {fields}", flush=True)


def load_key() -> str | None:
    """GEMINI_API_KEY from the environment, falling back to the repo .env file."""
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        return key
    env_path = os.path.join(_REPO, ".env")
    if os.path.isfile(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line.startswith("GEMINI_API_KEY=") and "=" in line:
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def _build_prompt(brief: str, max_words: int) -> str:
    """Wrap the user's brief in an instruction that yields ONLY speakable script text —
    no markdown, stage directions, or quotes (those would be read aloud by the TTS)."""
    return (
        "You are writing a voiceover script to be read aloud by a text-to-speech voice.\n"
        f"Write a natural, spoken-sounding script of at most {max_words} words for this brief.\n"
        "Return ONLY the words to be spoken — no title, no markdown, no quotation marks, "
        "no stage directions, no speaker labels, no bullet points.\n\n"
        f"Brief: {brief.strip()}"
    )


def _clean(text: str) -> str:
    """Strip artifacts a model sometimes adds despite instructions: markdown code
    fences, surrounding quotes, and leading 'Script:' style labels."""
    t = text.strip()
    # Remove a wrapping ```...``` fence if present.
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\n?", "", t)
        t = re.sub(r"\n?```$", "", t).strip()
    # Drop a leading label like "Script:" / "Voiceover:".
    t = re.sub(r"^(script|voiceover|vo)\s*:\s*", "", t, flags=re.IGNORECASE)
    # Strip a single pair of wrapping quotes.
    if len(t) >= 2 and t[0] in "\"'“”" and t[-1] in "\"'“”":
        t = t[1:-1].strip()
    return t


def parse_response(payload: dict) -> str:
    """Extract the script text from a Gemini generateContent response.

    Raises RuntimeError if the response carries no usable text (e.g. blocked by a
    safety filter, which surfaces as promptFeedback with no candidates)."""
    candidates = payload.get("candidates") or []
    if not candidates:
        fb = payload.get("promptFeedback") or {}
        raise RuntimeError(f"no candidates in response (feedback={fb})")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise RuntimeError("empty text in response")
    return _clean(text)


def generate_script(brief: str, *, max_words: int = 90, model: str = DEFAULT_MODEL,
                    key: str | None = None) -> str:
    """Generate a speakable voiceover script from a one-line brief.

    Args:
        brief: what the script should be about (required, non-empty).
        max_words: soft length ceiling passed to the model.
        model: a gemini-* model id on the generativelanguage API.
        key: API key; defaults to load_key() (env / .env).

    Returns: the cleaned script text (no markdown/quotes/labels).
    """
    brief = (brief or "").strip()
    if not brief:
        raise ValueError("empty prompt")
    key = key or load_key()
    if not key:
        raise ValueError("no GEMINI_API_KEY available")

    url = _ENDPOINT.format(model=model)
    headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
    body = {
        "contents": [{"parts": [{"text": _build_prompt(brief, max_words)}]}],
        "generationConfig": {
            "temperature": 0.9,
            # Disable "thinking": gemini-2.5+ are reasoning models that spend output
            # tokens on internal thoughts BEFORE the answer. Left on, a tight token cap
            # is eaten by thought tokens (~244 of 256 observed) and the visible script
            # truncates mid-word with finishReason=MAX_TOKENS. A script needs no
            # reasoning, so budget 0 → the full clean line, and faster. (Verified 2026-06-25.)
            "thinkingConfig": {"thinkingBudget": 0},
            # Generous headroom so even if a model ignores thinkingBudget=0 we don't truncate.
            "maxOutputTokens": max(512, max_words * 8),
        },
    }
    t0 = time.time()
    r = requests.post(url, json=body, headers=headers, timeout=_TIMEOUT_S)
    latency_ms = round((time.time() - t0) * 1000)
    if r.status_code != 200:
        _log("gemini.error", model=model, status=r.status_code, ms=latency_ms,
             body=r.text[:200])
        raise RuntimeError(f"gemini {r.status_code}: {r.text[:300]}")
    payload = r.json()
    script = parse_response(payload)
    # Surface truncation loudly rather than returning a silent stub (LOGS rule).
    finish = (payload.get("candidates") or [{}])[0].get("finishReason")
    if finish == "MAX_TOKENS":
        _log("gemini.truncated", model=model, finish=finish, words=len(script.split()))
    _log("gemini.ok", model=model, ms=latency_ms, words=len(script.split()),
         chars=len(script))
    return script
