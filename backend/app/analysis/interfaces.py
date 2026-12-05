"""Future integration boundaries for optional local AI / temporal knowledge graph extensions (Section 17).

Core Prototype 001 analysis operates 100% deterministically without requiring any LLM.
Future local models must implement `EvidenceLinkedSynthesisProvider`, citing explicit
`claim_id` and `observation_id` anchors for every generated statement.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CitedStatement:
    statement: str
    claim_ids: list[str]
    observation_ids: list[str]
    verification_warning: str | None = None


class EvidenceLinkedSynthesisProvider(Protocol):
    """Protocol for future local AI synthesis constrained strictly to verified provenance."""

    def synthesise_entity_brief(self, entity_id: str) -> list[CitedStatement]: ...
