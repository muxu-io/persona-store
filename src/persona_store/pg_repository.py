"""asyncpg-backed PersonaRepository. Mirrors InMemoryPersonaRepository's behavior
in SQL. definition/body are stored as jsonb (passed as JSON text, cast in-query).
"""

from __future__ import annotations

import json
from importlib import resources
from typing import Any

import asyncpg

from persona_store.repository import (
    PersonaNotFound,
    PersonaRecord,
    RuntimeRecord,
    ScenarioRecord,
)


def _load_schema_sql() -> str:
    return resources.files("persona_store").joinpath("schema.sql").read_text(encoding="utf-8")


class PostgresPersonaRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    @classmethod
    async def connect(
        cls, dsn: str, *, min_size: int = 1, max_size: int = 10
    ) -> PostgresPersonaRepository:
        pool = await asyncpg.create_pool(dsn, min_size=min_size, max_size=max_size)
        repo = cls(pool)
        await repo.init_schema()
        return repo

    async def init_schema(self) -> None:
        async with self._pool.acquire() as con:
            await con.execute(_load_schema_sql())

    async def close(self) -> None:
        await self._pool.close()

    async def create_persona(self, rec: PersonaRecord) -> None:
        async with self._pool.acquire() as con:
            await con.execute(
                "INSERT INTO persona (persona_id, spec_version, definition, tags, seed) "
                "VALUES ($1, $2, $3::jsonb, $4, $5::jsonb)",
                rec.persona_id,
                rec.spec_version,
                json.dumps(rec.definition),
                rec.tags,
                json.dumps(rec.seed) if rec.seed is not None else None,
            )

    async def upsert_persona(self, rec: PersonaRecord) -> None:
        async with self._pool.acquire() as con:
            await con.execute(
                "INSERT INTO persona (persona_id, spec_version, definition, tags, seed) "
                "VALUES ($1, $2, $3::jsonb, $4, $5::jsonb) "
                "ON CONFLICT (persona_id) DO UPDATE SET "
                "spec_version = EXCLUDED.spec_version, definition = EXCLUDED.definition, "
                "tags = EXCLUDED.tags, seed = EXCLUDED.seed, updated_at = now()",
                rec.persona_id,
                rec.spec_version,
                json.dumps(rec.definition),
                rec.tags,
                json.dumps(rec.seed) if rec.seed is not None else None,
            )

    async def get_persona(self, persona_id: str) -> PersonaRecord | None:
        async with self._pool.acquire() as con:
            row = await con.fetchrow(
                "SELECT persona_id, spec_version, definition, tags, seed, created, updated_at "
                "FROM persona WHERE persona_id = $1",
                persona_id,
            )
        return _persona_from_row(row) if row else None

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
        clauses: list[str] = []
        params: list[Any] = []

        def _p(value: Any) -> str:
            params.append(value)
            return f"${len(params)}"

        if role is not None:
            clauses.append(f"role = {_p(role)}")
        if era is not None:
            clauses.append(f"era = {_p(era)}")
        if tag is not None:
            clauses.append(f"{_p(tag)} = ANY(tags)")
        if q is not None:
            clauses.append(f"(name ILIKE {_p(f'%{q}%')} OR persona_id ILIKE {_p(f'%{q}%')})")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        order = "persona_id" if sort == "persona_id" else "updated_at"
        sql = (
            "SELECT persona_id, spec_version, definition, tags, seed, created, updated_at "  # nosec B608
            f"FROM persona {where} ORDER BY {order} LIMIT {_p(limit)} OFFSET {_p(offset)}"
        )
        async with self._pool.acquire() as con:
            rows = await con.fetch(sql, *params)
        return [_persona_from_row(r) for r in rows]

    async def delete_persona(self, persona_id: str) -> None:
        async with self._pool.acquire() as con:
            await con.execute("DELETE FROM persona WHERE persona_id = $1", persona_id)

    async def get_runtime(self, persona_id: str) -> RuntimeRecord | None:
        async with self._pool.acquire() as con:
            row = await con.fetchrow(
                "SELECT persona_id, session_count, last_session_at, last_sleep_pass_at, "
                "memory_seeded FROM persona_runtime WHERE persona_id = $1",
                persona_id,
            )
        if not row:
            return None
        return RuntimeRecord(
            persona_id=row["persona_id"],
            session_count=row["session_count"],
            last_session_at=row["last_session_at"],
            last_sleep_pass_at=row["last_sleep_pass_at"],
            memory_seeded=row["memory_seeded"],
        )

    async def put_runtime(self, rec: RuntimeRecord) -> None:
        async with self._pool.acquire() as con:
            try:
                await con.execute(
                    "INSERT INTO persona_runtime (persona_id, session_count, last_session_at, "
                    "last_sleep_pass_at, memory_seeded) VALUES ($1, $2, $3, $4, $5) "
                    "ON CONFLICT (persona_id) DO UPDATE SET "
                    "session_count = EXCLUDED.session_count, "
                    "last_session_at = EXCLUDED.last_session_at, "
                    "last_sleep_pass_at = EXCLUDED.last_sleep_pass_at, "
                    "memory_seeded = EXCLUDED.memory_seeded",
                    rec.persona_id,
                    rec.session_count,
                    rec.last_session_at,
                    rec.last_sleep_pass_at,
                    rec.memory_seeded,
                )
            except asyncpg.ForeignKeyViolationError as exc:
                raise PersonaNotFound(rec.persona_id) from exc

    async def set_memory_seeded(self, persona_id: str, value: bool) -> None:
        async with self._pool.acquire() as con:
            await con.execute(
                "INSERT INTO persona_runtime (persona_id, memory_seeded) VALUES ($1, $2) "
                "ON CONFLICT (persona_id) DO UPDATE SET memory_seeded = EXCLUDED.memory_seeded",
                persona_id,
                value,
            )

    async def list_scenarios(self, persona_id: str) -> list[ScenarioRecord]:
        async with self._pool.acquire() as con:
            rows = await con.fetch(
                "SELECT persona_id, scenario_id, title, body FROM persona_scenario "
                "WHERE persona_id = $1 ORDER BY scenario_id",
                persona_id,
            )
        return [_scenario_from_row(r) for r in rows]

    async def get_scenario(self, persona_id: str, scenario_id: str) -> ScenarioRecord | None:
        async with self._pool.acquire() as con:
            row = await con.fetchrow(
                "SELECT persona_id, scenario_id, title, body FROM persona_scenario "
                "WHERE persona_id = $1 AND scenario_id = $2",
                persona_id,
                scenario_id,
            )
        return _scenario_from_row(row) if row else None

    async def put_scenario(self, rec: ScenarioRecord) -> None:
        async with self._pool.acquire() as con:
            try:
                await con.execute(
                    "INSERT INTO persona_scenario (persona_id, scenario_id, title, body) "
                    "VALUES ($1, $2, $3, $4::jsonb) "
                    "ON CONFLICT (persona_id, scenario_id) DO UPDATE SET "
                    "title = EXCLUDED.title, body = EXCLUDED.body",
                    rec.persona_id,
                    rec.scenario_id,
                    rec.title,
                    json.dumps(rec.body),
                )
            except asyncpg.ForeignKeyViolationError as exc:
                raise PersonaNotFound(rec.persona_id) from exc

    async def delete_scenario(self, persona_id: str, scenario_id: str) -> None:
        async with self._pool.acquire() as con:
            await con.execute(
                "DELETE FROM persona_scenario WHERE persona_id = $1 AND scenario_id = $2",
                persona_id,
                scenario_id,
            )


def _persona_from_row(row: asyncpg.Record) -> PersonaRecord:
    return PersonaRecord(
        persona_id=row["persona_id"],
        spec_version=row["spec_version"],
        definition=json.loads(row["definition"]),
        tags=list(row["tags"]),
        seed=json.loads(row["seed"]) if row["seed"] is not None else None,
        created=row["created"],
        updated_at=row["updated_at"],
    )


def _scenario_from_row(row: asyncpg.Record) -> ScenarioRecord:
    return ScenarioRecord(
        persona_id=row["persona_id"],
        scenario_id=row["scenario_id"],
        title=row["title"],
        body=json.loads(row["body"]),
    )
