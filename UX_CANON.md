# VÂLCEA CLAR — UX CANON

Status: implementation contract for the public site.

## Reference model

VÂLCEA CLAR uses a **Washington Post–inspired editorial information architecture**, adapted for a local Romanian publication. This is a functional reference, not a visual clone and not a reuse of protected brand assets.

## Binding principles

1. **continuous_story_first** — the homepage is a continuously updated editorial front page, not a generic card grid.
2. **Editorial hierarchy before symmetry** — one clear lead, a latest-news rail, then a chronological/local stream and section blocks.
3. **Strong masthead** — VÂLCEA CLAR is visually dominant; navigation is secondary and section-led.
4. **Fast scanning** — kicker, headline, dek, timestamp and source context must be legible without opening every story.
5. **Local relevance** — section navigation follows the actual Vâlcea newsroom taxonomy.
6. **Evidence visible** — article pages preserve explicit sources/documents and clear factual framing.
7. **Mobile is editorial, not collapsed desktop** — hierarchy survives on small screens; navigation can scroll horizontally and story order stays intact.
8. **No fake popularity metrics** — do not invent “most read”, engagement, live status or audience counts without real telemetry.
9. **No decorative remote media** — public `<img>` assets remain local, registered and validated.
10. **Fail closed** — UX changes must not weaken newsroom publication gates, media provenance checks, route validation or production deployment controls.

## Homepage order

1. one-line edition/update status
2. shortcuts to the daily guides (menu, restaurants, events, cinema, theatre, ski, gyms, housing prices)
3. lead story + latest rail
4. ski conditions, in season
5. continuous local stream (“În Vâlcea, acum”)
6. one-line invitation to write to the newsroom on WhatsApp
7. upcoming events
8. invitation to follow the Facebook page
9. footer/legal

Each current story appears in only one homepage block. Placeholder tiles (empty menus, counters, past events) are not shown.

## Article page order

1. return/navigation context
2. section kicker
3. headline
4. dek
5. newsroom + timestamp
6. contextual media and caption when available (the photo is visible without scrolling on mobile)
7. format signpost
8. article body
9. share buttons (after the text)
10. Facebook discussion: up to four selected reader comments without names, and the “Comentează și tu” button; never under accidents, deaths, crimes or minors
11. sources and documents
12. “Știi mai mult sau ai găsit o greșeală?”: WhatsApp message to the newsroom, with the story already named
13. related stories: two from the same section, then the newest from the others
14. one guide that fits the section; never under SIGURANȚĂ stories
15. invitation to follow the Facebook page

## Commercial rules

- Most readers arrive on an article from Facebook, so every article must offer a next story and a way to come back.
- Guides are the commercial core of the site; they stay one tap away from the first screen of the homepage.
- Advertising is not published yet. When it is, it must be labelled and kept apart from news and guide rankings.
- Do not publish prices or offers for businesses before they are decided.
- No text under 12px; buttons and chips are at least 44px tall.
- “Ultimele știri” is strictly chronological.

## WhatsApp contact

- On only while `content/site.json` has a number in `whatsapp` (`407` + 8 digits); empty means e-mail only. Publish the number only when incoming messages reach the newsroom.
- “Trimite o informație” in the header and footer opens `/scrie-ne/`, with WhatsApp, e-mail and what happens to a message.
- Contact buttons on articles and the homepage are outlined, in the site colors: one filled button per block stays for the main action. No floating bubble, no WhatsApp green.
- “Scrie-ne pe WhatsApp” is the contact; “Trimite mai departe” is sharing. Keep the two wordings apart.
- The article invitation never asks for photos, because it also appears under accidents and deaths.

## Product-aware article UX

**Section and editorial product are separate axes.** A story may belong to ECONOMIE, ADMINISTRAȚIE or CULTURĂ while its reader-facing product is PE SCURT, CLARIFICĂM, VERIFICAT, CE URMEAZĂ, VÂLCEA AZI, WEEKEND CLAR, DOSAR, UNDE IEȘIM, PROFIL/OAMENI, ANCHETĂ or PAMFLET/SATIRĂ.

The masthead, typography system and core navigation stay recognizably VÂLCEA CLAR. Product differences change editorial grammar, not brand identity:

- **PE SCURT** — compact reading measure, essential context first.
- **CLARIFICĂM / VERIFICAT** — evidence-forward signpost and stronger source treatment.
- **CE URMEAZĂ** — follow-up framing, deadlines and next steps when supplied by CIVORA.
- **VÂLCEA AZI** — default continuous-news treatment.
- **WEEKEND CLAR / UNDE IEȘIM** — service-oriented treatment for plans, events and useful details.
- **DOSAR / ANCHETĂ** — long-form measure, stronger hierarchy, document/source emphasis.
- **PROFIL/OAMENI** — portrait-led treatment when verified media exists.
- **PAMFLET/SATIRĂ** — unmistakable format disclosure; satire never visually masquerades as straight news.

The public projection must prefer an explicit CIVORA product field. Fallback inference is conservative and may never upgrade an ordinary story into ANCHETĂ, VERIFICAT or another higher-claim format without a canonical signal.

## Header, navigation and footer (2027 refresh)

- Compact sticky header: masthead, one-line descriptor, “Trimite o informație” tip link.
- One visible navigation row: Ultimele, Unde ieșim, Imobiliare, then the news sections. No hamburger; on mobile it scrolls horizontally.
- Editorial formats that have articles are listed in the footer, with sections, social accounts and legal pages. The default format (Vâlcea azi) is not shown as a badge on stories.

## Visual language

- white/neutral editorial canvas
- black typography and rules
- restrained VÂLCEA CLAR accent color
- serif headlines and long-form reading text
- sans-serif utility/navigation text
- dense but readable desktop hierarchy
- simplified single-column mobile flow

## Anti-regression contract

The generated homepage must expose `data-layout="continuous-story-first"` and use the editorial classes exercised by `tests/test_site_ux.py`. A renderer that falls back to a generic `hero + grid` homepage violates this canon even if CSS still contains editorial classes.
