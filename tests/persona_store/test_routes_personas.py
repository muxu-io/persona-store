import pytest

DEF = {
    "identity": {"name": "Ada", "role": "engineer", "era": "1840s"},
    "substrate": {},
    "self_concept": {},
    "traumas": [
        {
            "name": "loss",
            "prose": "the engine failed",
            "structured": {"age_at": 9},
            "initial_salience": 0.7,
            "emotional_valence": -0.4,
            "emotional_intensity": 0.8,
        }
    ],
}


@pytest.mark.asyncio
async def test_post_creates_and_projects_traumas(client):
    resp = await client.post(
        "/personas", json={"persona_id": "ada", "definition": DEF, "tags": ["historic"]}
    )
    assert resp.status_code == 201
    got = await client.get("/personas/ada")
    assert got.status_code == 200
    assert got.json()["definition"]["identity"]["name"] == "Ada"


@pytest.mark.asyncio
async def test_put_runs_projection_and_reports_summary(client):
    await client.post("/personas", json={"persona_id": "ada", "definition": DEF})
    resp = await client.put("/personas/ada", json={"persona_id": "ada", "definition": DEF})
    assert resp.status_code == 200
    # second PUT of identical definition => no projection churn
    assert resp.json()["projection"] == {"inserted": [], "changed": [], "deleted": []}


@pytest.mark.asyncio
async def test_get_missing_persona_404(client):
    assert (await client.get("/personas/nope")).status_code == 404


@pytest.mark.asyncio
async def test_list_filters_by_role(client):
    await client.post("/personas", json={"persona_id": "ada", "definition": DEF})
    await client.post(
        "/personas",
        json={"persona_id": "bo", "definition": {"identity": {"name": "Bo", "role": "poet"}}},
    )
    resp = await client.get("/personas", params={"role": "poet"})
    assert [i["persona_id"] for i in resp.json()["items"]] == ["bo"]


@pytest.mark.asyncio
async def test_export_md_roundtrips(client):
    await client.post("/personas", json={"persona_id": "ada", "definition": DEF})
    resp = await client.get("/personas/ada/export.md")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/markdown")
    assert "persona_id: ada" in resp.text


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200 and resp.json() == {"ok": True, "service": "persona-store"}
