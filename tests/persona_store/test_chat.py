from persona_core.qdrant_store import QdrantStore
from persona_core.serialization import definition_to_persona

from persona_store.chat import (
    ChatMessage,
    build_working_memory,
    episode_id,
    persist_turn,
    prepare_turn,
    split_transcript,
    web_session_id,
)


def _m(role, content):
    return ChatMessage(role=role, content=content)


def test_split_transcript_takes_last_user_and_prior_pairs():
    msgs = [
        _m("system", "ignored"),
        _m("user", "u1"),
        _m("assistant", "a1"),
        _m("user", "u2"),
        _m("assistant", "a2"),
        _m("user", "u3"),
    ]
    latest, exchanges = split_transcript(msgs)
    assert latest == "u3"
    assert exchanges == [("u1", "a1"), ("u2", "a2")]


def test_split_transcript_requires_a_user_message():
    import pytest

    with pytest.raises(ValueError):
        split_transcript([_m("system", "only system")])


def test_build_working_memory_keeps_last_n_pairs():
    exchanges = [(f"u{i}", f"a{i}") for i in range(12)]
    recs = build_working_memory(exchanges, session_id="web:p", size=8)
    assert len(recs) == 8
    assert recs[0].content == {"user": "u4", "assistant": "a4"}
    assert recs[-1].content == {"user": "u11", "assistant": "a11"}


def test_episode_id_is_deterministic_per_persona_and_last_user():
    a = episode_id("alice", "hello there")
    b = episode_id("alice", "hello there")
    c = episode_id("alice", "different")
    d = episode_id("bob", "hello there")
    assert a == b
    assert a != c
    assert a != d


def test_web_session_id_is_stable_per_persona():
    assert web_session_id("alice") == "web:alice"


class _Emb:
    def embed(self, text: str) -> list[float]:
        return [float((len(text) % 7) + 1)] * 768


def _persona():
    definition = {
        "identity": {"name": "Alice", "role": "gardener"},
        "substrate": {},
        "self_concept": {},
        "traumas": [],
    }
    return definition_to_persona("alice", 1, definition)


def _store():
    s = QdrantStore.in_memory(collection="persona_memory", vector_size=768, persona_id="alice")
    s.ensure_collection()
    return s


def test_prepare_turn_builds_persona_grounded_prompt():
    persona, store, emb = _persona(), _store(), _Emb()
    msgs = [ChatMessage("user", "hi there")]
    prepared = prepare_turn(
        persona=persona,
        store=store,
        embedder=emb,
        messages=msgs,
        session_id="web:alice",
    )
    assert prepared.latest_user == "hi there"
    assert "[SYSTEM]" in prepared.prompt
    assert "Alice" in prepared.prompt
    assert prepared.prompt.rstrip().endswith("[YOU]")


def test_persist_then_regenerate_does_not_double_write():
    store, emb = _store(), _Emb()
    persist_turn(
        store=store,
        embedder=emb,
        persona_id="alice",
        session_id="web:alice",
        user_message="hi",
        assistant_message="hello",
    )
    assert store.count() == 1
    persist_turn(
        store=store,
        embedder=emb,
        persona_id="alice",
        session_id="web:alice",
        user_message="hi",
        assistant_message="hello again",
    )
    assert store.count() == 1
    persist_turn(
        store=store,
        embedder=emb,
        persona_id="alice",
        session_id="web:alice",
        user_message="bye",
        assistant_message="later",
    )
    assert store.count() == 2
