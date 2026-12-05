# ADR-003: Deterministic Rule-Based Verification Without Synthetic Probability Scores

- **Status**: Accepted
- **Date**: 2026-12-04
- **Context**: Many intelligence prototypes assign arbitrary floating-point numbers (e.g., `"confidence: 0.83"`) without calibrated statistical grounding, or treat three reposts of a single press release as three independent confirmations.

## Decision

1. **Discrete Epistemic Statuses**: Claims use explicit, auditable statuses:
   - `UNREVIEWED`
   - `SUPPORTED`
   - `CONTRADICTED`
   - `UNCERTAIN`
   - `WITHDRAWN`
2. **Transitive Root-Source Independence**: Before counting supporting evidence, the verification engine resolves each observation's `Source` up its `parent_source_id` DAG to its transitive root origin(s). Multiple observations sharing the same root source count as **1 independent origin**, with an explicit derivation note in `Claim.explanation`.
3. **Temporal Validity vs. Contradiction**: Two claims on `(subject_entity_id, predicate)` with incompatible values are classified as `CONTRADICTED` **only** if their validity intervals `[valid_from, valid_to]` overlap (or are contemporaneous within the property's comparability window). Non-overlapping sequential intervals are recorded as legitimate **historical state transitions**.
4. **Freshness / Staleness**: Dynamic telemetry properties (e.g., water level, operational status) define configurable freshness windows; claims backed solely by observations older than the freshness threshold relative to the evaluation reference time transition to `UNCERTAIN` with a staleness explanation unless superseded or confirmed.
5. **Human-in-the-Loop Governance**: Human reviewers can adjudicate claims (`SUPPORTED`, `UNCERTAIN`, `WITHDRAWN`, etc.) only by providing an actor identifier and written rationale, producing an append-only `ReviewAuditRecord` capturing `previous_state` and `new_state`.

## Consequences
- Analysts receive transparent, inspectable reasoning strings explaining *why* a status was assigned.
- Circular/echo-chamber reporting is systematically neutralised.
