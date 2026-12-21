---
version: 1
slug: "milestone-2-prototype"
primary_target: "Milestone-2/prototype"
related_targets: []
---

# Surface brief: Audience Fit prototype (Milestone 2)

Scope: Milestone-2/prototype (React + Vite + TS + Tailwind). Mode: Operate. Audience: Telkom AI Connect event organizers; Arkavidia judges via video/link.
Job: describe an event target in Indonesian, then trace retrieval → mapping → M1 input → ranking → explanation, including limited-evidence behaviour.
Proof: real pipeline output (FastAPI /api/recommend; fallback demo_bundle.json S1–S6 + DEMO). Synthetic IDs only.
Constraints: no Telkom branding; LLM never scores; Indonesian UI.

## Direction contract

THESIS: Every recommendation run is a train line you can ride back: stations from the organizer's sentence to the explanation, each one inspectable. Refuses the generic SaaS card dashboard where numbers float without provenance.

OWN-WORLD: KRL/MRT line-diagram language. Platform-grey ground (#F3F4EF) from one strict neutral ramp, navy shell (#15233B). Each stage owns one line hue at full strength, used identically in the route strip, section headers and chips: Deskripsi slate #56627A, Retrieval teal #00957F, Pemetaan ochre #B87700, Model blue #2F5FD0, Penjelasan plum #B03A7A (CVD-validated; violet failed against blue). The selected candidate and the station whose section is in view take the reserved treatment: navy ink ring / filled station, never decoration. Provenance as station glyphs: eksplisit filled stop, pemetaan_dokumen interchange ring, asumsi dashed ochre ring, tidak_diketahui hollow grey. Overpass signage sans; Overpass Mono only for IDs, scores, chunk IDs.

STORY: The organizer types a target (or picks a scenario), sees status, follows the line station by station, opens a chunk to read the source passage, inspects candidates' factors and history, and reads limitations and clarification questions. They believe the order comes from the M1 model and every claim is traceable.

FIRST VIEWPORT: Navy top bar (product name, case-study line, mode pill: live API / offline demo). Left column 360px: description textarea, top-k + location policy, primary "Cari kandidat" button, scenario list. Main: route strip with six stations and counts, status banner, then mapping table and ranking side by side.

FORM: Train line map, grounded list position 3 (assigned). seed:8d66f7dd7c88c117

FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
