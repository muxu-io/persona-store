import pytest


@pytest.mark.asyncio
async def test_scenario_put_list_get_delete(client):
    await client.post("/personas", json={"persona_id": "ada", "definition": {"identity": {}}})
    put = await client.put(
        "/personas/ada/scenarios/lab",
        json={"title": "In the lab", "body": {"scene": "a workbench", "interlocutor": None}},
    )
    assert put.status_code == 204
    listed = await client.get("/personas/ada/scenarios")
    assert listed.json()["items"] == [{"scenario_id": "lab", "title": "In the lab"}]
    got = await client.get("/personas/ada/scenarios/lab")
    assert got.json()["body"]["scene"] == "a workbench"
    assert (await client.delete("/personas/ada/scenarios/lab")).status_code == 204
    assert (await client.get("/personas/ada/scenarios/lab")).status_code == 404


@pytest.mark.asyncio
async def test_scenario_put_unknown_persona_404(client):
    resp = await client.put("/personas/ghost/scenarios/x", json={"title": "t", "body": {}})
    assert resp.status_code == 404
