# Analytics and Privacy — what we measure, and your control over it

> Demo voiceover script · UMON B2B · feature `analytics` · ~1.5 min · **DRAFT — not recommended as a standalone demo (see INDEX)**
>
> TTS-ready in the matching-demo house style (Oomon / A.I. / C.V., numbers as words, commas+periods only). Spoken lines are what you say; **On screen** is what you click/show.

## Scene 1 — What this feature actually is
**On screen:** Presenter on a plain title card that reads: Analytics and Privacy

> Quick, honest note before I show you anything.
>
> When people hear analytics, they usually picture dashboards that report on candidates, vacancies, and placements.
>
> That is not what this part of Oomon is.
>
> This is our product analytics, the anonymous usage data that helps our team improve the platform itself.
>
> There is no agency reporting screen to click through here, so I will keep this short and show you the one thing that matters to you, your control over it.

## Scene 2 — Open Privacy in Settings
**On screen:** Settings page, clicking the Privacy tab with the shield icon  ·  The card titled Privacy and Communication Preferences

> I will open Settings, and go to the Privacy tab.
>
> This card is called Privacy and Communication Preferences.
>
> Everything about what we collect, and your say over it, lives right here in plain sight.

## Scene 3 — The Product Analytics toggle
**On screen:** The Product Analytics row, green toggle in the on position  ·  The description text and the Privacy Policy footnote

> Here is the row called Product Analytics.
>
> The description says it plainly. Anonymous usage data that helps us improve Oomon. We never record form input or page text.
>
> That last part is the important one. Your candidate C.V.s and your application content are never recorded.
>
> Underneath it says, enabled by default, you can opt out at any time, with a link to our Privacy Policy.

## Scene 4 — Your control, one click, no reload
**On screen:** Clicking the green toggle off, then back on, switching instantly each time

> Watch this. One click, and it is off.
>
> No reload, no save button, no confirmation maze. The change takes effect the moment you flip it.
>
> Click it again, and it is back on.
>
> By default it stays on until you make a choice, and the moment you do, we respect it.

## Scene 5 — Built for trust
**On screen:** Back on the Privacy card, presenter wrapping up

> Under the hood, this runs on European servers, with no location tracking, and all text masked.
>
> So the short version is this. We measure how the product is used, never what your people type, and you can switch it off in one click.
>
> That is the privacy story. No surprises, and you stay in control.

---
<details><summary>Grounding notes (what this is built from)</summary>

- The 'analytics' feature in docs/analytics/SUMMARY.md is PostHog PRODUCT analytics that the Oomon team uses to improve the platform, plus internal LLM cost tracking ($ai_generation in aiUsageLogger.js). It is NOT agency-facing reporting on candidates/vacancies/placements, so the requested angle has no UI to demo. demo_worthy=false; script kept to the one customer-relevant surface, the privacy/transparency control.
- Tab label 'Privacy' with Shield icon verified in frontend/pages/SettingsPage.jsx line 659.
- Card header exact string 'Privacy & Communication Preferences' verified at SettingsPage.jsx line 762 (BentoHeader title).
- Toggle row title exact string 'Product Analytics' verified at SettingsPage.jsx line 812.
- Toggle description exact string 'Anonymous usage data that helps us improve UMON. We never record form input or page text.' verified at SettingsPage.jsx line 813.
- Footnote exact string 'Enabled by default. You can opt out at any time. See our Privacy Policy for details.' verified at SettingsPage.jsx line 831.
- Toggle is green when on (bg-emerald-500, SettingsPage.jsx line 821) and flips immediately with no reload: updateAnalyticsPreference flips the consent column then the SDK and umon_posthog_consent localStorage flag live (SUMMARY consent endpoint line 37 + SettingsPage.jsx line 817).
- GDPR hygiene always on: EU host eu.i.posthog.com, disable_geoip true (no IP geolocation), session recording maskAllInputs and maskAllText true so C.V. and application content is never recorded (SUMMARY line 9 + PostHogContext.jsx init lines 105-107).
- Default-on, no first-run banner; toggle reads ON until the user makes an explicit choice, posthog_consent_at null means no choice yet (SUMMARY lines 4, 8).
- Spoken brand uses TTS spelling 'Oomon'; on-screen quoted UI string keeps real 'UMON'. Acronyms dotted as 'C.V.' and 'A.I.'. No spoken digits; commas and periods only.
- Removed the draft's promise that 'agency facing reporting dashboards' will ship. SUMMARY Roadmap Phases 2 to 5 (lines 142-146) are PostHog event instrumentation for the Oomon team, not an agency-facing dashboard product, so that promise was unsupported and was cut.

</details>
