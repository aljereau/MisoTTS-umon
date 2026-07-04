# Considerations — fairness and fit, without the bias

> Demo voiceover script · UMON B2B · feature `considerations` · ~2.2 min · **READY**
>
> TTS-ready in the matching-demo house style (Oomon / A.I. / C.V., numbers as words, commas+periods only). Spoken lines are what you say; **On screen** is what you click/show.

## Scene 1 — Why this field exists
**On screen:** Employee Overview, the amber Considerations card at the top of the middle column, above Intelligence Signals

> Let me show you where fairness and matching meet in Oomon.
>
> Every person in here can carry a Considerations note. Accommodations, physical constraints, scheduling restrictions.
>
> Here is Maria. Her note flags a back injury, no lifting over ten kilograms, and no patient transfers.
>
> This is sensitive information, so Oomon treats it that way. It is admin only, and it is kept out of the activity logs.

## Scene 2 — Capture it where you see it
**On screen:** Hover the amber card, click the pencil, the card body swaps to an inline textarea with Save and Cancel

> Editing is right here in the card. I click the pencil, and the note becomes a text box on the spot. No bouncing to another tab.
>
> The helper text reminds you it is optional, and that it is used to flag potential fit issues in A.I. matching.
>
> When there is nothing yet, the card simply shows an empty placeholder, so you always know where you stand.
>
> I will Save, and that is captured.

## Scene 3 — The verdict, grounded in the job
**On screen:** A vacancy match result, MatchCard with the Considerations and fit section, amber pill reading Accommodation may be needed

> Now watch what matching does with it. I will run Maria against a Senior Registered Nurse role.
>
> Her match card has a dedicated section called Considerations and fit.
>
> It shows her note, and then a color coded verdict. There are three. No conflict in green. Accommodation may be needed in amber. Likely conflict in red.
>
> For this nursing role she comes back, accommodation may be needed. And the rationale quotes the exact requirement it relied on, the patient transfers the job actually lists.

## Scene 4 — Same person, desk role, no conflict
**On screen:** Same candidate matched to a desk role, the verdict pill now green and reading No conflict

> Here is the part that proves it is honest. I will match the same person against an office role.
>
> Same note. But now the verdict is green. No conflict.
>
> That is deliberate. The model is told to base the verdict only on requirements the vacancy explicitly states.
>
> It must not infer, invent, or speculate about physical demands. If the job does not say it, the answer defaults to no conflict.
>
> So a desk role never gets a fabricated standing accommodation warning. We built this after catching exactly that mistake.

## Scene 5 — Never down-ranked for a note
**On screen:** MatchCard score and tier shown next to the green Considerations and fit pill

> And one principle underneath all of it. A consideration never lowers the match score on its own.
>
> The note does not push anyone down a list. It surfaces a fit question for you, the recruiter, to weigh.
>
> If the model has not returned a verdict yet, the card says so plainly, that the A.I. assessment is unavailable. It does not guess.
>
> That is the whole idea. More context, better decisions, and a candidate is never quietly penalized for being honest about an accommodation.

---
<details><summary>Grounding notes (what this is built from)</summary>

- Verdict pill labels from SUMMARY line 26: 'No conflict' (green), 'Accommodation may be needed' (amber), 'Likely conflict' (red).
- Section title 'Considerations & fit' from SUMMARY line 26.
- Three-state considerationsFit verdict (no_conflict / accommodation / conflict) from SUMMARY line 19.
- 'unreviewed' placeholder when a note exists but the LLM returned no verdict, from SUMMARY line 19 — paraphrased in Scene 5 as the A.I. assessment being unavailable rather than quoting an exact UI string not present in the SUMMARY.
- Helper text intent paraphrased from SUMMARY lines 48 and 18 (a 'considerations.helper' key exists; note used in A.I. matching) — exact wording not in SUMMARY so not quoted verbatim.
- Empty-state described as a placeholder per SUMMARY line 14 ('muted placeholder when empty') — exact 'No considerations noted.' text not in SUMMARY so not quoted.
- Amber card at top of middle column above Intelligence Signals from SUMMARY line 14.
- Inline pencil edit with Save/Cancel textarea and no navigation from SUMMARY line 14.
- Maria's constraints (back injury, no lifting over 10kg, no patient transfers) from SUMMARY line 52 — 'limited prolonged standing' dropped because SUMMARY attributes that constraint to Lisa, not Maria.
- Senior Registered Nurse as a physical-demand vacancy, and desk roles left without physical demands for the no_conflict contrast, from SUMMARY line 52.
- Anti-hallucination grounding: 'base the verdict only on requirements EXPLICITLY stated', 'must not infer, assume, invent, or speculate', 'default to no_conflict', rationale must quote the specific requirement, from SUMMARY line 20.
- Real bug where a desk role got a fabricated 'Accommodation may be needed' from an invented standing requirement, from SUMMARY line 20.
- Never lowers relevanceScore solely because a consideration exists, from SUMMARY line 18.
- GDPR Art. 9 handling: admin-only and redacted from activity logs, from SUMMARY lines 42 and 43.

</details>
