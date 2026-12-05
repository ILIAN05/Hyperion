"""Deterministic entity matching with explicit flagging of ambiguous candidates (Layer C).

Never auto-merges ambiguous matches: if an incoming reference lacks a unique canonical ID or
alias and matches multiple spatial or lexical candidates, it returns `AMBIGUOUS` so the
record is routed to human review.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from backend.app.geospatial.validators import haversine_distance_m
from backend.app.normalisation.normaliser import NormalisationError, canonicalise_slug


@dataclass(frozen=True)
class ExistingEntityDescriptor:
    id: str
    canonical_key: str
    name: str
    entity_type: str
    aliases: list[str]
    centroid_lat: float | None
    centroid_lon: float | None


@dataclass(frozen=True)
class EntityMatchDecision:
    outcome: Literal["MATCHED", "AMBIGUOUS", "UNMATCHED"]
    matched_entity_id: str | None
    candidate_entity_ids: list[str]
    reason: str


STOPWORDS = {"the", "de", "het", "van", "aan", "bridge", "brug", "road", "station", "crossing", "st", "saint", "sint"}


def _meaningful_tokens(label: str) -> set[str]:
    try:
        slug = canonicalise_slug(label)
    except NormalisationError:
        return set()
    return {tok for tok in slug.split("-") if len(tok) >= 3 and tok not in STOPWORDS}


def match_entity_deterministically(
    entity_ref: str,
    existing_entities: list[ExistingEntityDescriptor],
    entity_type_hint: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    spatial_ambiguity_radius_m: float = 450.0,
) -> EntityMatchDecision:
    """Resolve an incoming entity reference deterministically against known entities."""
    ref_clean = entity_ref.strip()
    if not ref_clean:
        return EntityMatchDecision(
            outcome="UNMATCHED",
            matched_entity_id=None,
            candidate_entity_ids=[],
            reason="Empty entity reference.",
        )

    # 1. Exact primary ID match
    for ent in existing_entities:
        if ent.id.lower() == ref_clean.lower():
            return EntityMatchDecision(
                outcome="MATCHED",
                matched_entity_id=ent.id,
                candidate_entity_ids=[ent.id],
                reason=f"Exact entity ID match ({ent.id}).",
            )

    try:
        ref_slug = canonicalise_slug(ref_clean)
    except NormalisationError:
        return EntityMatchDecision(
            outcome="UNMATCHED",
            matched_entity_id=None,
            candidate_entity_ids=[],
            reason=f"Reference {ref_clean!r} cannot be normalised to a canonical key.",
        )

    # 2. Exact canonical key match
    for ent in existing_entities:
        if ent.canonical_key == ref_slug:
            return EntityMatchDecision(
                outcome="MATCHED",
                matched_entity_id=ent.id,
                candidate_entity_ids=[ent.id],
                reason=f"Exact canonical key match ({ent.canonical_key} -> {ent.id}).",
            )

    # 3. Exact alias match (must be unique across entities; if shared by >=2 entities -> AMBIGUOUS)
    alias_hits: list[ExistingEntityDescriptor] = []
    for ent in existing_entities:
        alias_slugs = set()
        for alias in ent.aliases:
            try:
                alias_slugs.add(canonicalise_slug(alias))
            except NormalisationError:
                continue
        if ref_slug in alias_slugs:
            alias_hits.append(ent)

    if len(alias_hits) == 1:
        hit = alias_hits[0]
        return EntityMatchDecision(
            outcome="MATCHED",
            matched_entity_id=hit.id,
            candidate_entity_ids=[hit.id],
            reason=f"Unique registered alias match ({ref_clean!r} -> {hit.id}).",
        )
    if len(alias_hits) > 1:
        ids = sorted(e.id for e in alias_hits)
        return EntityMatchDecision(
            outcome="AMBIGUOUS",
            matched_entity_id=None,
            candidate_entity_ids=ids,
            reason=(
                f"Alias {ref_clean!r} matches multiple registered entities ({', '.join(ids)}); "
                "automatic merge refused."
            ),
        )

    # 4. Check fuzzy lexical token overlap + spatial proximity candidates (never auto-merged!)
    ref_tokens = _meaningful_tokens(ref_clean)
    candidates: dict[str, str] = {}

    for ent in existing_entities:
        if entity_type_hint and ent.entity_type != entity_type_hint:
            continue

        ent_tokens = _meaningful_tokens(ent.name)
        for alias in ent.aliases:
            ent_tokens |= _meaningful_tokens(alias)

        shared_tokens = ref_tokens & ent_tokens
        near_distance: float | None = None
        if (
            latitude is not None
            and longitude is not None
            and ent.centroid_lat is not None
            and ent.centroid_lon is not None
        ):
            dist = haversine_distance_m(latitude, longitude, ent.centroid_lat, ent.centroid_lon)
            if dist <= spatial_ambiguity_radius_m:
                near_distance = round(dist, 1)

        if shared_tokens or near_distance is not None:
            parts: list[str] = []
            if shared_tokens:
                parts.append(f"shared tokens {sorted(shared_tokens)}")
            if near_distance is not None:
                parts.append(f"within {near_distance}m")
            candidates[ent.id] = f"{ent.id} ({'; '.join(parts)})"

    if candidates:
        sorted_ids = sorted(candidates.keys())
        details = ", ".join(candidates[cid] for cid in sorted_ids)
        return EntityMatchDecision(
            outcome="AMBIGUOUS",
            matched_entity_id=None,
            candidate_entity_ids=sorted_ids,
            reason=(
                f"Ambiguous entity reference {ref_clean!r} lacks exact ID/alias match and partially "
                f"aligns with candidate(s): {details}. Flagged for human review."
            ),
        )

    return EntityMatchDecision(
        outcome="UNMATCHED",
        matched_entity_id=None,
        candidate_entity_ids=[],
        reason=f"No deterministic or proximity match found for {ref_clean!r}.",
    )
