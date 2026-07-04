# Vacancies — building the brief

> Demo voiceover script · UMON B2B · feature `vacancies` · ~2.1 min · **READY**
>
> TTS-ready in the matching-demo house style (Oomon / A.I. / C.V., numbers as words, commas+periods only). Spoken lines are what you say; **On screen** is what you click/show.

## Scene 1 — Start the brief
**On screen:** Team, Vacancies list view  ·  Click the "Add Vacancy" button in the header  ·  Wizard opens to step one

> Every great placement starts with a clear brief. So let me show you how I build one in Oomon.
>
> From the client's vacancies, I hit Add Vacancy.
>
> Oomon opens a five step wizard. Basics, Requirements, Description, Compensation, and Review. I'll walk it top to bottom, because everything I put in here is what feeds the matching later.

## Scene 2 — Basics
**On screen:** Step one, Basics  ·  Type a Job Title  ·  Location, Employment Type, Headcount, Start and End Date

> Step one is the basics. I give it a job title, here, Senior React Developer.
>
> I set the location, Amsterdam.
>
> Then the employment type. Full-time, part-time, contract, temporary, or internship. I'll pick full-time.
>
> I set the headcount, let's say two, and a start date. That start date matters more than people think, because matching uses it to filter on availability.

## Scene 3 — Requirements — must-have vs nice-to-have
**On screen:** Step two, Requirements  ·  Must-Have Skills as emerald tags  ·  Nice-to-Have Skills as stone tags

> Now the part that does the heavy lifting. Requirements.
>
> First, must-have skills. These come in as emerald tags. React, TypeScript, and Node.
>
> These are the non-negotiables.
>
> Underneath, nice-to-have skills, in stone tags. These are the bonuses, the things that lift a candidate but don't sink them. I'll add GraphQL and AWS.
>
> And that split is the point. The matching weighs must-haves and nice-to-haves differently, so you're not just listing skills, you're tuning what counts.

## Scene 4 — Certifications, languages, experience
**On screen:** Add a Certification as a blue tag  ·  Add Languages, English and Dutch  ·  Drag the Experience Years slider  ·  Additional Notes textarea

> Below that, certifications, added as blue tags. I'll add a relevant one for the role.
>
> Then languages. English, and Dutch.
>
> Experience is a simple slider, zero to ten years. I'll set it to five.
>
> And if the structured fields don't capture something, there's a notes box. I'll put, must be eligible to work in the Netherlands.

## Scene 5 — Description and work conditions
**On screen:** Step three, Description  ·  Type the Description  ·  Add Key Responsibilities as a numbered list  ·  Work Conditions textarea

> Step three is the description. This is what the candidate reads.
>
> I write a short summary of the role, then I add key responsibilities one at a time. Each one numbers itself in a clean list.
>
> And then work conditions. Things like hybrid days, on-site expectations, anything worth being honest about up front. Being clear here saves everyone a wasted interview.

## Scene 6 — Compensation and benefits
**On screen:** Step four, Compensation  ·  Set currency and Hourly Rate  ·  Toggle Benefits Package pills  ·  Travel Allowance Included

> Step four, compensation. I pick the currency, euros, and set an hourly rate. Oomon supports euros, dollars, and pounds, per vacancy.
>
> Benefits are one click pills. Things like Pension Plan, Health Insurance, or Company Car, and I can type my own if it's not in the list.
>
> And travel allowance, included or not. For this role, I'll mark it included.

## Scene 7 — Review and create
**On screen:** Step five, Review  ·  Summary of the full brief  ·  Click "Create Vacancy"

> Last step, review. Oomon lays the whole brief out for one final check before I create it.
>
> I hit Create Vacancy, and it lands with an open status.
>
> And that's the brief. Clean, structured, and weighted. Now when I run matching on the Matches tab, the engine already knows what counts and what's just a bonus. That's the difference between a job ad and a brief that finds people.

---
<details><summary>Grounding notes (what this is built from)</summary>

- Entry point label 'Add Vacancy' confirmed by SUMMARY Common Use Case step 2 and Feb 9 update ('kept Add Vacancy in header')
- Five-step wizard order Basics, Requirements, Description, Compensation, Review from SUMMARY Key Concepts line 7 and Common Use Case line 301
- Employment types full-time/part-time/contract/temporary/internship from SUMMARY data structure line 78
- Headcount field from SUMMARY data structure line 81 and activity log 'Headcount changed' line 249
- Start date drives availability framed per SUMMARY line 10 'Semantic skill matching with availability filtering' (kept soft, deferred specifics to ai-matching doc)
- Example vacancy data (Senior React Developer, Amsterdam NL, React/TypeScript/Node must-have, GraphQL/AWS nice-to-have, languages English/Dutch, experienceYears 5, notes 'Must be eligible to work in NL') taken directly from SUMMARY data structure lines 72-93
- Must-Have Skills emerald tags, Nice-to-Have stone tags, Certifications blue tags from SUMMARY Requirements Card lines 148-153
- Experience Years range slider 0-10 from SUMMARY line 153
- Description, Key Responsibilities numbered list, Work Conditions from SUMMARY lines 24, 129-142; responsibilities use Input + Add (line 134), shown as numbered ol (line 140)
- Multi-currency EUR/USD/GBP per vacancy from SUMMARY lines 11, 155
- Benefits Package one-click pills with custom benefit input from SUMMARY line 160; benefit examples Pension Plan, Health Insurance, Company Car from activity-log example line 253
- Travel Allowance Included/Not Included from SUMMARY lines 161, 254
- Review step described as 'Summary review before creation' from SUMMARY line 26 (removed invented 'Ready to Create' banner and 'X/4 sections completed')
- New vacancy lands with 'open' status from SUMMARY Common Use Case line 302
- Matches tab + Run AI Matching downstream from SUMMARY 6-tab page line 8 and Run AI Matching use case line 319
- Removed invented scoring percentages (45/70/30), Estimated Monthly 40-hour-week panel, press-Enter tag mechanic, VCA cert, Warehouse Operator/Utrecht example, and wizard 'New Vacancy for' title — none verifiable in vacancies/SUMMARY.md
- Brand spelled Oomon; spoken numbers as words; only commas and periods; first-person demo voice

</details>
