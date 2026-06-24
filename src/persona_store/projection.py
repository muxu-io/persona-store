"""Trauma -> Qdrant projection. The definition's traumas are the single source of
truth; SEEDED_NARRATIVE records are a one-way projection recomputed on save:
insert new, re-embed changed, delete orphans. Self-contained port of the runtime
reconciler — imports persona_core only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from persona_core.qdrant_store import QdrantStore
from persona_core.records import EpisodicRecord, RecordType
from persona_core.schema import Persona, SeededTrauma


class _Embedder(Protocol):
    def embed(self, text: str) -> list[float]: ...


@dataclass
class ProjectionSummary:
    inserted: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)


def _trauma_to_record(t: SeededTrauma) -> EpisodicRecord:
    return EpisodicRecord(
        type=RecordType.SEEDED_NARRATIVE,
        session_id=None,
        content={"event": t.prose, "name": t.name, **t.structured},
        initial_salience=t.initial_salience,
        emotional_valence=t.emotional_valence,
        emotional_intensity=t.emotional_intensity,
        consolidated=True,  # seeded narratives are consolidated by authorship
    )


def _drifted(record: EpisodicRecord, trauma: SeededTrauma) -> bool:
    if record.content.get("event") != trauma.prose:
        return True
    for k, v in trauma.structured.items():
        if record.content.get(k) != v:
            return True
    if record.initial_salience != trauma.initial_salience:
        return True
    if record.emotional_valence != trauma.emotional_valence:
        return True
    if record.emotional_intensity != trauma.emotional_intensity:
        return True
    return False


def project_traumas(persona: Persona, store: QdrantStore, embedder: _Embedder) -> ProjectionSummary:
    """Recompute the SEEDED_NARRATIVE projection for `persona` in `store`.

    Orphans (seeded records whose trauma was removed from the definition) are
    deleted — the definition is authoritative, so the projection is exact.
    """
    summary = ProjectionSummary()
    file_by_name: dict[str, SeededTrauma] = {t.name: t for t in persona.traumas}
    existing = store.list_by_type(RecordType.SEEDED_NARRATIVE)
    existing_by_name: dict[str, EpisodicRecord] = {
        r.content.get("name", ""): r for r in existing if r.content.get("name")
    }

    for name, trauma in file_by_name.items():
        current = existing_by_name.get(name)
        if current is None:
            rec = _trauma_to_record(trauma)
            rec.embedding = embedder.embed(rec.content["event"])
            store.write(rec)
            summary.inserted.append(name)
        elif _drifted(current, trauma):
            rec = _trauma_to_record(trauma)
            rec.embedding = embedder.embed(rec.content["event"])
            store.write(rec)
            store.delete_by_id(current.id)
            summary.changed.append(name)

    for name, record in existing_by_name.items():
        if name not in file_by_name:
            store.delete_by_id(record.id)
            summary.deleted.append(name)

    return summary
