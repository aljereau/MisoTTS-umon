"""Generate logo concepts for the Miso Playground via Google Gemini Imagen 4.0.
(OpenAI is billing-blocked.) Loads keys from the repo .env (never echoed).
Generates self-contained app-icon tiles (own gradient background) so no transparency
is needed and they sit clean on the light UI. Saves PNGs to playground/static/.
"""
import base64
import os
import sys

import requests

REPO = "/home/aljereau/git/MisoTTS-umon"
OUT = f"{REPO}/playground/static"
MODEL = "imagen-4.0-generate-001"


def load_env():
    env = {}
    with open(f"{REPO}/.env") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


CONCEPTS = {
    "logo-orb": "A premium app-icon for 'Miso', an AI voice studio. A rounded-square (squircle) app icon tile with a smooth gradient background going from deep indigo to violet to soft cyan. Centered on it, a clean glossy 3D orb with a luminous white sound-waveform arcing through its middle, subtle inner glow and soft reflection. Modern, minimal, premium tech aesthetic like a top App Store icon. No text, no letters. Square 1:1.",
    "logo-wave": "A premium minimalist app icon for an AI voice studio called Miso. A rounded-square tile with a soft indigo-to-violet gradient background, and a crisp clean white sound-wave / audio equalizer bars motif centered on it, with a subtle glassy highlight and gentle depth. Flat-modern premium SaaS app-icon style. No text. Square 1:1.",
    "logo-m-mark": "A premium app icon: a rounded-square tile with a vibrant violet-to-cyan gradient background, and centered on it a clean monogram letter 'M' formed out of smooth rounded vertical audio waveform bars of varying heights, in white. Modern geometric tech brand mark for an AI voice app. Minimal, glossy, premium. No other text. Square 1:1.",
}


def imagen(key, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:predict?key={key}"
    body = {"instances": [{"prompt": prompt}],
            "parameters": {"sampleCount": 1, "aspectRatio": "1:1", "personGeneration": "dont_allow"}}
    r = requests.post(url, json=body, timeout=240)
    if r.status_code != 200:
        raise RuntimeError(f"imagen {r.status_code}: {r.text[:400]}")
    preds = r.json().get("predictions") or []
    if not preds or "bytesBase64Encoded" not in preds[0]:
        raise RuntimeError(f"no image in response: {str(r.json())[:300]}")
    return base64.b64decode(preds[0]["bytesBase64Encoded"])


def main():
    env = load_env()
    key = env.get("GEMINI_API_KEY")
    if not key:
        print("no GEMINI_API_KEY in .env")
        sys.exit(1)
    for name, prompt in CONCEPTS.items():
        try:
            data = imagen(key, prompt)
        except Exception as e:
            print(f"{name}: FAILED {e}")
            continue
        path = os.path.join(OUT, f"{name}.png")
        with open(path, "wb") as f:
            f.write(data)
        print(f"{name}: saved ({len(data)//1024} KB) -> {path}")


if __name__ == "__main__":
    main()
