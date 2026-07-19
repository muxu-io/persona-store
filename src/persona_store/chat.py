"""Stateless per-turn chat orchestration for the OpenAI-compatible /v1 surface.

open-webui speaks the stateless OpenAI protocol: it owns the transcript and
replays the whole conversation every turn. The persona brain (persona_core)
instead wants one user message plus a working-memory list of prior exchanges.
This module bridges the two while keeping the assembled context identical to the
`persona` CLI's, and adapts memory writes to the replay transport.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from persona_core.context import assemble_context
from persona_core.fatigue import FatigueThresholds, derive_fatigue_level
from persona_core.records import EpisodicRecord, RecordType
from persona_core.retrieval import RetrievalConfig, retrieve_relevant
from persona_core.schema import Persona
from persona_core.scoring import ScoreWeights
from persona_core.triggering import TriggerConfig, select_triggered

WORKING_MEMORY_SIZE = 8
_TURN_SALIENCE = 0.4  # matches the CLI's per-turn default

# Fixed namespace so a repeated last-user message maps to the same Qdrant point
# id — a regenerate overwrites (upsert) instead of appending a duplicate episode.
_EPISODE_NS = uuid.UUID("6f9d8c1e-1b2a-4c3d-8e4f-000000000001")


@dataclass
class ChatMessage:
    role: str
    content: str


def web_session_id(persona_id: str) -> str:
    # Memory is per-persona, not per-conversation; a stable per-persona session
    # lets adjacent-turn stitching work across a persona's web history.
    return f"web:{persona_id}"


def episode_id(persona_id: str, last_user_message: str) -> str:
    return str(uuid.uuid5(_EPISODE_NS, f"{persona_id}\n{last_user_message}"))


def split_transcript(messages: list[ChatMessage]) -> tuple[str, list[tuple[str, str]]]:
    """(latest_user_message, prior_exchanges). System messages are ignored —
    persona-store owns the system prompt. Raises ValueError if there is no user
    message."""
    user_indices = [i for i, m in enumerate(messages) if m.role == "user"]
    if not user_indices:
        raise ValueError("no user message in transcript")
    last_user_idx = user_indices[-1]
    latest = messages[last_user_idx].content
    exchanges: list[tuple[str, str]] = []
    pending_user: str | None = None
    for m in messages[:last_user_idx]:
        if m.role == "user":
            pending_user = m.content
        elif m.role == "assistant" and pending_user is not None:
            exchanges.append((pending_user, m.content))
            pending_user = None
    return latest, exchanges


def build_working_memory(
    exchanges: list[tuple[str, str]],
    session_id: str,
    size: int = WORKING_MEMORY_SIZE,
) -> list[EpisodicRecord]:
    """Ephemeral turn-pair records for context assembly only (never persisted)."""
    recs = [
        EpisodicRecord(
            type=RecordType.TURN_PAIR,
            session_id=session_id,
            content={"user": u, "assistant": a},
            initial_salience=_TURN_SALIENCE,
        )
        for u, a in exchanges
    ]
    return recs[-size:]


@dataclass
class PreparedTurn:
    prompt: str
    latest_user: str


def _assemble(persona, user_message, triggered, working, retrieved, fatigue):
    return assemble_context(
        persona=persona,
        user_message=user_message,
        triggered_dims=triggered,
        working_memory=working,
        retrieved=retrieved,
        fatigue_level=fatigue,
        addendum_enabled=False,  # matches CLI default (fatigue addendum off)
        scenario=None,  # default runtime only this cut
    )


def prepare_turn(
    *,
    persona: Persona,
    store,
    embedder,
    messages: list[ChatMessage],
    session_id: str,
) -> PreparedTurn:
    """Mirror the CLI per-turn block (retrieve -> trigger -> fatigue -> assemble),
    reconstructing working memory from the replayed transcript. The transcript is
    bounded by the same working-memory cap the CLI uses (build_working_memory);
    context-window sizing is left to the generation component, not forced here."""
    latest, exchanges = split_transcript(messages)

    query_vec = embedder.embed(latest)
    retrieved = retrieve_relevant(
        store=store,
        query_vector=query_vec,
        config=RetrievalConfig(weights=ScoreWeights()),
        now=datetime.now(tz=UTC),
    )
    triggered = select_triggered(
        persona=persona, user_message=latest, embedder=embedder, config=TriggerConfig()
    )
    fatigue = derive_fatigue_level(store.count_unconsolidated(), FatigueThresholds())

    working = build_working_memory(exchanges, session_id)
    ctx = _assemble(persona, latest, triggered, working, retrieved, fatigue)
    return PreparedTurn(prompt=ctx.text, latest_user=latest)


def persist_turn(
    *,
    store,
    embedder,
    persona_id: str,
    session_id: str,
    user_message: str,
    assistant_message: str,
) -> None:
    """Persist only the latest exchange, keyed on the last user message so a
    regenerate overwrites instead of appending."""
    record = EpisodicRecord(
        type=RecordType.TURN_PAIR,
        session_id=session_id,
        content={"user": user_message, "assistant": assistant_message},
        initial_salience=_TURN_SALIENCE,
        id=episode_id(persona_id, user_message),
    )
    record.embedding = embedder.embed(f"{user_message}\n{assistant_message}")
    store.write(record)
