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
async def test_list_summary_includes_age_and_portrait_flag(client):
    # Personas authored by the create-a-persona skill carry `occupation`, not
    # `role` — the summary must surface it so the gallery card isn't blank.
    definition = {
        "identity": {
            "name": "Laura Allen",
            "occupation": "nursing student",
            "era": "2026",
            "age": 21,
        }
    }
    await client.post("/personas", json={"persona_id": "laura", "definition": definition})

    # No portrait yet.
    item = (await client.get("/personas")).json()["items"][0]
    assert item["age"] == 21
    assert item["occupation"] == "nursing student"
    assert item["has_portrait"] is False

    # Pin the exact summary key set so a rename or drop fails here, at the
    # source, rather than surfacing as a silently-null field in a consumer.
    assert set(item) == {
        "persona_id",
        "name",
        "age",
        "role",
        "occupation",
        "era",
        "tags",
        "has_portrait",
        "updated_at",
    }

    # Upload a portrait; flag flips.
    await client.put(
        "/personas/laura/media/portrait",
        content=b"webpbytes",
        headers={"content-type": "application/octet-stream"},
    )
    item = (await client.get("/personas")).json()["items"][0]
    assert item["has_portrait"] is True


@pytest.mark.asyncio
async def test_seed_is_stored_and_returned(client):
    body = {
        "persona_id": "laura",
        "definition": {"identity": {"name": "Laura Allen"}},
        "seed": {"personality": "submissive", "age": 21},
    }
    await client.put("/personas/laura", json=body)
    got = (await client.get("/personas/laura")).json()
    assert got["seed"] == {"personality": "submissive", "age": 21}


@pytest.mark.asyncio
async def test_seed_defaults_to_null(client):
    await client.put(
        "/personas/plain", json={"persona_id": "plain", "definition": {"identity": {}}}
    )
    assert (await client.get("/personas/plain")).json()["seed"] is None


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200 and resp.json() == {"ok": True, "service": "persona-store"}
