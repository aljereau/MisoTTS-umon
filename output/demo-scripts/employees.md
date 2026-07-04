# Employees — your profile and availability hub

> Demo voiceover script · UMON B2B · feature `employees` · ~1.8 min · **READY**
>
> TTS-ready in the matching-demo house style (Oomon / A.I. / C.V., numbers as words, commas+periods only). Spoken lines are what you say; **On screen** is what you click/show.

## Scene 1 — The Employees page
**On screen:** The Employees page with the grid of people cards  ·  The page header reads "Employees"

> This is the Employees page, where I manage everyone on the team.
>
> Each person gets a rich profile, and I can keep their availability and the way they like to work right up to date.
>
> Let me show you how I build and maintain it.

## Scene 2 — Consultants and Employees
**On screen:** A card showing the Consultant badge  ·  Another card showing the Employee badge

> Every person carries a type badge, and there are two.
>
> A Consultant was invited by email and has their own login account.
>
> An Employee was added directly, with no login.
>
> Oomon works this out automatically from how the person was added, so the badge always tells me which is which.

## Scene 3 — Availability in plain language
**On screen:** A card showing "Available now"  ·  Another showing "In 3 days (Feb 15)"  ·  A third showing "In 2 weeks (Mar 1)"  ·  A fourth showing "Available Aug 15"

> Now look at the availability line on each card.
>
> Oomon turns the dates into plain language for me.
>
> Today it reads, Available now. A few days out, it reads, In three days. A couple of weeks out, In two weeks. And further out, it gives me the plain date, Available Aug fifteenth.

## Scene 4 — Editing contact and availability
**On screen:** A person's Profile tab  ·  The "Edit Contact & Availability" editor open  ·  Name, headline, contact, location, and availability fields

> Setting all this is quick.
>
> On a person's profile I open Edit Contact and Availability.
>
> From here I can update their name, headline, contact details, location, and their availability, all in one place.

## Scene 5 — How each person wants to work
**On screen:** The six work-preference toggles: Full-time, Part-time, Weekends OK, Night shifts OK, Flexible hours, Willing to travel

> I also capture how each person wants to work.
>
> Six toggles. Full-time, Part-time, Weekends OK, Night shifts OK, Flexible hours, and Willing to travel.
>
> These preferences show up across the profile, on the header, in the identity card, and in the summary panel, so the whole team can see them at a glance.

## Scene 6 — Finding people fast
**On screen:** Search box on the Employees page  ·  The type filter pills: All Types, Consultants, Employees with counts  ·  Toggling between grid and table view

> Managing the list is just as easy.
>
> I can search by name, switch between the grid and the table, and filter by type.
>
> The type filter gives me All Types, Consultants, and Employees, each with a live count, so in a few clicks I know exactly who I have on the team.

## Scene 7 — Keeping profiles current
**On screen:** Zooming back out to the full Employees grid

> And that is the Employees page.
>
> Add people, keep their availability honest, and capture how they like to work.
>
> Every profile stays current, and the whole team works from the same up to date picture.

---
<details><summary>Grounding notes (what this is built from)</summary>

- Page renamed 'Team Workspace' to 'Employees' (SUMMARY line 347, Feb 12 2026 update).
- Worker Type Badge: Consultant = invited via email, has login account (userId non-null); Employee = added directly, no login (userId null) — SUMMARY lines 12, 31-38. Type derived automatically from userId.
- Type filter pills 'All Types', 'Consultants', 'Employees' with per-type counts on EmployeesPage — SUMMARY lines 44-48.
- Availability labels exactly from the SUMMARY table: 'Available now', 'In 3 days (Feb 15)', 'In 2 weeks (Mar 1)', 'Available Aug 15' — SUMMARY lines 24-29.
- IdentityEditor titled 'Edit Contact & Availability', covering name, headline, contact, location, availability, work preferences — SUMMARY lines 10, 258.
- Six work preferences: Full-time (40h), Part-time, Weekends OK, Night shifts OK, Flexible hours, Willing to travel — SUMMARY lines 71-78.
- Work preferences displayed across header, dark identity card, profile InfoCard, and summary panel — SUMMARY lines 85-91.
- List page has search, grid/table view toggle, and filters — SUMMARY line 18.
- Removed all AI-matching framing, 'Add to Team'/'Add Internal'/'Add External' buttons, the four-status model, 'On Assignment' badge, getEffectiveStatus auto-Planned logic, the Considerations field, the Notes placeholder, invented counts, and the unquoted 'Search employees...' placeholder, as none are present in the employees SUMMARY.
- Brand spelled 'Oomon'; numbers spoken as words; only commas and periods used; first-person demo voice maintained.

</details>
