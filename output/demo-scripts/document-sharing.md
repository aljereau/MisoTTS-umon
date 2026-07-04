# Document Sharing — handing a verified profile to the person it belongs to

> Demo voiceover script · UMON B2B · feature `document-sharing` · ~2.1 min · **READY**
>
> TTS-ready in the matching-demo house style (Oomon / A.I. / C.V., numbers as words, commas+periods only). Spoken lines are what you say; **On screen** is what you click/show.

## Scene 1 — The setup
**On screen:** An employee's Documents tab inside the team workspace, a verified C.V. card marked Verified  ·  Cursor hovering the document card to open it

> Let me show you how Oomon hands a profile over to the person it belongs to, safely.
>
> I'm on one of my employees, and this is their Documents tab.
>
> Here's a C.V. I already reviewed and marked as verified.
>
> Watch this. I'll open it and share it straight into their own workspace.

## Scene 2 — The verified-only gate
**On screen:** The document viewer open on the C.V.  ·  The Share button in the footer  ·  A disabled Share button with a tooltip explaining the gate

> Down here is the Share button.
>
> It only becomes active on documents I've actually verified.
>
> If a document is still pending, Oomon disables this button and tells me why, right in a tooltip.
>
> So nothing unreviewed ever leaves my hands. The review step is built into the share.
>
> There's a second gate too. If the employee hasn't accepted their invitation yet, Oomon stops me, because they need a linked account before I can share.

## Scene 3 — Share it
**On screen:** Clicking the Share button  ·  The button moves through a sharing state, then confirms the share

> This one's verified and the employee is linked, so I'll hit Share.
>
> And it's done. Oomon takes a frozen snapshot of the file at this exact moment.
>
> It copies the contents, the file type, the filename, and any expiry date into a brand new document the employee owns.
>
> It's a snapshot, not a live link. If I edit my copy later, theirs doesn't change.
>
> Behind the scenes Oomon also emails them and creates a notification, so they know it's there.

## Scene 4 — The recipient's side
**On screen:** Switch to the employee's own profile, the Documents tab carrying a small amber count badge  ·  Clicking Documents, the badge clears  ·  The shared C.V. card with a Shared by pill naming the source agency

> Now here's the employee logged into their own profile.
>
> See the amber badge on the Documents tab. That's the count of documents shared with them that they haven't looked at yet.
>
> The moment they open the tab, Oomon clears it.
>
> And there's the C.V., with a pill that reads Shared by, and then my agency's name.

## Scene 5 — Attribution and trust
**On screen:** The employee opens the shared C.V.  ·  An attribution banner naming the source tenant and the date  ·  No status badge, no Verify or Reject buttons on this view

> When they open it, a banner tells them exactly who placed it here and when.
>
> It names the agency, and the date it was shared.
>
> Notice what's gone. No verify, no reject, no admin status.
>
> This is their copy now, in their workspace, attributed to me. No confusion about where it came from.

## Scene 6 — Their language, their A.I.
**On screen:** The shared C.V. with the extract action available  ·  The inline language picker, defaulting to the recipient's own preference  ·  Running the A.I. extraction

> And it's not a dead P.D.F. They can run our A.I. on it too.
>
> Here's an inline language picker, defaulting to their own preference.
>
> So if they set Dutch in their settings, the extraction comes back in Dutch, even though I shared it in English.
>
> Their preferences win, not mine. They run the extraction, and the data comes back in their language.

## Scene 7 — Permanent, and safely so
**On screen:** Back on the admin side, the same C.V. now showing a Shared pill  ·  The option to share another copy  ·  A confirmation explaining that each copy is permanent and cannot be revoked

> Back on my side, the document now carries a Shared pill, so I know it's gone out.
>
> If I uploaded a newer version, I can share another copy, and Oomon warns me that each copy is permanent and cannot be revoked.
>
> That's deliberate. Once I hand someone their own record, it's theirs to keep.
>
> But there is one safety valve. If I ever reject the original because it was wrong, Oomon automatically withdraws every copy I shared.
>
> So the employee gets a clean, trustworthy copy of their profile, and I keep full control of what counts as verified.

---
<details><summary>Grounding notes (what this is built from)</summary>

- Verify-then-share into the B2C employee's personal workspace as a frozen snapshot (SUMMARY What It Does + Key Concepts)
- Verified-only share gate; backend returns 409 NOT_VERIFIED, frontend disables the button with a tooltip; verification enforces a review step (SUMMARY line 8 + Reasoning Highlights line 78). Exact tooltip wording NOT quoted in SUMMARY, so the script describes the gate rather than quoting an unverified string.
- Linked-account gate: share requires employees.user_id IS NOT NULL; the linked-account tooltip is the one string the SUMMARY actually quotes (line 9), paraphrased em-dash-free.
- Frozen snapshot copies file_content, mime_type, filename, expires_at, document_type_id into a new user-owned row; each share is an independent copy (SUMMARY line 7). Narrated as contents, file type, filename, expiry date.
- Snapshot is not a live link; editing the source does not change the recipient copy (frozen-snapshot semantics, SUMMARY Key Concepts + tests line 68).
- Email + notification side-effects: sendDocumentSharedEmail and createNotification fired by the share endpoint (SUMMARY lines 37, 45-46).
- Amber Documents-tab badge driven by unseen shared-docs count, cleared on tab open via PUT preferences (SUMMARY lines 13, 39, 62).
- Recipient pill rendered as Shared by <Tenant> (SUMMARY line 60); script uses placeholder "my agency's name," no invented tenant name.
- Source-tenant attribution banner with no status badge and no Verify/Reject on the recipient view (SUMMARY lines 4, 59). Exact banner wording not in SUMMARY, so the script describes it.
- Inline language picker on Extract / Re-extract, defaulting to the recipient's effective preference; recipient-side language priority means the recipient's Dutch setting wins over the source admin's English (SUMMARY lines 11, 59, 76).
- Admin-side Shared pill once a doc has been shared (SUMMARY line 60).
- Each share creates an independent copy and the snapshot is non-revocable; re-share confirmation conveys permanence (SUMMARY lines 4, 7, 78, 80). Exact dialog text not in SUMMARY, so described not quoted.
- Rejection cascade soft-deletes all shared snapshots and notifies each recipient; delete does NOT revoke (SUMMARY lines 4, 10, 80).
- Brand rendered as Oomon; acronyms C.V., A.I., P.D.F.; numbers as words; only commas and periods; first-person demo voice throughout.

</details>
