# Research Notes — Evidence Verification & Multi-Source Fusion Principles

## 1. The Echo-Chamber Problem in Open & Institutional Reporting
In real crisis response, a single municipal bulletin is frequently quoted by local newspapers, repeated on regional radio, and scraped by civic portals within minutes. Naive fusion systems count four reports and elevate confidence—mistaking **information amplification** for **independent corroboration**.

Prototype 001 models source lineage explicitly as a Directed Acyclic Graph (`Source.parent_source_id`). During verification (`backend/app/verification/rules.py`), every supporting or contradicting observation is resolved to its transitive `root_source_id` (with cycle protection). Corroboration counts reflect distinct root origins, never repost volume.

## 2. Separating Source Reliability from Claim Evidence Strength
A historically reliable sensor (`SRC-SEN-NET`) can still transmit stale readings after a battery failure (`ENT-SEN-004`), and a generally noisy public hotline (`SRC-PUB-002`) can provide the earliest valid observation of a road obstruction. Therefore:
- **Source metadata** (`reliability_notes`, `source_type`) describes institutional role and historical characteristics.
- **Claim status** (`UNREVIEWED`, `SUPPORTED`, `CONTRADICTED`, `UNCERTAIN`, `WITHDRAWN`) evaluates concrete evidence topology, temporal alignment, and freshness for a specific proposition.

## 3. Content Integrity vs. Factual Truth
Acquisition computes a SHA-256 `content_hash` for every imported dataset. This guarantees **byte integrity** (proving a payload has not been altered since ingestion and preventing accidental duplicate imports) while explicitly avoiding the fallacy that cryptographic integrity implies factual accuracy.

## 4. Temporal Validity vs. Epistemic Contradiction
World states evolve continuously. An arterial viaduct reported `OPEN` from `06:00–10:00 UTC` and `RESTRICTED_HEAVY_VEHICLES` from `10:00–18:00 UTC` exhibits **temporal progression**, whereas overlapping assertions of `CLOSED` (`08:00–18:00 UTC`) and `OPEN` (`08:30–14:00 UTC`) represent an **epistemic contradiction** requiring human adjudication.
