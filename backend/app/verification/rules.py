"""Pure deterministic rule engine for Layer D (Evidence and Verification Engine).

Key guarantees:
1. No invented statistical probability / numeric confidence scores.
2. Source independence resolved transitively via `parent_source_id` DAG (`root_source_id`).
3. Overlapping validity periods with incompatible values -> `CONTRADICTED`.
4. Non-overlapping sequential validity periods -> recognised as historical progression, NOT contradiction.
5. Configurable freshness rules flag outdated dynamic claims as `UNCERTAIN` (`is_stale=True`).
6. Every evaluation produces a transparent, deterministic natural-language explanation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from backend.app.core.enums import ClaimOriginType, SourceType, VerificationStatus

PRIMARY_INSTITUTIONAL_OR_SENSOR_TYPES = {
    SourceType.SENSOR_TELEMETRY.value,
    SourceType.MUNICIPAL_REPORT.value,
    SourceType.FIELD_INSPECTION.value,
}

NUMERIC_TOLERANCES: dict[str, float] = {
    "water_level_m": 0.15,
    "inundation_depth_m": 0.15,
    "precipitation_rate_mm_h": 2.5,
    "wind_speed_m_s": 2.0,
    "temperature_c": 1.5,
    "load_limit_tonnes": 0.5,
}

PROPERTY_FRESHNESS_HOURS: dict[str, float] = {
    "water_level_m": 6.0,
    "inundation_depth_m": 6.0,
    "precipitation_rate_mm_h": 4.0,
    "wind_speed_m_s": 4.0,
    "temperature_c": 6.0,
    "operational_status": 18.0,
    "structural_clearance_status": 18.0,
    "pump_status": 12.0,
}


@dataclass(frozen=True)
class SourceNode:
    id: str
    name: str
    source_type: str
    parent_source_id: str | None


@dataclass(frozen=True)
class SourceLineage:
    source_id: str
    root_source_id: str
    derivation_depth: int
    chain: list[str]
    cycle_detected: bool = False


@dataclass(frozen=True)
class EvidenceObservationInput:
    observation_id: str
    source_id: str
    observed_at: datetime
    observed_property: str
    observed_value: str
    numeric_value: float | None
    is_unknown: bool


@dataclass(frozen=True)
class PeerClaimInput:
    claim_id: str
    subject_entity_id: str
    predicate: str
    object_value: str
    numeric_value: float | None
    is_unknown: bool
    valid_from: datetime | None
    valid_to: datetime | None
    verification_status: str
    supporting_observations: list[EvidenceObservationInput]


@dataclass(frozen=True)
class ClaimEvaluationResult:
    status: VerificationStatus
    is_stale: bool
    independent_support_roots: list[str]
    independent_contradict_roots: list[str]
    contradicting_observation_ids: list[str]
    historical_prior_claim_ids: list[str]
    discounted_derived_sources: list[str]
    explanation: str


def resolve_source_lineage(
    source_id: str, sources_by_id: dict[str, SourceNode]
) -> SourceLineage:
    """Walk `parent_source_id` links to find the transitive root source and detect cycles."""
    chain = [source_id]
    visited = {source_id}
    current_id = source_id
    cycle = False

    while True:
        node = sources_by_id.get(current_id)
        if node is None or not node.parent_source_id:
            break
        parent_id = node.parent_source_id
        if parent_id in visited:
            cycle = True
            chain.append(parent_id)
            break
        visited.add(parent_id)
        chain.append(parent_id)
        current_id = parent_id

    root_id = chain[-1]
    depth = max(0, len(chain) - 1)
    return SourceLineage(
        source_id=source_id,
        root_source_id=root_id,
        derivation_depth=depth,
        chain=chain,
        cycle_detected=cycle,
    )


def intervals_overlap(
    start_a: datetime | None,
    end_a: datetime | None,
    start_b: datetime | None,
    end_b: datetime | None,
    point_window_minutes: int = 90,
) -> bool:
    """Return True if two validity windows overlap.

    Point-in-time claims (`valid_from` set, `valid_to` None) are treated as active over
    `[valid_from, valid_from + point_window_minutes]` when compared against another point
    claim, or open-ended until superseded if compared against an explicit interval.
    """
    if start_a is None and end_a is None:
        return True
    if start_b is None and end_b is None:
        return True

    delta = timedelta(minutes=point_window_minutes)
    eff_start_a = start_a or end_a
    eff_start_b = start_b or end_b
    assert eff_start_a is not None and eff_start_b is not None

    eff_end_a = end_a if end_a is not None else (eff_start_a + delta)
    eff_end_b = end_b if end_b is not None else (eff_start_b + delta)

    # Half-open interval comparison [start, end): touching boundary (10:00 end vs 10:00 start)
    # represents a clean sequential state transition, NOT a contradiction!
    if eff_start_a == eff_end_a and eff_start_b == eff_end_b:
        return abs((eff_start_a - eff_start_b).total_seconds()) <= point_window_minutes * 60

    return eff_start_a < eff_end_b and eff_start_b < eff_end_a


def values_are_compatible(
    predicate: str,
    val_a: str,
    num_a: float | None,
    val_b: str,
    num_b: float | None,
) -> bool:
    """Determine whether two normalised values for the same property are compatible."""
    if val_a == "UNKNOWN" or val_b == "UNKNOWN":
        return True

    if num_a is not None and num_b is not None:
        tol = NUMERIC_TOLERANCES.get(predicate, 0.05)
        return abs(num_a - num_b) <= tol

    return val_a.strip().upper() == val_b.strip().upper()


def evaluate_claim(
    target: PeerClaimInput,
    origin_type: str,
    peer_claims: list[PeerClaimInput],
    sources_by_id: dict[str, SourceNode],
    reference_time_utc: datetime,
    default_freshness_hours: float = 6.0,
    preserve_human_withdrawn: bool = True,
) -> ClaimEvaluationResult:
    """Deterministically evaluate verification status and generate an auditable explanation."""
    if (
        preserve_human_withdrawn
        and target.verification_status == VerificationStatus.WITHDRAWN.value
    ):
        return ClaimEvaluationResult(
            status=VerificationStatus.WITHDRAWN,
            is_stale=False,
            independent_support_roots=[],
            independent_contradict_roots=[],
            contradicting_observation_ids=[],
            historical_prior_claim_ids=[],
            discounted_derived_sources=[],
            explanation="Claim has been explicitly WITHDRAWN and preserved for historical provenance.",
        )

    # 1. Explicit unknown value check
    if target.is_unknown or target.object_value.strip().upper() == "UNKNOWN":
        return ClaimEvaluationResult(
            status=VerificationStatus.UNCERTAIN,
            is_stale=False,
            independent_support_roots=[],
            independent_contradict_roots=[],
            contradicting_observation_ids=[],
            historical_prior_claim_ids=[],
            discounted_derived_sources=[],
            explanation=(
                f"Property '{target.predicate}' has an explicit UNKNOWN value; missing information "
                "is preserved as UNCERTAIN until observed."
            ),
        )

    # 2. Provenance / unsupported check (Test 003)
    if not target.supporting_observations:
        status = (
            VerificationStatus.UNCERTAIN
            if origin_type == ClaimOriginType.MANUAL_HYPOTHESIS.value
            else VerificationStatus.UNREVIEWED
        )
        return ClaimEvaluationResult(
            status=status,
            is_stale=False,
            independent_support_roots=[],
            independent_contradict_roots=[],
            contradicting_observation_ids=[],
            historical_prior_claim_ids=[],
            discounted_derived_sources=[],
            explanation=(
                "Unsupported / hypothetical claim: no supporting observation evidence is linked "
                "to this assertion."
            ),
        )

    # 3. Compute independent root sources & identify derived/dependent sources (Test 004)
    support_roots: dict[str, list[str]] = {}
    discounted_derived: list[str] = []
    primary_origin_present = False
    latest_observed_at: datetime | None = None

    for obs in target.supporting_observations:
        lineage = resolve_source_lineage(obs.source_id, sources_by_id)
        support_roots.setdefault(lineage.root_source_id, []).append(obs.source_id)
        if lineage.derivation_depth > 0:
            chain_str = " -> ".join(lineage.chain)
            discounted_derived.append(f"{obs.source_id} (derived chain: {chain_str})")
        root_node = sources_by_id.get(lineage.root_source_id)
        if root_node and root_node.source_type in PRIMARY_INSTITUTIONAL_OR_SENSOR_TYPES:
            primary_origin_present = True
        if latest_observed_at is None or obs.observed_at > latest_observed_at:
            latest_observed_at = obs.observed_at

    independent_support_roots = sorted(support_roots.keys())

    # 4. Compare against peer claims on same (subject_entity_id, predicate)
    contradict_roots: set[str] = set()
    contradict_obs_ids: list[str] = []
    conflicting_peer_summaries: list[str] = []
    historical_transitions: list[str] = []

    for peer in peer_claims:
        if peer.claim_id == target.claim_id:
            continue
        if peer.verification_status == VerificationStatus.WITHDRAWN.value:
            continue
        if peer.subject_entity_id != target.subject_entity_id or peer.predicate != target.predicate:
            continue

        compatible = values_are_compatible(
            target.predicate,
            target.object_value,
            target.numeric_value,
            peer.object_value,
            peer.numeric_value,
        )
        if compatible:
            continue

        overlaps = intervals_overlap(
            target.valid_from, target.valid_to, peer.valid_from, peer.valid_to
        )
        if overlaps:
            for p_obs in peer.supporting_observations:
                p_lineage = resolve_source_lineage(p_obs.source_id, sources_by_id)
                contradict_roots.add(p_lineage.root_source_id)
                if p_obs.observation_id not in contradict_obs_ids:
                    contradict_obs_ids.append(p_obs.observation_id)
            conflicting_peer_summaries.append(
                f"{peer.claim_id} ('{peer.object_value}')"
            )
        else:
            historical_transitions.append(peer.claim_id)

    # 5. Evaluate staleness / freshness rule
    freshness_limit_h = PROPERTY_FRESHNESS_HOURS.get(target.predicate, default_freshness_hours)
    is_stale = False
    age_hours = 0.0
    # A claim with an explicit closed historical window (`valid_to < reference_time_utc`) is a
    # historical record, whereas an active/current claim (`valid_to is None or valid_to >= ref`)
    # is subject to freshness checks against its latest supporting observation.
    is_currently_active = target.valid_to is None or target.valid_to >= reference_time_utc
    if is_currently_active and latest_observed_at is not None:
        age_hours = (reference_time_utc - latest_observed_at).total_seconds() / 3600.0
        if age_hours > freshness_limit_h:
            is_stale = True

    explanation_parts: list[str] = []

    # Build source independence explanation clause
    total_obs = len(target.supporting_observations)
    ind_count = len(independent_support_roots)
    explanation_parts.append(
        f"Backed by {total_obs} observation(s) tracing to {ind_count} independent root source(s) "
        f"[{', '.join(independent_support_roots)}]."
    )
    if discounted_derived:
        explanation_parts.append(
            "Derived source(s) not counted as independent corroboration: "
            + "; ".join(sorted(set(discounted_derived)))
            + "."
        )
    if historical_transitions:
        explanation_parts.append(
            f"Non-overlapping sequential difference relative to {', '.join(sorted(historical_transitions))} "
            "classified as legitimate temporal state change rather than contradiction."
        )

    # 6. Assign deterministic status
    if contradict_roots:
        ind_contra = sorted(contradict_roots)
        explanation_parts.insert(
            0,
            f"CONTRADICTED during overlapping validity period by {len(ind_contra)} independent "
            f"root source(s) [{', '.join(ind_contra)}] via {', '.join(conflicting_peer_summaries)}. "
            "Human review required; system will not silently adjudicate competing sources.",
        )
        return ClaimEvaluationResult(
            status=VerificationStatus.CONTRADICTED,
            is_stale=is_stale,
            independent_support_roots=independent_support_roots,
            independent_contradict_roots=ind_contra,
            contradicting_observation_ids=contradict_obs_ids,
            historical_prior_claim_ids=sorted(historical_transitions),
            discounted_derived_sources=sorted(set(discounted_derived)),
            explanation=" ".join(explanation_parts),
        )

    if is_stale:
        explanation_parts.insert(
            0,
            f"STALE / UNCERTAIN: latest supporting observation is {age_hours:.1f}h old, exceeding "
            f"configured freshness threshold ({freshness_limit_h:.1f}h) for '{target.predicate}'.",
        )
        return ClaimEvaluationResult(
            status=VerificationStatus.UNCERTAIN,
            is_stale=True,
            independent_support_roots=independent_support_roots,
            independent_contradict_roots=[],
            contradicting_observation_ids=[],
            historical_prior_claim_ids=sorted(historical_transitions),
            discounted_derived_sources=sorted(set(discounted_derived)),
            explanation=" ".join(explanation_parts),
        )

    if ind_count >= 2:
        explanation_parts.insert(
            0,
            f"SUPPORTED: corroborated by {ind_count} independent root sources with no overlapping contradictions.",
        )
        return ClaimEvaluationResult(
            status=VerificationStatus.SUPPORTED,
            is_stale=False,
            independent_support_roots=independent_support_roots,
            independent_contradict_roots=[],
            contradicting_observation_ids=[],
            historical_prior_claim_ids=sorted(historical_transitions),
            discounted_derived_sources=sorted(set(discounted_derived)),
            explanation=" ".join(explanation_parts),
        )

    if ind_count == 1 and primary_origin_present:
        # Check if ALL observations on this claim came only from derived sources (no direct observation from root)
        direct_from_root = any(
            obs.source_id in independent_support_roots for obs in target.supporting_observations
        )
        if direct_from_root:
            explanation_parts.insert(
                0,
                "SUPPORTED (single primary origin): recorded directly by an institutional/sensor root "
                "source with zero conflicting claims, though awaiting independent secondary corroboration.",
            )
            return ClaimEvaluationResult(
                status=VerificationStatus.SUPPORTED,
                is_stale=False,
                independent_support_roots=independent_support_roots,
                independent_contradict_roots=[],
                contradicting_observation_ids=[],
                historical_prior_claim_ids=sorted(historical_transitions),
                discounted_derived_sources=sorted(set(discounted_derived)),
                explanation=" ".join(explanation_parts),
            )

        explanation_parts.insert(
            0,
            "UNCERTAIN (indirect derivation only): assertion rests solely on secondary/derived reporting "
            "without direct observation from the root source or independent corroboration.",
        )
        return ClaimEvaluationResult(
            status=VerificationStatus.UNCERTAIN,
            is_stale=False,
            independent_support_roots=independent_support_roots,
            independent_contradict_roots=[],
            contradicting_observation_ids=[],
            historical_prior_claim_ids=sorted(historical_transitions),
            discounted_derived_sources=sorted(set(discounted_derived)),
            explanation=" ".join(explanation_parts),
        )

    explanation_parts.insert(
        0,
        "UNREVIEWED: single non-institutional/public source without independent corroboration; "
        "queued for analyst verification.",
    )
    return ClaimEvaluationResult(
        status=VerificationStatus.UNREVIEWED,
        is_stale=False,
        independent_support_roots=independent_support_roots,
        independent_contradict_roots=[],
        contradicting_observation_ids=[],
        historical_prior_claim_ids=sorted(historical_transitions),
        discounted_derived_sources=sorted(set(discounted_derived)),
        explanation=" ".join(explanation_parts),
    )
