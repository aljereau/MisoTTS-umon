# Pipeline — moving candidates through the stages

> Demo voiceover script · UMON B2B · feature `pipeline` · ~2.3 min · **READY**
>
> TTS-ready in the matching-demo house style (Oomon / A.I. / C.V., numbers as words, commas+periods only). Spoken lines are what you say; **On screen** is what you click/show.

## Scene 1 — The board
**On screen:** The Hiring Pipeline Kanban board with stage columns including Screening, Interview, and Onboarding  ·  Candidate cards sitting in the early stages

> This is the hiring pipeline in Oomon.
>
> Every candidate lives on a Kanban board, and every column is a stage.
>
> On this board I move people through screening, then interview, all the way to onboarding.
>
> The whole job of a recruiter is moving people left to right, so let me show you how that feels.

## Scene 2 — Drag to the next stage
**On screen:** Presenter drags a candidate card into the next stage column  ·  Card lands, board re-renders

> I like this candidate, so I drag the card straight into the next stage.
>
> Watch this. The board re-renders, and the move is saved the moment I drop.
>
> And it is logged. Oomon writes a timeline entry on the candidate, so six weeks from now I can see exactly when they moved and who moved them.

## Scene 3 — Moving backwards keeps a reason
**On screen:** Presenter drags a candidate back to an earlier stage  ·  A warning prompt appears asking for a reason before the move is confirmed

> Sometimes you need to send someone back a step.
>
> When I drag a candidate backwards, Oomon asks me for a reason first.
>
> I type why they are going back, and Oomon saves it as one clean timeline entry, moved back from one stage to another, with my reason attached.
>
> So the history stays honest. You can always see why a candidate moved.

## Scene 4 — Open the candidate, work the notes live
**On screen:** Presenter clicks a card, the candidate slide panel opens  ·  Notes tab, WhatsApp-style thread, a colleague's note appears on its own

> Click any card and the candidate panel slides open.
>
> Here is the part teams fall in love with. The Notes tab is a live thread, oldest at the top, newest down by the input box, just like a chat.
>
> If my colleague is looking at the same candidate, their note appears in mine within about three seconds. No refresh.
>
> So two recruiters can work the same person at the same time and never step on each other.

## Scene 5 — Score before you decide
**On screen:** Presenter clicks the Evaluation tab  ·  Add Evaluation form: five criteria circles, overall star rating, recommendation pills

> Before I push someone to the next stage, I open the Evaluation tab.
>
> I rate them one to five on five things. Skills Match, Experience Fit, Communication, Cultural Fit, and Availability.
>
> Then an overall star rating, and a recommendation. Strong Yes, Yes, Maybe, No, or Strong No.
>
> Every interviewer adds their own, and Oomon averages them, so the decision to advance is backed by the whole panel, not one gut feeling.

## Scene 6 — Reject with a reason that sticks
**On screen:** Presenter clicks reject, the archive and reject modal opens  ·  Fields for a rejection reason, skill gaps, and an A.I. training opt-in

> Not everyone moves forward. When I reject a candidate, Oomon asks for the structured detail.
>
> I pick a reason, I can capture the skill gaps that held them back, and I can opt in to share that feedback for A.I. training.
>
> That candidate then drops into the recycle bin, where I can always restore them later.
>
> So a rejection is never just a delete. The context comes with it.

## Scene 7 — Reshape the pipeline without losing anyone
**On screen:** Pipeline template selector showing Quick, Standard, Robust  ·  Apply Template clicked, the Reassign Candidates mapping modal opens

> Now, your stages are not fixed. Oomon ships three templates. Quick, Standard, and Robust.
>
> Robust adds an Interview One stage, an Interview Two stage, and an Offer stage. Say I switch from Robust down to Quick.
>
> Some candidates are sitting on stages the new board does not have. Instead of dropping them, Oomon stops me with a Reassign Candidates step.
>
> I map each old stage to a new one, click Reassign and Switch, and every one of those candidates lands safely in the right column. Nobody falls off the board.

## Scene 8 — The finish line
**On screen:** Candidate in the Onboarding stage  ·  Presenter triggers the convert-to-employee action

> And here is the finish line. A candidate reaches onboarding, and I convert them into an employee.
>
> Their full profile, their documents, and their interview sessions all transfer into the employee record in one move.
>
> Even the pipeline history follows them. The notes, the stage moves, the sessions, and the evaluations all show up in the employee timeline.
>
> That is the pipeline. Drag to advance, score before you decide, and convert in one move. Let me show you the next piece.

---
<details><summary>Grounding notes (what this is built from)</summary>

- SUMMARY Key Concepts + Architecture: Pipeline Kanban with drag-and-drop stages; grounded stage values are screening, interview, onboarding. Removed invented 'Reaction' column and hard four-stage claim.
- SUMMARY Pipeline Actions + Feb 18 update: POST /:id/move logs a timeline entry; backward move stores 'Moved back from X to Y: reason'. Removed invented Moving Backwards modal strings.
- SUMMARY Live Notes: WhatsApp-style oldest-to-newest, ~3s propagation, no refresh.
- SUMMARY Candidate Evaluations: five criteria, overall rating required 1-5, recommendation strong_yes/yes/maybe/no/strong_no, averaged stats.
- SUMMARY Archive/Reject + Recycle Bin: structured rejection (reason, skill gaps, AI training opt-in), restore. Reframed the A.I. over-claim and removed invented field labels.
- SUMMARY Stage Mapping: Quick/Standard/Robust; Robust uses interview_1/interview_2 and offer; StageMappingModal 'Reassign Candidates' header and 'Reassign & Switch' button; 'Apply Template' flow.
- SUMMARY Candidate-to-Employee Conversion + Feb 20 update: transfers profile, documents, sessions; pipeline history surfaces in employee Timeline. Removed unverified button label and 'day one' embellishment.
- Oomon spelling; A.I. dotted; numbers as words; Interview One/Two spelled for TTS.

</details>
