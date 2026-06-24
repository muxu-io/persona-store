import pytest

from persona_store.repository import (
    InMemoryPersonaRepository,
    PersonaRecord,
    RuntimeRecord,
    ScenarioRecord,
)


def _persona(pid, name, role, era, tags):
    return PersonaRecord(
        persona_id=pid,
        spec_version=1,
        definition={"identity": {"name": name, "role": role, "era": era}},
        tags=tags,
    )


@pytest.mark.asyncio
async def test_create_get_roundtrip():
    repo = InMemoryPersonaRepository()
    await repo.create_persona(_persona("ada", "Ada", "engineer", "1840s", ["historic"]))
    got = await repo.get_persona("ada")
    assert got is not None
    assert got.definition["identity"]["name"] == "Ada"


@pytest.mark.asyncio
async def test_list_filters_by_role_tag_era_and_query():
    repo = InMemoryPersonaRepository()
    await repo.create_persona(_persona("ada", "Ada", "engineer", "1840s", ["historic"]))
    await repo.create_persona(_persona("bo", "Bo", "poet", "1920s", ["fiction"]))
    by_role = await repo.list_personas(role="engineer")
    assert [p.persona_id for p in by_role] == ["ada"]
    by_tag = await repo.list_personas(tag="fiction")
    assert [p.persona_id for p in by_tag] == ["bo"]
    by_era = await repo.list_personas(era="1920s")
    assert [p.persona_id for p in by_era] == ["bo"]
    by_q = await repo.list_personas(q="ad")
    assert [p.persona_id for p in by_q] == ["ada"]


@pytest.mark.asyncio
async def test_list_paginates():
    repo = InMemoryPersonaRepository()
    for i in range(5):
        await repo.create_persona(_persona(f"p{i}", f"P{i}", "r", "e", []))
    page = await repo.list_personas(limit=2, offset=2, sort="persona_id")
    assert [p.persona_id for p in page] == ["p2", "p3"]


@pytest.mark.asyncio
async def test_delete_cascades_runtime_and_scenarios():
    repo = InMemoryPersonaRepository()
    await repo.create_persona(_persona("ada", "Ada", "r", "e", []))
    await repo.put_runtime(RuntimeRecord(persona_id="ada", session_count=3))
    await repo.put_scenario(ScenarioRecord("ada", "s1", "Scene", {"scene": "x"}))
    await repo.delete_persona("ada")
    assert await repo.get_persona("ada") is None
    assert await repo.get_runtime("ada") is None
    assert await repo.list_scenarios("ada") == []


@pytest.mark.asyncio
async def test_runtime_defaults_and_seeded_flag():
    repo = InMemoryPersonaRepository()
    await repo.create_persona(_persona("ada", "Ada", "r", "e", []))
    assert await repo.get_runtime("ada") is None
    await repo.put_runtime(RuntimeRecord(persona_id="ada"))
    await repo.set_memory_seeded("ada", True)
    rt = await repo.get_runtime("ada")
    assert rt is not None and rt.memory_seeded is True
