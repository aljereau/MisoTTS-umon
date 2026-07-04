#!/bin/bash
# Autonomous overnight voiceover build: full generation, then verify + re-pass any clip
# that isn't clean (fresh seeds each round) until everything passes or rounds are spent.
# Delivers a clean assembled VO + a verification report by morning. Nothing wrong ships
# silently — every clip is ASR-verified and re-generated until it passes or is flagged.
set -u
cd /home/aljereau/git/MisoTTS-umon
PY=.venv/bin/python
FILTER='FutureWarning|weights_only|self\.load_state|pydub|Fetching 13|RuntimeWarning|UserWarning|triton'
stamp() { date '+%H:%M:%S'; }

echo "[overnight $(stamp)] === FULL GENERATION START (ref=reference_lively, temp 0.75, topk 40, 5 attempts) ==="
$PY scripts/generate_voiceover.py 2>&1 | grep -avE "$FILTER"

for round in 1 2 3 4; do
  fails=$($PY scripts/verify_voiceover.py --list-failures 2>/dev/null)
  if [ -z "$fails" ]; then
    echo "[overnight $(stamp)] all clips clean (after $((round-1)) re-pass rounds)"
    break
  fi
  echo "[overnight $(stamp)] === RE-PASS ROUND $round on: $fails ==="
  for id in $fails; do rm -f "output/voiceover_lively/sentences/$id.wav"; done
  $PY scripts/generate_voiceover.py --seed-offset $((round * 50000)) 2>&1 | grep -avE "$FILTER"
done

echo "[overnight $(stamp)] === FINAL VERIFICATION ==="
$PY scripts/verify_voiceover.py 2>&1 | grep -avE "$FILTER"
echo "[overnight $(stamp)] === DONE.  full VO: output/voiceover_lively/voiceover_full.wav ==="
