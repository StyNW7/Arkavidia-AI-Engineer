---
name: Audience Fit
description: Event-audience recommendation prototype drawn as a train line map, from the organizer's sentence to the explanation.
colors:
  paper: "#ffffff"
  platform-ground: "#f3f4ef"
  rail: "#e9ebe4"
  line-1: "#dcdfd6"
  line-2: "#c9cec4"
  cabin-navy: "#15233b"
  ink-2: "#34425a"
  ink-3: "#4b576b"
  ink-4: "#646e80"
  cabin-raised: "#22324f"
  cabin-muted-text: "#b8c3d6"
  cabin-ring: "#3b4d6e"
  live-signal: "#4fd08f"
  line-deskripsi-slate: "#56627a"
  line-retrieval-teal: "#00957f"
  line-retrieval-ink: "#00695a"
  line-retrieval-tint: "#e3f4f0"
  line-pemetaan-ochre: "#b87700"
  line-pemetaan-ink: "#7c5000"
  line-pemetaan-tint: "#fbf0d9"
  line-model-blue: "#2f5fd0"
  line-model-ink: "#2349a8"
  line-model-tint: "#e6edfb"
  line-penjelasan-plum: "#b03a7a"
  line-penjelasan-ink: "#8a2b5f"
  line-penjelasan-tint: "#f8e6ef"
  selected-tint: "#e9eefb"
  status-ok: "#1e7b4f"
  status-ok-tint: "#e2f3e9"
  status-warn: "#8f5c00"
  status-warn-tint: "#fcf1d8"
  status-stop: "#b42318"
  status-stop-tint: "#fde8e6"
  factor-positive: "#2f5fd0"
  factor-negative: "#b4532a"
typography:
  display:
    fontFamily: "Overpass, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.6rem"
    fontWeight: 800
    letterSpacing: "-0.015em"
  headline:
    fontFamily: "Overpass, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.45rem"
    fontWeight: 800
    lineHeight: 1.25
    letterSpacing: "-0.015em"
  title:
    fontFamily: "Overpass, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.95rem"
    fontWeight: 800
  body:
    fontFamily: "Overpass, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.94rem"
    fontWeight: 400
    lineHeight: 1.625
  body-small:
    fontFamily: "Overpass, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8rem"
    fontWeight: 400
    lineHeight: 1.375
  label:
    fontFamily: "Overpass, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 700
    letterSpacing: "0.06em"
  table-head:
    fontFamily: "Overpass, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.72rem"
    fontWeight: 700
    letterSpacing: "0.025em"
  mono-id:
    fontFamily: "Overpass Mono, ui-monospace, monospace"
    fontSize: "0.78rem"
    fontWeight: 600
    fontFeature: "tnum"
  mono-figure:
    fontFamily: "Overpass Mono, ui-monospace, monospace"
    fontSize: "1.6rem"
    fontWeight: 600
    lineHeight: 1
    fontFeature: "tnum"
rounded:
  xs: "4px"
  sm: "6px"
  md: "8px"
  control: "10px"
  banner: "12px"
  panel: "14px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  2xl: "24px"
  stage-gap: "40px"
  section: "48px"
  rail-column: "360px"
components:
  button-primary:
    backgroundColor: "{colors.cabin-navy}"
    textColor: "{colors.paper}"
    typography: "{typography.title}"
    rounded: "{rounded.control}"
    height: "48px"
  button-primary-hover:
    backgroundColor: "{colors.ink-2}"
  button-primary-disabled:
    backgroundColor: "{colors.line-2}"
    textColor: "{colors.ink-3}"
  segmented-option-active:
    backgroundColor: "{colors.cabin-navy}"
    textColor: "{colors.paper}"
    rounded: "{rounded.sm}"
  input-text:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.cabin-navy}"
    rounded: "{rounded.control}"
    padding: "12px 14px"
  chip-chunk:
    backgroundColor: "{colors.line-retrieval-tint}"
    textColor: "{colors.line-retrieval-ink}"
    typography: "{typography.mono-id}"
    rounded: "{rounded.sm}"
    padding: "3px 6px"
  chip-chunk-muted:
    backgroundColor: "{colors.platform-ground}"
    textColor: "{colors.ink-3}"
    typography: "{typography.mono-id}"
    rounded: "{rounded.sm}"
    padding: "3px 6px"
  status-badge:
    rounded: "{rounded.sm}"
    padding: "2px 8px"
  panel:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.panel}"
  top-bar:
    backgroundColor: "{colors.cabin-navy}"
    textColor: "{colors.paper}"
    height: "60px"
  ranking-row-selected:
    backgroundColor: "{colors.selected-tint}"
  station:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.full}"
    size: "33px"
  stage-ring:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.full}"
    size: "30px"
  stage-rail:
    rounded: "{rounded.full}"
    width: "6px"
  api-pill:
    backgroundColor: "{colors.cabin-raised}"
    textColor: "{colors.paper}"
    rounded: "{rounded.full}"
    padding: "6px 12px"
  input-rail-column:
    backgroundColor: "{colors.rail}"
    width: "360px"
---

# Design System: Audience Fit

## Overview

**Creative North Star: "The Line You Can Ride Back"**

Every recommendation run is drawn as a KRL/MRT line diagram: six stations from the organizer's Indonesian sentence to the explanation, each one a place you can stop and inspect. The interface borrows the commuter-rail signage vocabulary rather than the SaaS dashboard: a navy cabin bar, a pale platform-grey ground, white panels like station boards, and one saturated line hue per pipeline stage, applied identically wherever that stage appears (route strip, the vertical stage rail that runs down the page, section rings, chips, meters).

Colour therefore carries meaning, not mood. A hue tells you which stage a fact came from; a status colour tells you whether the run can be trusted, and it never appears without an icon and a word. Provenance is spoken in station glyphs (filled stop, interchange ring, dashed ring, hollow ring) so that "where did this value come from" is legible at a glance. The build rejects numbers that float without a source, decorative gradients, and card grids of vanity metrics.

The surface is dense but calm: tables and evidence lists sit on flat white panels with hairline borders, figures are set in Overpass Mono with tabular numerals, and motion is limited to the line being drawn left to right when a new result arrives.

**Key Characteristics:**
- One line hue per pipeline stage, reused identically across every component.
- Flat station-board panels on a platform-grey ground; navy cabin bar on top.
- Provenance shown as station glyphs, status always as icon + label + colour.
- Overpass signage sans everywhere; Overpass Mono only for IDs, scores and chunk IDs.
- The route strip (horizontal) and the stage rail (vertical) are the signature components: the same line, seen across and then ridden down.

## Colors

A strict green-grey neutral ramp tinted toward the navy cabin, punctuated by five stage line hues and three status colours that each carry one job.

### Primary
- **Cabin Navy** (#15233b): The ink of the system. Top bar background, body text, primary button, active segmented option, selected-row ring.
- **Cabin Raised** (#22324f), **Cabin Ring** (#3b4d6e) and **Cabin Muted Text** (#b8c3d6): Raised surfaces, their 1px ring, and secondary text inside the navy bar only (API pill, brand mark tile, mobile nav divider, subtitle, inactive nav).
- **Live Signal** (#4fd08f): the 8px dot inside the API pill when the backend is live; never used outside the navy bar.

### Stage Lines
Each stage owns a full-strength line hue, a darker ink for text on tint, and a pale tint.
- **Deskripsi Slate** (#56627a): the sentence station; text on rail grey.
- **Retrieval Teal** (#00957f / ink #00695a / tint #e3f4f0): retrieval station and rail, chunk chips, facet value tags, document-mapping provenance ring.
- **Pemetaan Ochre** (#b87700 / ink #7c5000 / tint #fbf0d9): mapping station and the dashed "asumsi" provenance ring.
- **Model Blue** (#2f5fd0 / ink #2349a8 / tint #e6edfb): model input and M1 ranking (they share one line), score bars, the global focus outline and caret, "Mengubah input model" tag.
- **Penjelasan Plum** (#b03a7a / ink #8a2b5f / tint #f8e6ef): explanation station. Plum replaced the contract's violet because violet sat too close to model blue under colour-vision deficiency.

### Status
- **Siap Green** (#1e7b4f on #e2f3e9), **Asumsi Amber** (#8f5c00 on #fcf1d8), **Klarifikasi Red** (#b42318 on #fde8e6): run status, inline notes and validation errors.

### Factor Pair
- **Positive Blue** (#2f5fd0) and **Negative Rust** (#b4532a): the diverging TreeSHAP factor bars, positive to the right of a centre hairline, negative to the left.

### Neutral
- **Paper** (#ffffff) panels; **Platform Ground** (#f3f4ef) page; **Rail** (#e9ebe4) meter tracks, quiet tags, skeletons; **Line 1** (#dcdfd6) hairlines and panel borders; **Line 2** (#c9cec4) input borders and disabled fills; **Ink 2 to 4** (#34425a, #4b576b, #646e80) secondary text, captions and placeholders.

### Named Rules
**The One Line, One Stage Rule.** A stage hue appears only where that stage is being shown, and it is the same hue in the route strip, the stage ring and rail, and any chip or meter of that stage. Never use a line hue as decoration, and keep stage hues out of the navy bar (its active nav underline is white).

**The Never Colour Alone Rule.** Status green, amber and red always travel with a lucide icon and a written label (Siap, Siap dengan asumsi, Perlu klarifikasi). A coloured dot alone is allowed only where its label is supplied by `title` and `aria-label` next to a labelled row.

**The Navy Selection Rule.** The selected thing is marked with a Cabin Navy ring (2px inset on a ranking row, 1px inset plus navy border on a scenario button) over the selected tint (#e9eefb). Crimson is not used for selection; red belongs to status only.

## Typography

**Display / Body Font:** Overpass (400, 600, 700, 800), with ui-sans-serif fallback. A "SepDot" face is stacked first with `unicode-range: U+00B7` so the middle-dot separator renders from a system face, because Overpass's own dot sits too far right.
**Mono Font:** Overpass Mono (400, 600), the same signage skeleton in fixed width, used only for participant IDs, chunk IDs, ranks, scores and code.

Overpass is the highway-signage face; set heavy (800) for headings and light-touch (400) for prose, it reads like station wayfinding rather than a product marketing page.

### Hierarchy
- **Display** (800, 1.6rem, -0.015em): page title of the Evaluasi and Korpus views only.
- **Headline** (800, 1.45rem from `sm`, 1.25rem below, line-height 1.25, -0.015em, balanced wrap): stage section heads, set beside the stage ring.
- **Title** (800, 0.95rem to 1rem): panel subheads and the primary button label.
- **Body** (400, 0.94 to 0.98rem, line-height 1.625, measure 72 to 78ch): section intros, explanations, chunk text (chunk drawer uses 1.7 line-height at 68ch).
- **Body Small** (400 to 600, 0.76 to 0.86rem): captions, table cells, helper text.
- **Label** (700, 0.75rem, 0.06em, uppercase, Ink 3): names a block or field inside a panel (form field, "Yang dibaca model M1", "Rujukan yang dipakai"). Table headers use the same treatment at 0.72rem with 0.025em tracking.
- **Mono ID** (600, 0.78rem, tabular): chunk chips, scenario IDs, table figures (0.8 to 0.82rem). **Mono Figure** (600, 1.6rem, line-height 1) for the selected candidate's ID and rank, with a small "sintetis" rail tag beside the ID (never above it).

### Named Rules
**The Mono Means Machine Rule.** Overpass Mono is reserved for values produced by the data or the pipeline (IDs, ranks, scores, counts in tables, code). Human prose and labels are never mono.

**The Tabular Figures Rule.** Every number that may be compared in a column or across runs gets `tabular-nums` (the `.tnum` utility).

## Layout

A sticky 60px navy bar, then a two-column workspace capped at 1680px: a 360px input column (description input, kuota, location policy, primary button, saved scenarios) and a fluid main column (route strip, then the stage sections). From `lg` (1024px) the input column is tinted Rail (#e9ebe4), bleeds to the left edge, carries a 1px Line 1 right border, and sticks full height under the bar with its own scroll; below `lg` it stacks on top untinted and the scenario list becomes a horizontal scroller. Stage sections sit 40px apart and are indented 40px (48px from `sm`) so the stage ring and rail live in the left gutter. The first section, "Ringkasan target dan hasil", is the at-a-glance answer: a status row on the status tint, the fields the model reads beside context fields, and a top-5 mini ranking. Reading views (Evaluasi, Korpus) are capped at 1280px with 48px between sections.

Spacing follows Tailwind's 4px step: 12px and 16px gaps inside panels, 16px between paired panels, 24px between columns, 20px panel padding on detail cards. Paired content uses asymmetric fractional grids (1.55fr / 330px+ for ranking + candidate; 1.5fr / 1fr for explanation; 1.1fr / 1fr for evidence) that collapse to one column below `xl` or `lg`. The candidate panel sticks at 124px from the top on `xl`. Breakpoints are Tailwind defaults (sm 640, md 768, lg 1024, xl 1280, 2xl 1536); low-priority table columns appear only at `2xl`.

## Elevation & Depth

Flat. Depth comes from tonal layering (platform ground, white panel, rail-grey tracks) and 1px hairlines, not shadows. Shadows appear only as structural rings or as the one true overlay.

**Shadow Vocabulary:**
- `inset 0 0 0 2px var(--color-ink)`: selected ranking row.
- `inset 0 0 0 1px var(--color-ink)`: selected scenario button (with navy border, reads as a 2px ring).
- `0 1px 0 var(--color-line-1)`: sticky table header divider.
- `0 0 0 1px var(--color-line-1), -24px 0 60px -20px rgba(21,35,59,.35)`: the chunk drawer, the only lifted surface, over a navy backdrop at 34% opacity.

**The Station Board Rule.** Panels never cast shadows; if something needs to feel lifted, it is a dialog.

## Shapes

Gently rounded signage: panels 14px, controls (textarea, primary button, scenario buttons) 10px, the error banner 12px, number input 8px, chips, badges and segmented options 6px, tiny tags 4px. Circles are reserved for the line language: stations (33px ring, 7px stroke), stage rings (30px, 7px stroke), provenance glyphs, meter tracks and status dots. Route segments are 7px-tall bars, dashed (9px on, 6px off) when the ranking is provisional; the vertical stage rail is a 6px fully rounded bar. Borders are 1px hairlines on panels and chips, 1.5px on inputs.

## Components

### Route Strip (signature)
The run as a line map and the page's navigation. A panel holding six equal columns; each station is a 33px white circle with a 7px ring in its stage hue, sitting on one continuous 7px rail layer beneath the stations: the rail is split into twelve equal half-columns, and each segment between two stations takes the hue of its destination station (the outer halves stay empty). Below each station: stage name (800, 0.86rem), metric in tabular Ink 3, and an optional status note tag. The station of the section in view fills solid with its hue; hover scales to 1.1. A station needing attention carries a 15px health dot at its upper right (8px above, 10px beyond the ring): a note is a white dot with a 3.5px Cabin Navy border and a 2px white halo; a stop is a solid Klarifikasi Red dot with a 2.5px white halo. Shape and weight differ, not just hue, and the note tag and screen-reader text name the state. A provisional ranking dashes the segment into the ranking station (9px on, 6px off). On a new result the whole rail layer draws left to right in one 700ms clip sweep while stations settle from scale .72 to 1 (360ms, staggered 60ms, no fade); while loading, rings turn Line 2 and pulse. Below `sm` names shorten (Teks, Rujukan, Peta, Input, Ranking, Alasan).

### Stage Section and Section Head (signature)
Character: riding the line down the page. Each stage section is indented into a left gutter where a 30px white stage ring with a 7px border in the stage hue sits level with the headline, and a 6px rail in the same hue runs from the ring down to the next section's ring (the last section has no rail). Beside the ring: the headline and a small uppercase tag stating whether the stage changes model input (model blue on tint) or only explains (Ink 3 on rail). Optional aside floats right; optional intro paragraph at 72ch.

### Collapsible Facet Panel
Retrieval facets are panels collapsed by default. The header row is a toggle (chevron rotating from -90deg, facet name in 800, the mapped value as a teal tag, "n/m lolos" count) with the supporting chunk chips visible in the header even when closed; opening reveals the query and the full retrieval rows.

### Buttons
- **Primary** (Cari kandidat): full-width, 48px tall, navy, 10px radius, 800 weight, leading lucide icon. Hover Ink 2, active scales to .99, disabled Line 2 fill with Ink 3 text and not-allowed cursor; while running shows a spinning loader and "Menjalankan pipeline...".
- **Quiet** (example prompts): paper, 1px Line 1 border, 6px radius, 0.76rem semibold Ink 3; hover darkens border and text.
- **Scenario button**: paper row with mono ID, name and a status dot; selected per the Navy Selection Rule.

### Segmented Control
Location policy (Tandai / Saring / Abaikan): a 40px paper track with 1.5px Line 2 border and 3px inset; the active option is a navy 6px pill with white text; inactive hover is Platform Ground. Focus is shown on the option via `:has(:focus-visible)`.

### Inputs
Textarea and number field: paper, 1.5px Line 2 border, 10px (textarea) or 8px (number) radius. Hover Ink 4 border, focus Cabin Navy border with no outline, caret Model Blue. Invalid number field takes a Status Stop border with a red message below.

### Chunk Chip
Opens the source passage in the drawer. Mono ID, 6px radius, 1px border; retrieval tone is teal ink on teal tint, muted tone is Ink 3 on Platform Ground. Hover deepens border and tint.

### Status Badge and Banner
Badge: icon (CheckCircle2, AlertTriangle, HelpCircle) plus label in the status colour on its tint, 6px radius, small (0.75rem) or large (0.875rem). Error banner: 12px radius, Stop tint, pale red border, `role="alert"`.

### Panels and Tables
Panels are white, 1px Line 1 border, 14px radius. A panel may open with a status row tinted in the status colour (as in the summary section). Tables inside use uppercase table-head labels, 1px row hairlines, mono tabular figures right-aligned, a pale hover (#f7f8fb), keyboard-focusable rows with Model tint on focus, and a caption footer in 0.78rem Ink 3.

### Meters and Factor Bars
Meter: 8px Rail track, rounded full, filled in the relevant stage hue (Model Blue for scores). Factor bar: 12px tall diverging bar from a centre Line 2 hairline, Positive Blue right, Negative Rust left, value in mono to the right.

### Provenance Glyph
Station symbols for value source: eksplisit is a filled navy stop; pemetaan_dokumen a teal interchange ring with a teal core; asumsi a dashed ochre ring; tidak_diketahui a dotted hollow Ink 4 ring. Always shown with its label in the legend.

### Top Bar
Navy, 60px, sticky. Brand mark (navy tile with a three-station teal-ochre-blue line), product name in 800, case-study subtitle in Cabin Muted Text. Page nav links are semibold, muted until active; the active link turns white with a 3px white underline. Below `sm` the nav wraps to a second 40px row divided by a Cabin Raised hairline. The API pill at right is always neutral Cabin Raised: when live it gains a 1px Cabin Ring and an 8px Live Signal dot plus the index version in mono; when connecting it shows a spinner; when offline it is a button with WifiOff, a retry icon and #d5dceb text, hovering to #2d3f60.

### Text Origin Icon
Generated text is labelled by origin: lucide Sparkles only when the text came from the LLM (Claude), lucide FileText when it came from the template. Both sit at 14px before the origin label.

### Chunk Drawer
A native `<dialog>` sliding in from the right (260ms), up to 560px wide and full height, over a 34% navy backdrop, holding the chunk text at reading measure.

## Do's and Don'ts

### Do:
- **Do** give every pipeline stage exactly its line hue from `@theme` (`--color-st-*`) and reuse it unchanged in the route strip, section ring and that stage's chips and meters.
- **Do** pair every status colour (#1e7b4f, #8f5c00, #b42318) with a lucide icon and a written Indonesian label.
- **Do** mark selection with a Cabin Navy ring over #e9eefb, and focus with the 2.5px Model Blue outline offset 2px.
- **Do** set IDs, ranks, scores and chunk IDs in Overpass Mono with tabular numerals, and everything else in Overpass.
- **Do** keep panels flat (1px #dcdfd6 border, 14px radius, no shadow) on the #f3f4ef ground.
- **Do** show where a value came from with the four provenance glyphs and their legend.
- **Do** mark LLM-written text with Sparkles and template text with FileText, and never use Sparkles as decoration.
- **Do** run each stage section's 6px rail in its stage hue from its 30px ring to the next section.
- **Do** turn off route-draw, station-in, pulse, shimmer and drawer slide under `prefers-reduced-motion`.

### Don't:
- **Don't** use a stage hue as decoration, a background wash, or for a stage it does not belong to.
- **Don't** use red or crimson for selection or emphasis; red means "perlu klarifikasi" or an error only.
- **Don't** reintroduce violet for Penjelasan; plum (#b03a7a) is the CVD-safe choice against model blue.
- **Don't** add drop shadows or elevated cards; the only lifted surface is the chunk drawer dialog.
- **Don't** put an uppercase label above a section headline or a hero value as a kicker; the Label style names fields and blocks inside a panel, and qualifiers like "sintetis" sit beside the value as a tag.
- **Don't** put stage hues or status colours in the navy bar; it stays neutral (white, #b8c3d6, #22324f, #3b4d6e) apart from the Live Signal dot.
- **Don't** let a number appear without a visible source: a chunk chip, a provenance glyph, or a table header that names it.
- **Don't** use Telkom branding; the product is Audience Fit, a case-study prototype.
