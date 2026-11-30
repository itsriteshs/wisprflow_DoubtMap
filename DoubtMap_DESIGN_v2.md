# DoubtMap — Complete Design System v2
**References:** Wispr Flow · Scaler × Wispr Flow · Brisk Teaching · SchoolAI

**Purpose:** Single source of truth for Codex implementing the entire DoubtMap frontend.

**Priority:** Preserve all existing functionality and backend contracts. Replace the previous visual specification in full; v2 takes precedence over any older styling instructions.

## 1. Design direction and reference rules

| Reference | Adopt | Do not copy |
|---|---|---|
| Brisk Teaching (provided screenshot 1) | Deep teal numbered step cards, white inactive cards, restrained lime accent, floating white navigation, generous spacing | Logo, illustrations, wording |
| SchoolAI (provided screenshot 2) | Soft grey canvas, General Sans-style typography, saturated blue pill CTAs, round dark arrow inserts, rounded media, clean text alignment | Logo, teacher image, certification badges, wording |
| Wispr Flow | Human voice-first interaction, waveform, transcript review, deliberate whitespace, confident product demonstrations | Old cream-dominant palette, trademark, private assets |
| Scaler × Wispr Flow | Voice annotations, multilingual examples, numbered stages, ticket-style classroom join, timeline | Event branding or claims of endorsement |

**Design target:** Calm, premium, approachable educational product; a real classroom tool, not a generic AI dashboard. Use a neutral grey canvas, white surfaces, purposeful dark teal sections and occasional confident blue CTAs. General Sans is the default across the application. Keep text composed, not cramped. Make cards, imagery, videos and action controls visibly rounded. Use original DoubtMap imagery and copy.

**Precedence:** Screenshot-directed grey, teal, blue, rounded geometry and typography override the old Wispr cream/lavender/serif defaults. Retain Wispr's voice interactions and the hackathon's storytelling, not its old palette as the main UI.

**Evidence boundary:** Colors below were sampled from the supplied screenshot flat areas after conversion from Display P3 to sRGB. Compression, display rendering and antialiasing mean they are approximate screenshot values, not verified source CSS. A third-party SchoolAI design audit identifies General Sans; the site's live computed CSS was not verified. All dimensions, roles and extra tokens below are proposed implementation decisions.

## 2. Color system — exact implementation tokens

```css
:root {
  --background: #F2F2F0;
  --background-alt: #F8F9F6;
  --surface: #FEFEFE;
  --foreground: #0B121C;
  --text-secondary: #343940;
  --muted-foreground: #5B6269;
  --border: #DDE1E3;
  --border-strong: #C9D1D5;
  --primary: #05465D;
  --primary-foreground: #FFFFFF;
  --primary-hover: #03384B;
  --blue: #2A68DB;
  --blue-hover: #2058C2;
  --blue-dark: #17479E;
  --blue-foreground: #FFFFFF;
  --blue-soft: #E8EFFD;
  --teal-soft: #E3EDF0;
  --lime: #D3E788;
  --butter: #F6D07C;
  --lavender: #F0D7FF;
  --success-bg: #DCEDE1;
  --success-fg: #235B3D;
  --warning-bg: #FCE7C2;
  --warning-fg: #80510D;
  --error-bg: #FBE0D9;
  --error-fg: #952F25;
  --unknown-bg: #E8E9E7;
  --unknown-fg: #4C555C;
  --font-ui: 'General Sans', 'DM Sans', system-ui, sans-serif;
  --font-display: var(--font-ui);
  --font-mono: 'JetBrains Mono', ui-monospace, monospace;
  --radius-sm: 10px;
  --radius-md: 16px;
  --radius-lg: 24px;
  --radius-xl: 32px;
  --radius-hero: 40px;
  --radius-pill: 9999px;
  --shadow-panel: 0 2px 6px rgba(11,18,28,.08);
  --shadow-nav: 0 8px 24px rgba(11,18,28,.07);
  --space-1: 4px; --space-2: 8px; --space-3: 12px;
  --space-4: 16px; --space-5: 20px; --space-6: 24px;
  --space-8: 32px; --space-10: 40px; --space-12: 48px;
  --space-16: 64px; --space-24: 96px; --space-32: 128px;
}
```

| Color | Hex | Usage |
|---|---|---|
| SchoolAI-style grey | `#F2F2F0` | Main background, every screen including authentication |
| Brisk off-white | `#F8F9F6` | Optional alternate marketing section only |
| White | `#FEFEFE` | Cards, fields, navbar, inactive steps |
| Brisk teal | `#05465D` | Main brand CTA, selected step cards, teacher hero panels, recording panels |
| SchoolAI blue | `#2A68DB` | Student join CTA, selected role/action, links, progress and selected controls |
| Dark blue | `#17479E` | Arrow inset within blue buttons |
| Ink | `#0B121C` | Headings, primary text, dark circular arrow insert |
| Lime | `#D3E788` | One illustrative panel, optional soft success-free decorative accent with dark ink |
| Butter | `#F6D07C` | Optional hand-drawn underline on one landing phrase |
| Lavender | `#F0D7FF` | Optional small waveform/illustration accent, not the main button fill |

Color rules: grey and white dominate. Teal is the anchor, blue is the intentional action accent, never a competing second primary button in the same action group. Use white text on teal/blue; use ink on white, grey, lime, butter or lavender. Reserve semantic green/amber/red for actual diagnostic states. Blue is not a diagnostic grade. Avoid gradients, glow, glassmorphism, random purple or cream surfaces. Test contrast at WCAG AA (4.5:1 for normal text, 3:1 for large text and meaningful non-text boundaries). Use borders/focus indicators where necessary; subtle decorative borders need not carry meaning.

## 3. Typography and text placement

**Primary:** General Sans (400, 500, 600, 700). Use legally obtained font files from [Fontshare](https://www.fontshare.com/fonts/general-sans) if compatible with the existing setup. Otherwise use DM Sans with matching scale. Do not claim exact SchoolAI typography if the fallback is used. No default EB Garamond/serif for the new UI. JetBrains Mono only for session codes/timers. Use appropriate Noto Sans Tamil / Noto Sans Devanagari fallbacks for regional scripts, not forced Latin fonts. Preserve original and translated transcripts separately.

| Role | Desktop / mobile | Weight | Line height | Tracking |
|---|---|---|---|---|
| Landing H1 | 72 / 40px | 700 | 1.08 | -0.04em |
| Marketing H2 | 48 / 32px | 600–700 | 1.15 | -0.03em |
| Application H1 | 40 / 30px | 600–700 | 1.15 | -0.025em |
| Card title | 22 / 20px | 600 | 1.25 | -0.015em |
| Large step number | 40 / 30px | 700 | 1.0 | -0.035em |
| Report metric | 44 / 36px | 700 | 1.05 | -0.03em |
| Lead text | 20 / 18px | 400 | 1.5 | normal |
| Body / field | 16px | 400 | 1.5 | normal |
| Button / nav | 16 / 15px | 600 | 1.3 | normal |
| Label / caption | 13–14px | 500 | 1.45 | normal |
| Eyebrow | 12px | 600 | 1.3 | 0.06em |
| Timer / code | 14–40px | 500 mono | 1.25 | normal |

- Marketing hero: left align on desktop in a split composition; centered only when the full composition is symmetrical, e.g. a short How it works heading. On mobile prefer left-aligned copy for longer paragraphs.
- Limit body paragraphs to 55–70 characters per line on desktop; no manual line breaks that clip or create orphan words on small screens. Headline-to-copy gap 16–24px; copy-to-action gap 24–32px.
- Inside cards: text starts at same x-position; title above supporting text, gap 8px, CTA below with 16–24px separation. Equal-height siblings align at top and bottom. Never vertically center long paragraphs; reserve centering for compact empty states, short join codes and recording controls.
- Sentence case by default. Avoid heavy italic headings, all-caps body text, overly tight tracking and excessive bolding. Use tabular numbers for live counts. Support text scaling and prevent truncation of Tamil/Hindi.

## 4. Layout, grid and responsive composition

- Marketing max width 1280px; app max 1440px. Desktop gutter 40–48px, tablet 24px, mobile 16–20px. Use centered containers and consistent edge alignment. Desktop 12-column grid, 24px gaps; tablet 2 columns where readable, 16px gaps; mobile 1 column unless a small step/metric grid can remain readable.
- Marketing section gap 80–112px desktop / 48–64px mobile; app section gap 24–32px. Card interior padding 24–32px desktop / 16–20px mobile. Related controls 8–12px. Use whitespace rather than extra borders to separate groups.
- Floating white navigation (Brisk-inspired): 64–76px tall, 16px radius, gentle nav shadow, 16–24px horizontal padding, logo left, links/actions right. On mobile logo, main action if it fits, menu; never let sticky header obscure content (set scroll-padding-top and sufficient top offset).
- Rounded full-bleed media frame: 24–32px radius; overflow hidden for image/video pixels only, not focusable content. Use 16:9 desktop and 4:3 mobile when appropriate. Image object-fit cover with meaningful focal point; product UI screenshots object-fit contain so no data is cropped. Real media or clearly labeled demo illustration only. No fake testimonial photos or certification badges.
- Teacher screens may keep existing sidebar (220px) where necessary; otherwise simple top navigation. Student screens never need a sidebar. Wide report: graph 8/12, details 4/12. Stack on mobile with accessible list alternative. Page never scrolls horizontally; graph may pan within its own bounds.
- Breakpoints: 640px small, 768px tablet, 1024px desktop, 1280px wide. Verify at 320, 390, 768, 1024 and 1440px. Minimum touch targets 44px; respect device safe areas.

## 5. Components — visual construction and interaction

| Component | Appearance / geometry | Interaction |
|---|---|---|
| Primary button | Teal fill, white label, pill radius, 52–56px height, 24px horizontal padding | Teal hover; focus 2px blue ring offset 3px |
| Blue CTA | SchoolAI blue, white label, pill, 52–56px high | Darker blue hover; use for student join or explicit primary choice |
| Role/navigation CTA | Full-width pill; label left, circular 36–40px arrow at right; blue with dark-blue arrow or white with ink arrow | 12px inner padding at arrow end, 20px label inset; min 56px height |
| Secondary button | White, ink or teal label, subtle border, pill, 48–52px height | Teal-soft hover; never a second saturated CTA in same group |
| Icon button | 44px min target; 12px radius or circle | Accessible name; visible keyboard focus |
| Standard card | White, 1px subtle border or light shadow, 24px radius, 24px padding | Flat by default; hover only when clickable |
| Numbered step card | 01/02/03/04, bold number above title; 20px radius, 20–24px padding, min-height 128px | Active teal + white text; inactive white + ink; optional 4px bottom progress strip only for actual progress |
| Large feature panel | Teal, white text, 32–40px radius, 32–48px padding | Lime/white/soft blue accents; no heavy shadow |
| Stat card | White, 20–24px radius, 20px padding, 36–44px bold number | Small readable label below; only real metrics |
| Input | White, 1px strong border, 12–16px radius, 48–52px high, 14px padding | Persistent label; teal focus; inline validation |
| Textarea | Same field style, min-height 120px, 16px text | Transcript edit and mic controls remain accessible |
| Segmented control | Grey/teal-soft track, pill, 4px padding; active white or blue | 14px medium, keyboard navigable |
| Status chip | Pill, 6px × 10px padding, 12px medium | Semantic text + icon; not color-only |
| Tabs | Underline or pill, active teal or blue | One consistent style per screen |
| Dialog | White, 24–32px radius, max 520px, 24–32px padding; ink-tinted backdrop | Focus trap, Escape, return focus |
| Accordion | White or transparent, subtle bottom divider, 16px vertical padding | Plus/minus, keyboard expandable |
| Table | White rounded outer card, grey header, subtle dividers, left text/right numeric | Mobile list alternative; no arbitrary colored rows |
| Toast | Ink or teal with white text, 16px radius | Brief success, persistent actionable errors |
| Empty state | White card, simple outline icon, short title and one action | No fake data or decorative chart |
| Media / product preview | 24–32px radius, no thick frame, white or lime backing | Accessible caption/play label; no autoplay audio |

**Brisk step pattern:** On desktop four equal columns, mobile 2×2 if each title fits at 16–18px; below 340px or with long translations, use one column. Keep active panel and its associated demo media synchronized. If used as an instructional walkthrough, provide previous/next or selectable step controls, and avoid automatic advancement unless pausable. Do not falsely show a progress strip for static cards.

**SchoolAI pill pattern:** Teacher CTA teal or blue (choose teal as default teacher action); student CTA blue when it is the page's primary action. On a combined landing role chooser, use teal filled teacher CTA and white outlined student CTA with a dark arrow; student join screen then uses blue. The pill has text aligned left and a right circular arrow insert, never a tiny arrow floating outside the button. Center plain submit labels unless there is a genuine navigational destination.

Icons: Lucide, 1.75–2px stroke, usually 18–24px; use mic, stop, check, arrow and menu sparingly. Use circle insert only for prominent navigation CTAs, not every button. All interactive surfaces must have real actions. Hover/pressed/disabled/focus/loading states must be visibly distinct without layout shifts.

## 6. Voice-first interaction system

The recording experience is the visual centerpiece. Use a real amplitude-driven waveform when audio is available; otherwise a clearly labelled listening animation, never a fabricated live signal. Do not automatically activate microphone.

- Idle: teal circular 72px mic button, white mic icon, plain label `Tap to speak`.
- Recording: teal panel with white or subtle lavender waveform, red recording dot + `Listening` text, elapsed mono timer, clear `Stop` control. Waveform 20–28 bars, smooth rounded ends, no flashy glow.
- Processing: calm low-motion dots and `Understanding your answer…`; disable duplicate submit, retain ability to retry/cancel where supported.
- Review: white transcript card, original language text, Edit and Record again secondary controls, Confirm answer primary. Show translation only when actually available. Highlight low-confidence transcribed words only when backed by actual data.
- Confirmed: check mark and short acknowledgment. Do not reveal the correct answer or grade during diagnostic questioning unless the existing flow explicitly requires it.
- Failure: clear mic/network error and retry / text fallback. Preserve recorded/transcribed content if safe and technically feasible. Do not claim a recording was saved if it was not.

Transcript block: speaker label + mono timestamp on top, body 16–18px, 16px padding, 16px radius; optional small chip `Transcript`. Teacher command can display confirmed extracted fields below, rather than a long chat thread. Do not remove epistemically meaningful hesitations from student answers or silently rewrite their meaning.

## 7. Screen-by-screen layouts

### A. Landing page
Header: floating white rounded navbar with original DoubtMap wordmark, How it works, Teacher access and a teal primary CTA. Hero on grey: left 55% headline `Every classroom has a voice.` in bold General Sans, optional butter underline on “a voice”; supporting copy `Find the gaps students never say out loud.` Then two pill role actions, teal `Start a session` and white `Join a class`, each with right circular arrow. Right 45%: rounded 32px real product preview of a voice-to-concept-map demo, or explicitly labeled illustrative demo. On mobile stack copy, full-width role actions and media. No invented users, stats or partner logos.

Follow with a teal panel split 45/55: left heading `Silence isn't understanding.` right an illustrative comparison (classroom silence vs. collected voice responses). Then four numbered Brisk-style cards: 01 Create → 02 Speak → 03 Diagnose → 04 Revisit, with a matching rounded demo panel beneath (lime background optional). Active card teal, inactive white; stack two by two on mobile if legible. Add multilingual example strip with English/Hindi/Tamil as available; show actual code-mixed sample, not flags. End with a rounded white CTA panel on grey and simple footer. Do not imply Wispr or Scaler endorsement; credit the hackathon separately if applicable.

### B. Teacher session creation
Grey canvas, desktop 55/45 split with equal top alignment and 24px gap. Left: `What did you teach today?` with compact lead, command recorder, transcript and editable extracted fields (topic, learning objective, duration, language if supported). Right: white 24px-radius session preview card with title, duration, concepts and diagnostic plan; clearly distinguish pending AI-generated data from confirmed values. Primary CTA `Create session` or existing equivalent at bottom. Mobile stacks recorder, fields, preview, action.

### C. Teacher waiting room
Left: session title, large join code in mono (32–40px), QR on pure white background with quiet zone, Copy code/link controls. Right: teal panel with large joined count, participant status and timer settings. Footer action `Start diagnosis` if available. Preserve genuine backend counts; do not simulate arrivals as live. Treat join details as a classroom admission ticket inspired by the event's registration motif, not a copy of its pass.

### D. Student join
Single centered 440px card, white on grey, 24–32px radius. Wordmark and General Sans title `Join your class.` Code input, nickname/identity only if required, language choice if supported, `Join session` full-width blue pill. Short privacy message matching actual behavior. Errors below relevant field; avoid unnecessary login/account creation.

### E. Student diagnostic (mobile first)
Max width 640px. Small header: class name, progress count and timer (only if genuine). Main question in General Sans 22–24px semibold, up to 32px for short prompts. Central teal recorder with clear voice states. Under recorder: editable transcript, confirm and retry actions. Keep the next question below no fold-critical UI; no dense sidebar, scoreboard, correctness indicators or visible peer responses. Where possible, sticky bottom action respects safe area. On completion show `Your response is in.` and what happens next.

### F. Teacher live session
Top header topic and live status, followed by a row of equal-height white rounded metric cards. Three to four compact metrics: joined, responding, completed, time remaining. Main 2/3 concept graph or session-progress view; 1/3 sidebar contains only necessary live details and actions. Use true counts and show waiting/empty states. End-session action is outline/destructive with confirmation. Do not show identifiable student transcripts when anonymity is promised.

### G. Diagnostic report — hero feature
Header `What your class understood.` followed by short topic and session metadata. Top row: total responses, concepts needing review, concepts understood (or actual available metrics). Main graph card left (white, 24px radius, at least 360px desktop graph height); insight card right (white, teal headings) with top confusion patterns. Below: priority revisit list and anonymous examples, each tied to actual evidence and confidence. Provide `Review another concept` / `Create new session` only if already supported. Graph: 120–170px node widths, 16px radius, 1px edge/border, short concept labels; show status label/icon and response count. Use predefined graph edges, not hallucinated prerequisites. Legend: understood pale green, uncertain pale amber, misconception pale coral, insufficient evidence neutral grey. Selected node blue outline, edges muted grey or teal. No red/green-only encoding; no invented scores. Mobile offers scrollable graph and structured concept list. Loading, failure and insufficient-data states are required.

### H. History / settings / auth (if already implemented)
Use same header, grey canvas and white rounded cards. History uses list/table sorted by real session timestamp. Auth is a centered 440px card, not a different visual system. Settings use labelled controls, clear save confirmation and no invented configuration options.

## 8. Motion and copy

Hover/focus transitions 150–200ms; cards/dialogs 200–300ms ease-out; marketing entrance fades 350–500ms. Avoid continuous animation outside an active voice state or intentional landing demo. Respect prefers-reduced-motion. No animated page transition that delays functional access. Avoid movement that distracts from timed questions.

Copy: short, friendly, direct. Say `Speak in your own words`, `Review your answer`, `Find what needs revisiting`. Avoid `AI-powered pedagogical intelligence`, excessive exclamation points, fake success claims, and jargon. Use real language names in their native scripts when possible. Student uncertainty is evidence, not a personal failure. Use `Needs review` rather than `Weak students`.

## 9. Codex implementation sequence and acceptance tests

1. Inspect existing routes, UI components, styling and tests. Map this spec to existing pages. Preserve APIs, auth, storage, session flow, recording and backend contracts. Do not invent routes or remove working features. Identify unsupported proposed actions before implementation.
2. Install/load General Sans (or licensed DM Sans fallback) using existing setup, update CSS variables and Tailwind/shadcn theme if applicable. Replace default framework tokens with the exact specified grey/teal/blue palette, including inputs, dropdowns, dialogs, skeletons, toasts and charts. Verify existing app still compiles.
3. Create or normalize shared Button, Card, Input, StatusChip, VoiceRecorder, Transcript, SessionCode and PageHeader components. Reuse existing recording logic. Test focus, disabled, hover and errors.
4. Apply landing, teacher creation and join screens. Check at 320, 390, 768, 1024 and 1440px. Confirm no clipped headings, no overflow and no dead CTA.
5. Apply student diagnostic and teacher live/report screens. Verify actual end-to-end flow with a teacher and at least two test students. Test mic permission denial, recording, stop, transcription, retry, session timeout, empty and error states. Use existing tests or add targeted tests for touched UI.
6. Run repository's actual lint, typecheck, test and production build commands. Inspect screenshots of key screens at desktop/mobile. Verify no old cream-dominant backgrounds, lavender primary buttons, or serif defaults remain. Verify matching rounded media, consistent aligned text, teal active steps, blue join action, mobile safe areas, and no clipped pill labels. Ensure sample data is explicitly labeled, links/actions work, language scripts render, contrast and keyboard navigation pass. Do not claim success without checking results. Report changed files, test outcomes and remaining blockers.

**Instruction to Codex:** Treat this file as the source of truth for styling. Prioritize tokens, shared components and the main demo path before decorative marketing. Make the existing app visually cohesive; never redesign functional architecture merely to match a reference. Do not copy Wispr trademarks, logos or private assets. Use original DoubtMap copy and visual identity.

## 10. Design quality gates — before shipping

- Compare landing screenshots against both supplied references for the visual rhythm, not copied assets: grey canvas, white cards, deep teal numbered active card, blue pill with circular arrow, rounded media, clean type.
- All routes use the same global tokens, including auth, history, teacher report, student diagnostics, dropdowns, dialogs, errors and skeletons. No leftover default shadcn themes, hardcoded old cream/lavender surfaces or serif headings.
- Check main demo flow: teacher creates session → QR/code → student joins → voice recording → transcript review → teacher receives actual diagnostic data → concept map → revisit recommendation. Do not add or remove functional features solely for visual alignment.
- Ensure rounded cards do not clip focus rings, menus, waveform labels or content. Images are rounded, not stretched; media panels never overlap text. Check headings, role CTA label and arrow inset alignment, equal card heights, and readable translated text.
- No fabricated users, metrics, endorsements, badges, certifications, testimonials, or demo graph evidence. Distinguish sample UI clearly from real classroom data.
- Run repo's actual lint, typecheck, tests and build. Check keyboard focus, microphone denial, loading/empty/error states, contrast and mobile scrolling. Report concrete failures and unresolved limitations rather than claiming a finished redesign without verification.

## 11. References

Primary visual sources: two user-provided mobile screenshots of Brisk Teaching and SchoolAI. Screenshot colors were sampled in flat regions after ICC conversion to sRGB. The grey canvas, teal active card, blue action, white surface and lime illustration backing are taken directly from those samples. All other values are chosen for implementation consistency.

- Brisk Teaching: https://www.briskteaching.com/
- SchoolAI: https://schoolai.com/
- Independent SchoolAI audit (General Sans and palette): https://tribedesignworks.com/learning-industry-brands/schoolai
- General Sans: https://www.fontshare.com/fonts/general-sans
- Wispr Flow: https://wisprflow.ai/
- Wispr official rebrand: https://wisprflow.ai/rebrand
- Wispr media kit: https://wisprflow.ai/media-kit
- Scaler × Wispr hackathon: https://hackos.scaler.com/wispr/
- Prior Wispr design audit: https://www.uitaste.dev/library/wispr-flow-landing

This is an original design specification, not an official brand guide. Live source CSS was not independently inspected. Reviewed 30 November 2026.
