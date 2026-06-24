import os

import pytest

from persona_store.pg_repository import PostgresPersonaRepository
from persona_store.repository import PersonaRecord, RuntimeRecord

DSN = os.environ.get("PERSONA_STORE_TEST_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="set PERSONA_STORE_TEST_DSN to run pg integration")


@pytest.mark.asyncio
async def test_pg_crud_and_catalog_roundtrip():
    repo = await PostgresPersonaRepository.connect(DSN)
    try:
        await repo.delete_persona("ada-it")
        await repo.create_persona(
            PersonaRecord(
                persona_id="ada-it",
                spec_version=1,
                definition={"identity": {"name": "Ada", "role": "engineer", "era": "1840s"}},
                tags=["historic"],
            )
        )
        got = await repo.get_persona("ada-it")
        assert got is not None and got.role == "engineer"
        listed = await repo.list_personas(role="engineer")
        assert any(p.persona_id == "ada-it" for p in listed)

        await repo.put_runtime(RuntimeRecord(persona_id="ada-it", session_count=2))
        await repo.set_memory_seeded("ada-it", True)
        rt = await repo.get_runtime("ada-it")
        assert rt is not None and rt.memory_seeded and rt.session_count == 2

        await repo.delete_persona("ada-it")
        assert await repo.get_persona("ada-it") is None
        assert await repo.get_runtime("ada-it") is None  # cascade
    finally:
        await repo.close()
