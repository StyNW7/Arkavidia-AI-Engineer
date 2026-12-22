# Product
 
<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
React + Vite + TypeScript + Tailwind CSS (user's choice), in `Milestone-2/prototype/`. Backend: the FastAPI service the M2 notebook exports (`Milestone-2/service/`, `POST /api/recommend`), deployed on Vercel through `Milestone-2/api/` + `Milestone-2/hosted/` (precomputed E5 query vectors, Groq for explanations).

## Users
Event organizers of Telkom AI Connect (case study) who must choose who receives a limited number of personal Luma invitations for an upcoming event. Secondary audience: Arkavidia 11.0 AI Engineer judges reviewing the Milestone 2 demo (via a recorded video or a link).

## Product Purpose
The organizer describes the event target in everyday Indonesian. The system retrieves supporting passages from the Telkom AI Connect corpus, maps the description to the inputs of the Milestone 1 Audience Fit model, ranks historical (synthetic) candidates, and explains the ranking with traceable references and stated limitations. Success = every value, score and claim can be traced to its source: explicit input, a corpus chunk, an assumption, or model output.

## Positioning
The LLM never scores. Scores and order come only from the M1 model (XGBoost, rebuilt identical to the M1 report); retrieval only interprets the description, and generation only explains. Guardrails restore model order and reject unsupported claims (profession, numbers).

## Operating Context
Used next to the M2 notebook (`Milestone-2/AI_M2_RAG_Audience_Fit.ipynb`) and the deck. Two runtime modes (confirmed): live mode calls FastAPI for any description; when the backend is unreachable, it falls back to the 7 precomputed runs in `demo_bundle.json` (S1–S6 + DEMO).

## Capabilities and Constraints
- Statuses: `ready`, `ready_with_assumptions`, `needs_clarification` (provisional Frekuensi ranking).
- Value provenance: `eksplisit`, `pemetaan_dokumen`, `asumsi`, `tidak_diketahui`.
- Model reads only format, title, date (H-40 cutoff). Location is not a model feature (flag/filter/ignore policy only). Profession, skills and attendance are not recorded.
- Dates must be after the training period (fit_until 2026-03-07 + 40 days) or the API returns 422.
- UI language: Indonesian.

## Brand Commitments
Own neutral product identity "Audience Fit" with the line "Studi kasus Telkom AI Connect · Arkavidia 11.0". No Telkom logos or brand colors; must not look like an official Telkom product. No team name shown.

## Evidence on Hand
Real pipeline outputs: `Milestone-2/exports/demo_bundle.json` (scenarios, ablation, replay evaluation, corpus inventory, taxonomy) and `audiencefit-types.ts`. Participant data is synthetic (IDs G0001…); always say so. No testimonials, usage metrics or deployment claims exist; do not invent them.

## Product Principles
1. Traceability over persuasion: show where every value came from.
2. Model decides order; text only explains.
3. Say what is unknown, and ask instead of guessing.
4. Synthetic data, stated plainly.

## Accessibility & Inclusion
No specific standard set; target WCAG 2.2 AA contrast and keyboard access.
