# Tailor C.V. — rewrite a candidate to fit the vacancy

> Demo voiceover script · UMON B2B · feature `cv-tailoring` · ~2.2 min · **READY**
>
> TTS-ready in the matching-demo house style (Oomon / A.I. / C.V., numbers as words, commas+periods only). Spoken lines are what you say; **On screen** is what you click/show.

## Scene 1 — Start from a matched candidate
**On screen:** A vacancy's matches list, one candidate card highlighted  ·  Cursor hovers the button labeled 'Tailor CV' on the card

> So Oomon has matched this candidate to the vacancy, and the recruiter likes them.
>
> Now the job is to send the client a C.V. that actually speaks to this role.
>
> Instead of editing a document by hand, I just click Tailor C.V. right on the candidate's card.

## Scene 2 — The brief Oomon will write to
**On screen:** The 'Tailor CV for Vacancy' modal opens  ·  'AI CV Optimization' banner with a Sparkles icon  ·  'Skills Prioritization' section showing green 'HIGHLIGHTED (Relevant to vacancy)' pills and 'Other skills (included but lower priority)' below  ·  'Required Certifications' pills

> This panel is the brief.
>
> Oomon reads the vacancy and shows me exactly which of this candidate's skills it will pull to the front.
>
> The green pills are the skills it's going to highlight, because they're relevant to this position.
>
> The rest stay on the C.V., just at lower priority.
>
> And if the vacancy asks for specific certifications, they show up here too, so nothing the client cares about gets buried.

## Scene 3 — Generate it
**On screen:** Cursor clicks the primary 'Generate Tailored CV' button  ·  Spinner with heading 'Generating Tailored CV...' and the line 'Optimizing [name]'s CV for the [role] position'

> I hit Generate Tailored C.V.
>
> Here's the part that matters, and it's why I trust this enough to send it to a client.
>
> Under the hood, the A.I. only decides what to reorder and which words to swap.
>
> The actual rewrite is done by plain code, not the A.I.
>
> That means it can move the strongest experience to the top and match the vacancy's wording, but it can never invent a job, a skill, or a date the candidate doesn't have.
>
> Zero hallucination, by design.

## Scene 4 — The match score and the gaps
**On screen:** Results view: large percentage with 'Job Match Score' label  ·  Two cards side by side, 'Matched Requirements' in green and 'Gaps to Address' in amber

> A few seconds later, here's the tailored C.V., with a Job Match Score at the top.
>
> On the left, the requirements this candidate clearly meets.
>
> On the right, the gaps to address, the things the client might ask about.
>
> I love this for the call, because I'm walking in already knowing where the candidate is strong and where I need to position them.

## Scene 5 — A detail recruiters notice
**On screen:** Reordered work-experience list with the candidate's current role pinned at the top

> One detail worth pointing out.
>
> The candidate's current role always stays at the top, even when an older job is more relevant to the vacancy.
>
> That's a C.V. convention, and Oomon respects it, so the layout never looks off to the client.

## Scene 6 — Ready to send to the client
**On screen:** Action row with 'Download PDF' and 'Open Editor' buttons  ·  Caption line: 'Download to share with client, or open editor for further customization'

> From here I'm one click from done.
>
> Download P.D.F. gives me a clean file ready to send to the client.
>
> Or I open the editor if I want to tweak a line myself.
>
> And because the heavy lifting is the A.I. deciding, with code doing the rewrite, regenerating a tailored C.V. takes about five to ten seconds, not the two minutes it used to.
>
> One candidate, one vacancy, one tailored C.V., ready for the client, in under a minute of my time.

---
<details><summary>Grounding notes (what this is built from)</summary>

- Entry-point button label 'Tailor CV' verified in MatchCard.jsx:382-384
- Modal title 'Tailor CV for Vacancy' verified in TailorCVModal.jsx:432
- 'AI CV Optimization' banner + Sparkles icon verified in TailorCVModal.jsx:496-497
- 'Skills Prioritization' heading (line 509), 'HIGHLIGHTED (Relevant to vacancy)' pills (line 515), 'Other skills (included but lower priority)' (line 540) verified in TailorCVModal.jsx
- 'Required Certifications' heading verified in TailorCVModal.jsx:564
- Primary button 'Generate Tailored CV' verified in TailorCVModal.jsx:588
- Generating state 'Generating Tailored CV...' + 'Optimizing {employee.fullName}'s CV for the {vacancy.title} position' verified in TailorCVModal.jsx:600-602
- 'Job Match Score' label verified in TailorCVModal.jsx:672
- 'Matched Requirements' (line 680) and 'Gaps to Address' (line 704) cards verified in TailorCVModal.jsx
- 'Download PDF' / 'Open Editor' buttons + note 'Download to share with client, or open editor for further customization' verified in TailorCVModal.jsx:634,642,758
- Zero-hallucination guarantee grounded in SUMMARY lines 5 and 10 (AI analyzes, deterministic code transforms; Stage 3 reorders + swaps terminology, never invents content)
- Current-Role-First Guard grounded in SUMMARY lines 150-152 (roles with current===true / endDate null kept above past roles, overriding AI JD-relevance ranking)
- Speed claim grounded in SUMMARY line 235 (single CV tailoring regeneration ~120s → ~5-10s); 'two minutes' ≈ 120s
- REMOVED proofread claim: TailorCVModal sends batchMode: true (TailorCVModal.jsx:278); proofreading is skipped in batch per SUMMARY line 252 and tailoringService.js:209 — Stage 4 does not run in this path

</details>
