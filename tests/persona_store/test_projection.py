from persona_core.qdrant_store import QdrantStore
from persona_core.records import RecordType
from persona_core.schema import Persona, SeededTrauma

from persona_store.projection import project_traumas


class _FakeEmbedder:
    def embed(self, text: str) -> list[float]:
        # deterministic non-zero vector keyed by text length
        return [float((len(text) % 7) + 1)] * 768


def _persona(traumas):
    return Persona(
        persona_id="ada",
        spec_version=1,
        identity={"name": "Ada"},
        substrate={},
        self_concept={},
        traumas=traumas,
    )


def _trauma(name, prose, salience=0.5):
    return SeededTrauma(
        name=name,
        prose=prose,
        structured={"age_at": 9},
        initial_salience=salience,
        emotional_valence=-0.4,
        emotional_intensity=0.8,
    )


def _store():
    s = QdrantStore.in_memory(collection="ada", vector_size=768, persona_id="ada")
    s.ensure_collection()
    return s


def _seeded_names(store):
    return {r.content.get("name") for r in store.list_by_type(RecordType.SEEDED_NARRATIVE)}


def test_projection_inserts_all_new_traumas():
    store = _store()
    summary = project_traumas(
        _persona([_trauma("loss", "a"), _trauma("fall", "b")]), store, _FakeEmbedder()
    )
    assert sorted(summary.inserted) == ["fall", "loss"]
    assert _seeded_names(store) == {"loss", "fall"}


def test_projection_is_idempotent_on_unchanged_definition():
    store = _store()
    persona = _persona([_trauma("loss", "a")])
    project_traumas(persona, store, _FakeEmbedder())
    summary = project_traumas(persona, store, _FakeEmbedder())
    assert summary.inserted == [] and summary.changed == [] and summary.deleted == []
    assert _seeded_names(store) == {"loss"}


def test_projection_reembeds_changed_prose():
    store = _store()
    project_traumas(_persona([_trauma("loss", "a")]), store, _FakeEmbedder())
    summary = project_traumas(_persona([_trauma("loss", "DIFFERENT")]), store, _FakeEmbedder())
    assert summary.changed == ["loss"]
    records = store.list_by_type(RecordType.SEEDED_NARRATIVE)
    assert len(records) == 1 and records[0].content["event"] == "DIFFERENT"


def test_projection_deletes_orphans_not_in_definition():
    store = _store()
    project_traumas(_persona([_trauma("loss", "a"), _trauma("fall", "b")]), store, _FakeEmbedder())
    summary = project_traumas(_persona([_trauma("loss", "a")]), store, _FakeEmbedder())
    assert summary.deleted == ["fall"]
    assert _seeded_names(store) == {"loss"}
