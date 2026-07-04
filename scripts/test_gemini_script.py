"""Fast, network-free tests for the Gemini script generator (scripts/gemini_script.py).

Mocks requests.post so the HTTP shape (endpoint, body, key) and response parsing are
locked WITHOUT a live API call, a key, or the FastAPI server. This is the TDD safety
net behind POST /api/script — it runs in milliseconds and would fail on the pre-fix
code (the route/module didn't exist).

Run:  .venv/bin/python scripts/test_gemini_script.py
"""
import os
import sys
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gemini_script as gs

FAILS = []


def check(name, cond, detail=""):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    if not cond:
        FAILS.append(name)


def _fake_response(status=200, text_payload="Here is your script.", json_obj=None):
    """Build a MagicMock standing in for a requests.Response."""
    resp = MagicMock()
    resp.status_code = status
    resp.text = "error body" if status != 200 else "ok"
    resp.json.return_value = json_obj if json_obj is not None else {
        "candidates": [{"content": {"parts": [{"text": text_payload}]}}]
    }
    return resp


# --- _build_prompt -----------------------------------------------------------
print("_build_prompt:")
p = gs._build_prompt("a coffee ad", max_words=30)
check("includes the brief", "a coffee ad" in p)
check("includes the word budget", "30 words" in p)
check("forbids markdown/quotes", "no markdown" in p.lower() and "quotation" in p.lower())

# --- _clean ------------------------------------------------------------------
print("_clean:")
check("strips code fence", gs._clean("```\nhello world\n```") == "hello world")
check("strips language fence", gs._clean("```text\nhi there\n```") == "hi there")
check('strips wrapping "quotes"', gs._clean('"spoken line"') == "spoken line")
check("strips smart quotes", gs._clean("“spoken line”") == "spoken line")
check("strips 'Script:' label", gs._clean("Script: say this") == "say this")
check("leaves clean text untouched", gs._clean("just words") == "just words")

# --- parse_response ----------------------------------------------------------
print("parse_response:")
check("extracts text",
      gs.parse_response({"candidates": [{"content": {"parts": [{"text": "hi"}]}}]}) == "hi")
check("joins multiple parts",
      gs.parse_response({"candidates": [{"content": {"parts": [{"text": "a "}, {"text": "b"}]}}]}) == "a b")
try:
    gs.parse_response({"promptFeedback": {"blockReason": "SAFETY"}})
    check("no candidates raises", False)
except RuntimeError:
    check("no candidates raises", True)
try:
    gs.parse_response({"candidates": [{"content": {"parts": [{"text": "   "}]}}]})
    check("empty text raises", False)
except RuntimeError:
    check("empty text raises", True)

# --- generate_script: validation ---------------------------------------------
print("generate_script validation:")
try:
    gs.generate_script("   ", key="k")
    check("empty brief raises ValueError", False)
except ValueError:
    check("empty brief raises ValueError", True)

with patch.object(gs, "load_key", return_value=None):
    try:
        gs.generate_script("a brief")  # no key passed, loader returns None
        check("missing key raises ValueError", False)
    except ValueError:
        check("missing key raises ValueError", True)

# --- generate_script: happy path (mocked HTTP) -------------------------------
print("generate_script happy path:")
with patch.object(gs.requests, "post", return_value=_fake_response(text_payload='"Sip happy."')) as mpost:
    out = gs.generate_script("a coffee ad", max_words=20, model="gemini-2.0-flash", key="SECRET")
    check("returns cleaned text", out == "Sip happy.", out)
    # Assert the request shape without depending on call kwargs ordering.
    called_url = mpost.call_args.args[0] if mpost.call_args.args else mpost.call_args.kwargs.get("url", "")
    check("URL targets the model", "models/gemini-2.0-flash:generateContent" in called_url)
    # Security: key must travel in the header, NEVER in the URL (where requests exceptions
    # / access logs would leak it). Lock both the presence and the absence.
    sent_headers = mpost.call_args.kwargs.get("headers", {})
    check("key sent in x-goog-api-key header", sent_headers.get("x-goog-api-key") == "SECRET")
    check("key NOT in URL (no leak)", "SECRET" not in called_url and "key=" not in called_url)
    body = mpost.call_args.kwargs.get("json", {})
    sent_text = body["contents"][0]["parts"][0]["text"]
    check("body carries the brief", "a coffee ad" in sent_text)
    # Regression lock: thinking MUST be disabled, else gemini-2.5+ truncates the script
    # (thought tokens eat the output budget — see gemini_script.generate_script).
    gen_cfg = body.get("generationConfig", {})
    check("disables thinking (budget 0)",
          gen_cfg.get("thinkingConfig", {}).get("thinkingBudget") == 0)
    check("generous output token budget", gen_cfg.get("maxOutputTokens", 0) >= 512)

# --- generate_script: HTTP error ---------------------------------------------
print("generate_script error handling:")
with patch.object(gs.requests, "post", return_value=_fake_response(status=503)):
    try:
        gs.generate_script("a brief", key="k")
        check("non-200 raises RuntimeError", False)
    except RuntimeError:
        check("non-200 raises RuntimeError", True)


print()
if FAILS:
    print(f"FAILED ({len(FAILS)}): {', '.join(FAILS)}")
    sys.exit(1)
print("ALL PASS")
