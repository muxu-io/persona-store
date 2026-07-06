"""Data-access boundary for persona_store. The Protocol is the seam the service
sits on; InMemoryPersonaRepository is the unit-test substrate (no Postgres).
asyncpg lives in pg_repository.py and must mirror this behavior exactly.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass
class PersonaRecord:
    persona_id: str
    spec_version: int
    definition: dict[str, Any]
    tags: list[str] = field(default_factory=list)
    seed: dict[str, Any] | None = None
    created: datetime | None = None
    updated_at: datetime | None = None

    @property
    def name(self) -> str | None:
        return (self.definition.get("identity") or {}).get("name")

    @property
    def role(self) -> str | None:
        return (self.definition.get("identity") or {}).get("role")

    @property
    def era(self) -> str | None:
        return (self.definition.get("identity") or {}).get("era")

    @property
    def age(self) -> int | None:
        value = (self.definition.get("identity") or {}).get("age")
        return value if isinstance(value, int) else None

    @property
    def occupation(self) -> str | None:
        return (self.definition.get("identity") or {}).get("occupation")


@dataclass
class RuntimeRecord:
    persona_id: str
    session_count: int = 0
    last_session_at: datetime | None = None
    last_sleep_pass_at: datetime | None = None
    memory_seeded: bool = False


@dataclass
class ScenarioRecord:
    persona_id: str
    scenario_id: str
    title: str
    body: dict[str, Any]


class PersonaNotFound(Exception):
    """Raised by upsert/runtime/scenario ops when the parent persona is absent."""


class PersonaRepository(Protocol):
    async def create_persona(self, rec: PersonaRecord) -> None: ...
    async def upsert_persona(self, rec: PersonaRecord) -> None: ...
    async def get_persona(self, persona_id: str) -> PersonaRecord | None: ...
    async def list_personas(
        self,
        *,
        role: str | None = None,
        tag: str | None = None,
        era: str | None = None,
        q: str | None = None,
        sort: str = "updated_at",
        limit: int = 50,
        offset: int = 0,
    ) -> list[PersonaRecord]: ...
    async def delete_persona(self, persona_id: str) -> None: ...
    async def get_runtime(self, persona_id: str) -> RuntimeRecord | None: ...
    async def put_runtime(self, rec: RuntimeRecord) -> None: ...
    async def set_memory_seeded(self, persona_id: str, value: bool) -> None: ...
    async def list_scenarios(self, persona_id: str) -> list[ScenarioRecord]: ...
    async def get_scenario(self, persona_id: str, scenario_id: str) -> ScenarioRecord | None: ...
    async def put_scenario(self, rec: ScenarioRecord) -> None: ...
    async def delete_scenario(self, persona_id: str, scenario_id: str) -> None: ...


class InMemoryPersonaRepository:
    """Reference implementation of PersonaRepository. Deep-copies on the boundary
    so callers can't mutate stored state by reference."""

    def __init__(self) -> None:
        self._personas: dict[str, PersonaRecord] = {}
        self._runtime: dict[str, RuntimeRecord] = {}
        self._scenarios: dict[tuple[str, str], ScenarioRecord] = {}

    async def create_persona(self, rec: PersonaRecord) -> None:
        self._personas[rec.persona_id] = copy.deepcopy(rec)

    async def upsert_persona(self, rec: PersonaRecord) -> None:
        self._personas[rec.persona_id] = copy.deepcopy(rec)

    async def get_persona(self, persona_id: str) -> PersonaRecord | None:
        rec = self._personas.get(persona_id)
        return copy.deepcopy(rec) if rec else None

    async def list_personas(
        self,
        *,
        role: str | None = None,
        tag: str | None = None,
        era: str | None = None,
        q: str | None = None,
        sort: str = "updated_at",
        limit: int = 50,
        offset: int = 0,
    ) -> list[PersonaRecord]:
        rows = list(self._personas.values())
        if role is not None:
            rows = [r for r in rows if r.role == role]
        if era is not None:
            rows = [r for r in rows if r.era == era]
        if tag is not None:
            rows = [r for r in rows if tag in r.tags]
        if q is not None:
            needle = q.lower()
            rows = [r for r in rows if needle in (r.name or "").lower() or needle in r.persona_id]
        key = (lambda r: r.persona_id) if sort == "persona_id" else _updated_key
        rows.sort(key=key)
        return [copy.deepcopy(r) for r in rows[offset : offset + limit]]

    async def delete_persona(self, persona_id: str) -> None:
        self._personas.pop(persona_id, None)
        self._runtime.pop(persona_id, None)
        self._scenarios = {k: v for k, v in self._scenarios.items() if k[0] != persona_id}

    async def get_runtime(self, persona_id: str) -> RuntimeRecord | None:
        rec = self._runtime.get(persona_id)
        return copy.deepcopy(rec) if rec else None

    async def put_runtime(self, rec: RuntimeRecord) -> None:
        if rec.persona_id not in self._personas:
            raise PersonaNotFound(rec.persona_id)
        self._runtime[rec.persona_id] = copy.deepcopy(rec)

    async def set_memory_seeded(self, persona_id: str, value: bool) -> None:
        rec = self._runtime.get(persona_id) or RuntimeRecord(persona_id=persona_id)
        rec.memory_seeded = value
        self._runtime[persona_id] = rec

    async def list_scenarios(self, persona_id: str) -> list[ScenarioRecord]:
        return [copy.deepcopy(v) for k, v in self._scenarios.items() if k[0] == persona_id]

    async def get_scenario(self, persona_id: str, scenario_id: str) -> ScenarioRecord | None:
        rec = self._scenarios.get((persona_id, scenario_id))
        return copy.deepcopy(rec) if rec else None

    async def put_scenario(self, rec: ScenarioRecord) -> None:
        if rec.persona_id not in self._personas:
            raise PersonaNotFound(rec.persona_id)
        self._scenarios[(rec.persona_id, rec.scenario_id)] = copy.deepcopy(rec)

    async def delete_scenario(self, persona_id: str, scenario_id: str) -> None:
        self._scenarios.pop((persona_id, scenario_id), None)


def _updated_key(r: PersonaRecord) -> tuple[int, str]:
    # None-safe: undated rows sort before dated ones, then by id for stability.
    return (0, r.persona_id) if r.updated_at is None else (1, r.updated_at.isoformat())
