"""MisoTTS Playground — local-ElevenLabs backend.

Loads the 8B MisoTTS model ONCE and keeps it warm, then serves a voice library and
best-of-N generation over HTTP so the dashboard can drive every knob (text,
temperature, top-k, seed, length, number of takes) and pick the take that actually
sounds like the chosen voice.

The cloning fix lives here: because MisoTTS/CSM is a base model that rolls a slightly
different voice each generation, we generate N takes and score every one against the
reference with WavLM speaker verification (scripts/speaker_sim.py). The highest-
similarity take is flagged "best" — that's how you get a clone that sounds like you.

Generation is long and CPU-bound, so it runs on a single background worker thread; the
HTTP API stays responsive and the dashboard polls job status, showing each take as it
lands.

Run:  .venv/bin/python playground/server.py   (serves http://localhost:7860)
"""
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import uuid

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "scripts"))

os.environ["NO_TORCH_COMPILE"] = "1"
os.environ.setdefault("HF_HUB_ETAG_TIMEOUT", "60")

import imageio_ffmpeg
import torch
import torchaudio
import uvicorn
from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import gemini_script as gscript  # Gemini-backed script generator (POST /api/script)
import gemini_tts as gtts  # Gemini TTS — voice source for prompt-designed voices
import generate_voiceover as gv  # warm model helpers + tokenizer mirror (side effect on import)
import speaker_sim as ss
import voiceover_qc as qc

VOICES_DIR = os.path.join(ROOT, "voices")
GEN_DIR = os.path.join(ROOT, "generated")
STATIC = os.path.join(ROOT, "static")
DIST = os.path.join(ROOT, "web", "dist")
os.makedirs(VOICES_DIR, exist_ok=True)
os.makedirs(GEN_DIR, exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

# Feedback dataset: keep/trash verdicts + reasons accumulate here as one JSON line each.
# This is preference data for improvement (gate calibration now, fine-tuning later).
FEEDBACK_DIR = os.path.join(ROOT, "feedback")
os.makedirs(FEEDBACK_DIR, exist_ok=True)
FEEDBACK_LOG = os.path.join(FEEDBACK_DIR, "feedback.jsonl")

# Path-traversal guards: ids/filenames from HTTP must never escape their base dir.
_VID_RE = re.compile(r"^[a-z0-9-]{1,40}$")          # voice ids
_FN_RE = re.compile(r"^[A-Za-z0-9_-]+\.wav$")        # generated take filenames


def _contained(path, base):
    """Realpath of `path` if it stays inside `base`, else None."""
    rp = os.path.realpath(path)
    return rp if rp.startswith(os.path.realpath(base) + os.sep) else None


def log(stage, **kw):
    print(f"[{time.strftime('%H:%M:%S')}] {stage:16s} " + " ".join(f"{k}={v}" for k, v in kw.items()), flush=True)


# This server is designed to stay warm indefinitely, so generated WAVs (per-take +
# stitched narrations) would accumulate in GEN_DIR forever. Prune files older than the
# retention window on each new generation — recent results stay playable. 7 days so the
# UI's persisted clip history (localStorage) keeps working across sessions, not just runs.
RETENTION_HOURS = 168


def _prune_gen_dir():
    """Best-effort prune of GEN_DIR files older than RETENTION_HOURS. Never raises into
    the request path — a cleanup failure must not fail a generation."""
    try:
        cutoff = time.time() - RETENTION_HOURS * 3600
        for fn in os.listdir(GEN_DIR):
            p = os.path.join(GEN_DIR, fn)
            if os.path.isfile(p) and os.path.getmtime(p) < cutoff:
                os.remove(p)
    except Exception as e:
        log("gen.prune.error", err=f"{type(e).__name__}: {e}")


# ---------------------------------------------------------------------------
# Warm engine (one model, loaded once)
# ---------------------------------------------------------------------------
class Engine:
    def __init__(self):
        self.gen = None
        self.ready = False
        self.error = None
        self._voice_cache = {}  # voice_id -> (VoicePrint, ref_segment)

    def load(self):
        try:
            log("engine.load", device="cpu", dtype="float32")
            t0 = time.time()
            self.gen = gv.load_miso_8b(device="cpu", model_path_or_repo_id="MisoLabs/MisoTTS", dtype=torch.float32)
            gv.SR = self.gen.sample_rate
            gv.WindowCache(self.gen)  # memoize reference encodes across generations
            qc.get_asr()  # warm ASR
            ss._load()  # warm WavLM speaker model
            self.ready = True
            log("engine.ready", secs=round(time.time() - t0, 0), sr=gv.SR)
        except Exception as e:  # surface load failure to the UI rather than dying silently
            self.error = f"{type(e).__name__}: {e}"
            log("engine.error", err=self.error)

    def voice_assets(self, voice_id):
        if voice_id not in self._voice_cache:
            wav = os.path.join(VOICES_DIR, voice_id, "ref.wav")
            meta = json.load(open(os.path.join(VOICES_DIR, voice_id, "meta.json")))
            ref, sr = torchaudio.load(wav)
            ref = ref.mean(dim=0)
            if sr != gv.SR:
                ref = torchaudio.functional.resample(ref, sr, gv.SR)
            ref_seg = gv.keyed_segment(0, meta["transcript"], ref, f"__ref__{voice_id}")
            vp = ss.VoicePrint(gv.to_np(ref), gv.SR)
            self._voice_cache[voice_id] = (vp, ref_seg)
        return self._voice_cache[voice_id]

    def generate_take(self, text, ref_seg, temperature, topk, seed, max_ms):
        torch.manual_seed(int(seed))
        raw = self.gen.generate(text=text, speaker=0, context=[ref_seg],
                                max_audio_length_ms=int(max_ms), temperature=float(temperature),
                                topk=int(topk)).cpu()
        return gv.post_process(raw)


engine = Engine()


# ---------------------------------------------------------------------------
# Job queue (single worker; generation is sequential + CPU-bound)
# ---------------------------------------------------------------------------
class Jobs:
    def __init__(self):
        self.q = queue.Queue()
        self.jobs = {}
        self.lock = threading.Lock()

    def submit(self, spec):
        jid = uuid.uuid4().hex[:12]
        with self.lock:
            self.jobs[jid] = dict(id=jid, status="queued", spec=spec, takes=[], best=None,
                                  error=None, created=time.time())
        self.q.put(jid)
        return jid

    def add_done(self, spec, takes, best):
        """Register an already-complete job (no worker queue) — used for fast Gemini-TTS
        generation, which produces a single take inline and needs no best-of-N selection."""
        jid = uuid.uuid4().hex[:12]
        with self.lock:
            self.jobs[jid] = dict(id=jid, status="done", spec=spec, takes=takes, best=best,
                                  error=None, created=time.time())
        return jid

    def get(self, jid):
        with self.lock:
            return json.loads(json.dumps(self.jobs[jid])) if jid in self.jobs else None

    def _set(self, jid, **kw):
        with self.lock:
            self.jobs[jid].update(kw)

    def _add_take(self, jid, take):
        with self.lock:
            takes = self.jobs[jid]["takes"]
            takes.append(take)
            # best = highest speaker-similarity AMONG takes that pass words+pitch gates;
            # if none pass, highest similarity overall (flagged). errors excluded.
            def scored(t):
                return t.get("similarity") is not None
            def gate_ok(t):
                return (scored(t) and (t.get("wer") is None or t["wer"] <= 0.45)
                        and (t.get("terminal") is None or t["terminal"] <= 1.5))
            pool = [t for t in takes if gate_ok(t)] or [t for t in takes if scored(t)]
            self.jobs[jid]["best"] = max(pool, key=lambda t: t["similarity"])["i"] if pool else None

    def worker(self):
        while True:
            jid = self.q.get()
            try:
                self._run(jid)
            except Exception as e:
                log("job.error", jid=jid, err=f"{type(e).__name__}: {e}")
                self._set(jid, status="error", error=f"{type(e).__name__}: {e}")

    def _run(self, jid):
        spec = self.get(jid)["spec"]
        vp, ref_seg = engine.voice_assets(spec["voice_id"])
        self._set(jid, status="running")
        base = spec.get("seed")
        if base in (None, "", 0):
            base = int(time.time() * 7) % 100000
        n = int(spec["n_takes"])
        log("job.start", jid=jid, voice=spec["voice_id"], n=n, temp=spec["temperature"], topk=spec["topk"])
        for i in range(n):
            seed = int(base) + i * 9173
            t0 = time.time()
            try:  # one bad seed (e.g. 'Inputs too long') marks THAT take, never the batch
                proc = engine.generate_take(spec["text"], ref_seg, spec["temperature"], spec["topk"], seed, spec["max_ms"])
                y = gv.to_np(proc)
                sim = vp.score(y, gv.SR)
                tr = qc.transcribe(y)
                wer = qc.word_error_rate(spec["text"], tr) if tr is not None else None
                term = qc.terminal_intonation_semitones(y)
                fn = f"{jid}_{i}.wav"
                torchaudio.save(os.path.join(GEN_DIR, fn), proc.unsqueeze(0), gv.SR)
                take = dict(i=i, seed=seed, wav=f"/api/audio/{fn}", similarity=round(float(sim), 3),
                            matches=bool(sim >= ss.THRESHOLD), wer=round(wer, 2) if wer is not None else None,
                            terminal=round(term, 1) if term is not None else None, transcript=tr,
                            dur=round(len(y) / gv.SR, 2), secs=round(time.time() - t0, 0), error=None)
                log("job.take", jid=jid, i=i, sim=take["similarity"], wer=take["wer"], secs=take["secs"])
            except Exception as e:
                take = dict(i=i, seed=seed, wav=None, similarity=None, matches=False, wer=None,
                            terminal=None, transcript=None, dur=None, secs=round(time.time() - t0, 0),
                            error=f"{type(e).__name__}: {e}")
                log("job.take.error", jid=jid, i=i, err=take["error"])
            self._add_take(jid, take)
        self._set(jid, status="done")
        log("job.done", jid=jid)


jobs = Jobs()


# ---------------------------------------------------------------------------
# Voice library helpers
# ---------------------------------------------------------------------------
def list_voices():
    out = []
    for vid in sorted(os.listdir(VOICES_DIR)):
        meta_path = os.path.join(VOICES_DIR, vid, "meta.json")
        if os.path.isfile(meta_path):
            out.append(json.load(open(meta_path)))
    return out


def transcribe_file(wav_path):
    import librosa
    y = librosa.load(wav_path, sr=qc.SR, mono=True)[0]
    return qc.transcribe(y) or ""


def _prep_reference(wav_path):
    """DC-offset removal + peak-normalize a reference WAV in place, returning its duration.
    CSM clones levels/room, so the clone anchor must be clean. Shared by uploaded clones
    and Gemini-designed voices."""
    import numpy as np
    import soundfile as sf
    yv, srv = sf.read(wav_path)
    yv = np.asarray(yv, dtype=np.float32)
    if yv.ndim > 1:
        yv = yv.mean(axis=1)
    yv = yv - float(yv.mean())
    pk = float(np.max(np.abs(yv))) or 1.0
    sf.write(wav_path, (yv * (0.97 / pk)).astype(np.float32), srv)
    return round(sf.info(wav_path).duration, 1)


def voice_meta(vid):
    """Load a voice's meta.json with engine/source defaults (older clones predate the fields)."""
    p = os.path.join(VOICES_DIR, vid, "meta.json")
    if not os.path.isfile(p):
        return None
    m = json.load(open(p))
    m.setdefault("engine", "miso")
    m.setdefault("source", "clone")
    return m


# The neutral sentence a designed voice "speaks" once on creation — its reference clip
# (a preview AND the clone anchor for baking). Localized so you hear it in your language.
_DESIGN_REF = {
    "en": "Hi there, this is the voice you just designed. I can read anything you write, in a clear and natural style.",
    "nl": "Hallo, dit is de stem die je zojuist hebt gemaakt. Ik kan alles voorlezen wat je typt, op een heldere en natuurlijke manier.",
}


def _design_ref_text(language):
    return _DESIGN_REF.get(language, _DESIGN_REF["en"])


def _default_max_ms(text: str) -> int:
    """Default hard length cap (ms) for a generation, derived from word count.

    MisoTTS has no content-aware stop — you pass `max_audio_length_ms` and it generates up to
    it, so an under-budget truncates speech and an over-budget wastes CPU on trailing silence.
    Estimate duration at ~2.2 words/sec (the same base rate as generate_voiceover.py:439), pad
    1.6x + 2.5s for pauses and sentence tails, then clamp to a sane [4s, 20s] window. Shared by
    POST /api/generate (studio best-of-N) and POST /api/speak (the Splitter bridge)."""
    words = len(text.split())
    return int(min(20000, max(4000, (words / 2.2 * 1.6 + 2.5) * 1000)))


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(title="MisoTTS Playground")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
# Mount built React app assets — only if dist exists (server still boots during development)
if os.path.isdir(os.path.join(DIST, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")


@app.on_event("startup")
def _startup():
    threading.Thread(target=engine.load, daemon=True).start()
    threading.Thread(target=jobs.worker, daemon=True).start()


@app.get("/", response_class=HTMLResponse)
def index():
    """Serve the frontend.

    Priority: built React app (playground/web/dist/index.html) when it exists,
    falling back to legacy static/index.html. This lets the server boot without
    a prior `pnpm build` and keeps the legacy UI as a safe fallback.
    """
    dist_index = os.path.join(DIST, "index.html")
    if os.path.isfile(dist_index):
        # Structured log: which UI is being served (honors LOGS rule)
        log("index.serve", ui="react_dist", path=dist_index)
        return open(dist_index).read()
    # Legacy fallback — keep this until the React build is validated end-to-end
    log("index.serve", ui="legacy_static", path=os.path.join(STATIC, "index.html"))
    return open(os.path.join(STATIC, "index.html")).read()


@app.get("/api/health")
def health():
    return {"ready": engine.ready, "error": engine.error,
            "threshold": ss.THRESHOLD, "sr": gv.SR if engine.ready else None}


@app.get("/api/voices")
def get_voices():
    return list_voices()


@app.post("/api/voices")
async def add_voice(file: UploadFile, name: str = Form(...), transcript: str = Form("")):
    vid = "".join(c for c in name.lower().replace(" ", "-") if c.isalnum() or c == "-")[:40] or uuid.uuid4().hex[:8]
    if not _VID_RE.match(vid):
        raise HTTPException(400, "invalid voice name")
    vdir = os.path.join(VOICES_DIR, vid)
    os.makedirs(vdir, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(file.filename or "upload"))[:80]
    raw = os.path.join(vdir, "raw_" + safe_name)
    if not _contained(raw, vdir):
        raise HTTPException(400, "invalid filename")
    with open(raw, "wb") as f:
        f.write(await file.read())
    wav = os.path.join(vdir, "ref.wav")
    try:
        subprocess.run([FFMPEG, "-y", "-i", raw, "-ac", "1", "-ar", "24000", "-sample_fmt", "s16", wav],
                       check=True, capture_output=True)
    except subprocess.CalledProcessError as e:
        raise HTTPException(400, f"could not decode audio: {e.stderr.decode()[-300:]}")
    os.remove(raw)
    seconds = _prep_reference(wav)
    if not transcript.strip():
        transcript = transcribe_file(wav)
    meta = dict(id=vid, name=name, transcript=transcript.strip(), seconds=seconds,
                engine="miso", source="clone")
    json.dump(meta, open(os.path.join(vdir, "meta.json"), "w"), indent=2)
    engine._voice_cache.pop(vid, None)
    log("voice.add", id=vid, seconds=meta["seconds"])
    return meta


@app.get("/api/voices/{vid}/audio")
def voice_audio(vid):
    if not _VID_RE.match(vid):
        raise HTTPException(404, "not found")
    path = _contained(os.path.join(VOICES_DIR, vid, "ref.wav"), VOICES_DIR)
    if not path or not os.path.isfile(path):
        raise HTTPException(404, "not found")
    return FileResponse(path, media_type="audio/wav")


@app.delete("/api/voices/{vid}")
def del_voice(vid):
    import shutil
    if not _VID_RE.match(vid):
        raise HTTPException(400, "bad voice id")
    d = _contained(os.path.join(VOICES_DIR, vid), VOICES_DIR)
    if d and os.path.isdir(d):
        shutil.rmtree(d)
        engine._voice_cache.pop(vid, None)
    return {"ok": True}


def _generate_gemini(vid, meta, text):
    """Generate one take inline via Gemini TTS and register a completed single-take job.
    Fast (no model queue, no best-of-N) — Gemini voices don't need similarity selection.
    Returns the job id. The take carries no similarity/WER (those are clone-only metrics)."""
    import soundfile as sf
    t0 = time.time()
    try:
        wav_bytes = gtts.synthesize(text, meta["base_voice"], meta.get("style") or None)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:  # Gemini HTTP/parse/network — upstream
        log("gen.gemini.error", vid=vid, err=f"{type(e).__name__}: {e}")
        raise HTTPException(502, "gemini generation failed")
    jid = uuid.uuid4().hex[:12]
    fn = f"{jid}_0.wav"
    with open(os.path.join(GEN_DIR, fn), "wb") as f:
        f.write(wav_bytes)
    dur = round(sf.info(os.path.join(GEN_DIR, fn)).duration, 2)
    take = dict(i=0, seed=None, wav=f"/api/audio/{fn}", similarity=None, matches=None,
                wer=None, terminal=None, transcript=None, dur=dur,
                secs=round(time.time() - t0, 0), error=None)
    log("gen.gemini", vid=vid, voice=meta["base_voice"], dur=dur, secs=take["secs"])
    return jobs.add_done(dict(voice_id=vid, text=text, engine="gemini"), [take], 0)


@app.post("/api/generate")
def generate(spec: dict):
    vid = spec.get("voice_id")
    if not vid or not _VID_RE.match(str(vid)) or not os.path.isdir(os.path.join(VOICES_DIR, vid)):
        raise HTTPException(400, "unknown voice_id")
    text = (spec.get("text") or "").strip()
    if not text:  # empty/whitespace text would queue N garbage takes — reject like the other routes
        raise HTTPException(400, "empty text")
    _prune_gen_dir()  # bound GEN_DIR before this job writes more takes
    meta = voice_meta(vid)
    if meta and meta.get("engine") == "gemini":
        return {"job_id": _generate_gemini(vid, meta, text)}  # instant, works even during model warmup
    # MisoTTS clone path requires the warm 8B model.
    if not engine.ready:
        raise HTTPException(503, "model still loading")
    spec = dict(voice_id=vid, text=text, temperature=float(spec.get("temperature", 0.75)),
                topk=int(spec.get("topk", 40)), seed=spec.get("seed"),
                n_takes=max(1, min(8, int(spec.get("n_takes", 3)))),
                max_ms=int(spec.get("max_ms", _default_max_ms(text))))
    return {"job_id": jobs.submit(spec)}


@app.get("/api/jobs/{jid}")
def job_status(jid):
    j = jobs.get(jid)
    if j is None:
        raise HTTPException(404, "no such job")
    j.pop("spec", None)
    return j


@app.get("/api/audio/{fn}")
def audio(fn):
    if not _FN_RE.match(fn):
        raise HTTPException(404, "not found")
    path = _contained(os.path.join(GEN_DIR, fn), GEN_DIR)
    if not path or not os.path.isfile(path):
        raise HTTPException(404, "not found")
    return FileResponse(path, media_type="audio/wav")


@app.post("/api/speak")
def speak(spec: dict):
    """Synthesize ONE take of `text` in voice `voice_id` and return the audio URL plus
    per-word timestamps — the bridge Splitter's synced 'karaoke' reader (mode B) calls to
    keep its word-by-word display in lockstep with the spoken audio.

    Body:    {text, voice_id, temperature?=0.75, topk?=40, seed?, max_ms?}
    Returns: {wav, duration, sample_rate, words:[{word,start,end}], transcript,
              similarity, matches, seed, voice_id}

    Contrast with POST /api/generate: that is an async best-of-N job queue that drives the
    studio UI (submit -> poll /api/jobs/{id}). /api/speak is instead a single SYNCHRONOUS
    take, because an interactive client wants "speak this now" — the audio and its word times
    returned in one blocking call, not a poll loop. Word times come from faster-whisper
    alignment of the produced audio (qc.word_timestamps); `similarity` is the WavLM speaker
    score against the voice's reference so the caller can judge clone fidelity. English only.

    Errors: 400 (unknown/empty voice_id or text; or a Gemini preview voice — bake it to a
                 MisoTTS clone first, since /api/speak is the clone path),
            503 (MisoTTS 8B model still warming up)."""
    vid = spec.get("voice_id")
    if not vid or not _VID_RE.match(str(vid)) or not os.path.isdir(os.path.join(VOICES_DIR, vid)):
        raise HTTPException(400, "unknown voice_id")
    text = (spec.get("text") or "").strip()
    if not text:
        raise HTTPException(400, "empty text")
    meta = voice_meta(vid)
    if meta and meta.get("engine") == "gemini":
        # /api/speak is the MisoTTS clone path. An un-baked Gemini preview voice has no clone
        # anchor (ref.wav), so generate_take can't run — direct the caller to bake it first.
        raise HTTPException(400, "speak requires a MisoTTS clone voice; bake this Gemini voice first")
    if not engine.ready:
        raise HTTPException(503, "model still loading")
    _prune_gen_dir()  # bound GEN_DIR before writing another take
    vp, ref_seg = engine.voice_assets(vid)
    temperature = float(spec.get("temperature", 0.75))
    topk = int(spec.get("topk", 40))
    seed = spec.get("seed")
    if seed in (None, "", 0):  # mirror the job worker's seed default so takes stay reproducible
        seed = int(time.time() * 7) % 100000
    max_ms = int(spec.get("max_ms", _default_max_ms(text)))
    t0 = time.time()
    try:
        proc = engine.generate_take(text, ref_seg, temperature, topk, int(seed), max_ms)
    except ValueError as e:
        # generator raises ValueError("Inputs too long...") when reference + text + requested
        # length exceed the 2048-token window. Splitter captures ARBITRARY selections (a whole
        # article is a realistic input), so this is a client-shaped error, not a server fault:
        # return 400 with guidance rather than a raw 500 traceback. Caller should chunk by sentence.
        log("speak.reject", vid=vid, words_in=len(text.split()), max_ms=max_ms, err=str(e))
        raise HTTPException(400, "text too long for the model's context window — send fewer words "
                                 "(chunk by sentence) or a smaller max_ms")
    except Exception as e:  # model/runtime failure — clean 500 + structured log, never a raw traceback
        log("speak.error", vid=vid, words_in=len(text.split()), err=f"{type(e).__name__}: {e}")
        raise HTTPException(500, "speech generation failed")
    y = gv.to_np(proc)
    fn = f"speak_{uuid.uuid4().hex[:12]}.wav"
    torchaudio.save(os.path.join(GEN_DIR, fn), proc.unsqueeze(0), gv.SR)
    # Alignment is best-effort: the audio (mode A) must survive an ASR hiccup, so a failure here
    # degrades to words=[] (mode B off) instead of failing the whole call. Logged, never silent.
    try:
        words = qc.word_timestamps(y)  # ASR alignment of the audio we just made -> Splitter's sync
    except Exception as e:
        log("speak.align.error", vid=vid, err=f"{type(e).__name__}: {e}")
        words = []
    dur = round(len(y) / gv.SR, 2)
    sim = float(vp.score(y, gv.SR))
    log("speak", vid=vid, dur=dur, words=len(words), sim=round(sim, 3), secs=round(time.time() - t0, 0))
    return {"wav": f"/api/audio/{fn}", "duration": dur, "sample_rate": gv.SR,
            "words": words, "transcript": " ".join(w["word"] for w in words),
            "similarity": round(sim, 3), "matches": bool(sim >= ss.THRESHOLD),
            "seed": int(seed), "voice_id": vid}


@app.post("/api/script")
def gen_script(spec: dict):
    """Turn a one-line brief into a speakable voiceover script via Gemini.

    Body: {prompt: str, max_words?: int}. Returns {script: str}.
    Errors: 400 (empty prompt / no key configured), 502 (upstream Gemini failure).
    """
    brief = (spec.get("prompt") or "").strip()
    if not brief:
        raise HTTPException(400, "empty prompt")
    if len(brief) > 2000:  # bound the upstream payload (this string is sent to Gemini)
        raise HTTPException(400, "prompt too long")
    max_words = max(10, min(300, int(spec.get("max_words", 90))))
    try:
        script = gscript.generate_script(brief, max_words=max_words)
    except ValueError as e:  # empty prompt or missing GEMINI_API_KEY — caller's fault / config
        log("script.error", kind="value", err=str(e))
        raise HTTPException(400, str(e))
    except Exception as e:  # Gemini HTTP error, parse failure, network — upstream
        # Log server-side only; never echo the upstream error to the client (it can carry
        # request internals). The API key can't leak here — gemini_script sends it as a
        # header, not in the URL — but a generic client message is the safe default.
        log("script.error", kind="upstream", err=f"{type(e).__name__}: {e}")
        raise HTTPException(502, "script generation failed")
    log("script.ok", words=len(script.split()), prompt_chars=len(brief))
    return {"script": script}


@app.post("/api/stitch")
def stitch(spec: dict):
    """Concatenate chosen take WAVs into one narration file.

    Body: {takes: [filename, ...], gap_ms?: int}. Filenames are the bare
    "{jid}_{i}.wav" names already produced by generation (served at /api/audio).
    Returns {wav, dur, lines}. Reuses the gap-and-concat assembly from the offline
    voiceover driver (scripts/generate_voiceover.py::assemble).
    """
    names = spec.get("takes") or []
    if not names:
        raise HTTPException(400, "no takes to stitch")
    if len(names) > 200:  # bound the number of files we load + concatenate
        raise HTTPException(400, "too many takes")
    gap_ms = max(0, min(2000, int(spec.get("gap_ms", 350))))
    gap = torch.zeros(int(gv.SR * gap_ms / 1000))
    parts = []
    for i, fn in enumerate(names):
        if not isinstance(fn, str) or not _FN_RE.match(fn):  # same guard as /api/audio
            raise HTTPException(400, f"bad take filename: {fn}")
        path = _contained(os.path.join(GEN_DIR, fn), GEN_DIR)
        if not path or not os.path.isfile(path):
            raise HTTPException(404, f"missing take: {fn}")
        w, sr = torchaudio.load(path)
        w = w.mean(dim=0)
        if sr != gv.SR:
            w = torchaudio.functional.resample(w, sr, gv.SR)
        if i:
            parts.append(gap)  # silence between lines, not before the first
        parts.append(w)
    full = torch.cat(parts)
    out = f"narration_{uuid.uuid4().hex[:10]}.wav"
    torchaudio.save(os.path.join(GEN_DIR, out), full.unsqueeze(0), gv.SR)
    dur = round(full.shape[0] / gv.SR, 2)
    log("stitch.ok", lines=len(names), gap_ms=gap_ms, dur=dur, out=out)
    return {"wav": f"/api/audio/{out}", "dur": dur, "lines": len(names)}


@app.post("/api/feedback")
def feedback(entry: dict):
    """Record a keep/trash verdict on a generated take — the preference dataset that drives
    improvement. Appends one JSON line to feedback/feedback.jsonl. Captures the full picture:
    what produced the take (settings), how the gate scored it (metrics), and the human verdict
    + reasons. Returns {ok}."""
    verdict = entry.get("verdict")
    if verdict not in ("keep", "trash"):
        raise HTTPException(400, "verdict must be 'keep' or 'trash'")
    rec = dict(
        ts=round(time.time()),
        voice_id=str(entry.get("voice_id") or "")[:40],
        engine=str(entry.get("engine") or "")[:16],
        text=str(entry.get("text") or "")[:2000],
        wav=str(entry.get("wav") or "")[:200],
        verdict=verdict,
        reasons=[str(r)[:40] for r in (entry.get("reasons") or [])][:12],
        note=str(entry.get("note") or "")[:500],
        settings=entry.get("settings") if isinstance(entry.get("settings"), dict) else {},
        metrics=entry.get("metrics") if isinstance(entry.get("metrics"), dict) else {},
    )
    with open(FEEDBACK_LOG, "a") as f:
        f.write(json.dumps(rec) + "\n")
    log("feedback", verdict=verdict, voice=rec["voice_id"], reasons="|".join(rec["reasons"]) or "-")
    return {"ok": True}


@app.get("/api/feedback/stats")
def feedback_stats():
    """Aggregate keep/trash counts + reason frequencies from the feedback log — a quick read
    on what the model gets wrong most."""
    keep = trash = 0
    reasons = {}
    if os.path.isfile(FEEDBACK_LOG):
        for line in open(FEEDBACK_LOG):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:  # a malformed line must not break stats
                continue
            if r.get("verdict") == "keep":
                keep += 1
            elif r.get("verdict") == "trash":
                trash += 1
            for reason in r.get("reasons") or []:
                reasons[reason] = reasons.get(reason, 0) + 1
    return {"keep": keep, "trash": trash, "total": keep + trash,
            "reasons": dict(sorted(reasons.items(), key=lambda x: -x[1]))}


@app.get("/api/design/voices")
def design_voices():
    """The prebuilt Gemini voice palette for the voice builder."""
    return gtts.PREBUILT_VOICES


@app.post("/api/design/preview")
def design_preview(spec: dict):
    """Synthesize a quick, re-rollable sample for the voice builder. Returns {wav}."""
    base_voice = spec.get("base_voice")
    if not base_voice:
        raise HTTPException(400, "base_voice required")
    language = spec.get("language") or "en"
    text = (spec.get("text") or _design_ref_text(language)).strip()
    style = (spec.get("style") or "").strip()
    _prune_gen_dir()
    try:
        wav_bytes = gtts.synthesize(text, base_voice, style or None)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        log("design.preview.error", err=f"{type(e).__name__}: {e}")
        raise HTTPException(502, "preview failed")
    fn = f"preview_{uuid.uuid4().hex[:10]}.wav"
    with open(os.path.join(GEN_DIR, fn), "wb") as f:
        f.write(wav_bytes)
    log("design.preview", voice=base_voice, lang=language)
    return {"wav": f"/api/audio/{fn}"}


@app.post("/api/voices/design")
def design_voice(spec: dict):
    """Create a prompt-designed voice: synthesize a reference sample via Gemini TTS and save it
    as a normal voice (engine=gemini). The sample doubles as the clone anchor for later baking."""
    name = (spec.get("name") or "").strip()
    base_voice = spec.get("base_voice")
    if not name:
        raise HTTPException(400, "name required")
    if not base_voice:
        raise HTTPException(400, "base_voice required")
    style = (spec.get("style") or "").strip()
    description = (spec.get("description") or "").strip()
    language = spec.get("language") or "en"
    vid = "".join(c for c in name.lower().replace(" ", "-") if c.isalnum() or c == "-")[:40] or uuid.uuid4().hex[:8]
    if not _VID_RE.match(vid):
        raise HTTPException(400, "invalid voice name")
    ref_text = _design_ref_text(language)
    try:
        wav_bytes = gtts.synthesize(ref_text, base_voice, style or None)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        log("design.error", err=f"{type(e).__name__}: {e}")
        raise HTTPException(502, "voice design failed")
    vdir = os.path.join(VOICES_DIR, vid)
    os.makedirs(vdir, exist_ok=True)
    wav = os.path.join(vdir, "ref.wav")
    with open(wav, "wb") as f:
        f.write(wav_bytes)
    seconds = _prep_reference(wav)
    meta = dict(id=vid, name=name, transcript=ref_text, seconds=seconds,
                engine="gemini", source="design", base_voice=base_voice,
                style=style, description=description, language=language)
    json.dump(meta, open(os.path.join(vdir, "meta.json"), "w"), indent=2)
    engine._voice_cache.pop(vid, None)
    log("voice.design", id=vid, voice=base_voice, lang=language)
    return meta


@app.post("/api/voices/{vid}/bake")
def bake_voice(vid):
    """Bake a designed (gemini) voice into the MisoTTS pipeline: flip engine to 'miso' so
    generation uses best-of-N cloning of the saved reference sample. ref.wav + transcript
    already exist, so nothing else is needed."""
    if not _VID_RE.match(vid):
        raise HTTPException(400, "bad voice id")
    m = voice_meta(vid)
    if not m:
        raise HTTPException(404, "not found")
    m["engine"] = "miso"
    json.dump(m, open(os.path.join(VOICES_DIR, vid, "meta.json"), "w"), indent=2)
    engine._voice_cache.pop(vid, None)
    log("voice.bake", id=vid)
    return m


@app.get("/favicon.svg")
def favicon():
    """Serve the app icon. Vite emits public/ files (favicon.svg) to the dist ROOT,
    which is not under the /assets mount — without this route the tab icon 404s."""
    path = _contained(os.path.join(DIST, "favicon.svg"), DIST)
    if not path or not os.path.isfile(path):
        raise HTTPException(404, "not found")
    return FileResponse(path, media_type="image/svg+xml")


if __name__ == "__main__":
    log("startup", url="http://localhost:7860")
    uvicorn.run(app, host="0.0.0.0", port=7860, log_level="warning")
