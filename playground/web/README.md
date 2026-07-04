# Miso Studio — Web Frontend

React + Vite + shadcn/ui frontend for the MisoTTS playground.

## Development

```bash
pnpm install
pnpm dev        # starts Vite dev server (default :5173)
```

The Vite dev server proxies `/api/*` requests to `http://localhost:7860` (FastAPI).
Start the FastAPI backend first: `cd .. && .venv/bin/python server.py`

## Build

```bash
pnpm build      # outputs to playground/web/dist
```

FastAPI serves the built app from `dist/` at `/`. The legacy `static/index.html` is
preserved as a fallback if `dist/index.html` is missing.

## Incremental-audio invariant

Take cards in the Results grid MUST NOT remount their `<audio>` elements during polling.
This is guaranteed by:
- Each take card is `key={take.i}` (stable index, never re-keyed by array position).
- Visual ordering is done via CSS `order` on the wrapper div — the source array is never reordered.
- `TakeCard` is wrapped in `React.memo` so unrelated poll updates don't re-render a playing card.

**Never break this invariant** — remounting `<audio>` kills in-progress playback.
