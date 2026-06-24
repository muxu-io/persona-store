import pytest


@pytest.mark.asyncio
async def test_runtime_put_then_get(client):
    await client.post("/personas", json={"persona_id": "ada", "definition": {"identity": {}}})
    put = await client.put(
        "/personas/ada/runtime", json={"session_count": 4, "memory_seeded": True}
    )
    assert put.status_code == 204
    got = await client.get("/personas/ada/runtime")
    assert got.status_code == 200 and got.json()["session_count"] == 4


@pytest.mark.asyncio
async def test_runtime_put_unknown_persona_404(client):
    resp = await client.put("/personas/ghost/runtime", json={"session_count": 1})
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_runtime_get_missing_404(client):
    # A persona that was never created has no runtime row.
    assert (await client.get("/personas/ghost/runtime")).status_code == 404


@pytest.mark.asyncio
async def test_runtime_row_exists_after_create(client):
    # Creating a persona runs the projection, which flips memory_seeded=true and
    # thereby materializes the runtime row (session_count defaults to 0).
    await client.post("/personas", json={"persona_id": "ada", "definition": {"identity": {}}})
    got = await client.get("/personas/ada/runtime")
    assert got.status_code == 200
    assert got.json() == {
        "session_count": 0,
        "last_session_at": None,
        "last_sleep_pass_at": None,
        "memory_seeded": True,
    }
