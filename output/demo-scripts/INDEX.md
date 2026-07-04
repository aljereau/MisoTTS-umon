# UMON B2B — Demo Voiceover Scripts (drafts)

Grounded demo voiceover scripts for the UMON B2B staffing platform, one per feature, written in the same house style as the **Matching** demo and in the same TTS-ready form (Oomon / A.I. / C.V., numbers spelled out, commas+periods only) so they voice cleanly on the same MisoTTS pipeline (v3: temp 0.9, topk 50, cloned from `reference.wav`).

**How they were made:** one agent per feature read `~/git/umon/docs/<feature>/SUMMARY.md` (+ real frontend UI strings) and drafted a script; a second agent adversarially reviewed each for accuracy (no invented UI/numbers) and house-style/TTS compliance, then produced the final. These are **drafts for your review** — verify against the live UI before recording.

| # | Feature | Title | ~min | Scenes | Status |
|---|---------|-------|------|--------|--------|
| 1 | `vacancies` | Vacancies — building the brief | 2.1 | 7 | ✅ ready |
| 2 | `employees` | Employees — your profile and availability hub | 1.8 | 7 | ✅ ready |
| 3 | `cv-tailoring` | Tailor C.V. — rewrite a candidate to fit the vacancy | 2.2 | 6 | ✅ ready |
| 4 | `considerations` | Considerations — fairness and fit, without the bias | 2.2 | 5 | ✅ ready |
| 5 | `pipeline` | Pipeline — moving candidates through the stages | 2.3 | 8 | ✅ ready |
| 6 | `document-sharing` | Document Sharing — handing a verified profile to the person it belongs to | 2.1 | 7 | ✅ ready |
| 7 | `analytics` | Analytics and Privacy — what we measure, and your control over it | 1.5 | 5 | ⚠️ not recommended |

## Suggested narrative order

These chain into one end-to-end agency story (each ties to the next):

1. **Vacancies** — build the brief →
2. **Employees** — the talent pool the brief draws from →
3. **Matching** *(already produced — `output/voiceover/`)* — rank the pool →
4. **Considerations** — fairness/compliance on the shortlist →
5. **C.V. Tailoring** — polish the top picks for the client →
6. **Document sharing** — send the shortlist to the client →
7. **Pipeline** — track them through to placement.

## Reviewer notes (accuracy passes)

The review pass removed unverified UI strings/numbers per feature. Counts of items caught + corrected:

- **vacancies** — 11 accuracy fix(es), 3 style fix(es)
- **employees** — 14 accuracy fix(es), 6 style fix(es)
- **cv-tailoring** — 3 accuracy fix(es), 4 style fix(es)
- **considerations** — 5 accuracy fix(es), 4 style fix(es)
- **pipeline** — 8 accuracy fix(es), 3 style fix(es)
- **document-sharing** — 12 accuracy fix(es), 3 style fix(es)
- **analytics** — 3 accuracy fix(es), 4 style fix(es)

> ⚠️ `analytics` was auto-judged **not** a strong standalone demo (thin/infra-leaning); included as a draft only.

## Next step

Pick a script, and I can voice it overnight-style on the MisoTTS pipeline (same cloned voice). Each is ~2 min, so a single script is ~20–30 min of CPU generation, far faster than the flagship matching VO.
