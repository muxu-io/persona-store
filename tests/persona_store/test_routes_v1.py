import pytest

_DEF = {
    "identity": {"name": "Alice", "role": "gardener"},
    "substrate": {},
    "self_concept": {},
    "traumas": [],
}


async def _create(client, persona_id="alice"):
    body = {"persona_id": persona_id, "spec_version": 1, "definition": _DEF}
    r = await client.post("/personas", json=body)
    assert r.status_code == 201


@pytest.mark.asyncio
async def test_models_lists_personas_as_openai_models(client):
    await _create(client)
    r = await client.get("/v1/models")
    assert r.status_code == 200
    body = r.json()
    assert body["object"] == "list"
    ids = [m["id"] for m in body["data"]]
    assert "alice" in ids
    assert all(m["object"] == "model" for m in body["data"])


@pytest.mark.asyncio
async def test_chat_completion_unknown_model_is_404(client):
    payload = {"model": "nobody", "messages": [{"role": "user", "content": "hi"}]}
    r = await client.post("/v1/chat/completions", json=payload)
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "model_not_found"


@pytest.mark.asyncio
async def test_chat_completion_returns_reply_and_persists_once(client, app):
    await _create(client)
    payload = {"model": "alice", "messages": [{"role": "user", "content": "hello"}]}
    r = await client.post("/v1/chat/completions", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["object"] == "chat.completion"
    assert body["choices"][0]["message"]["content"] == "hello from the persona"
    assert "[SYSTEM]" in app.state.test_gen.prompts[-1]
    assert "Alice" in app.state.test_gen.prompts[-1]
    assert app.state.test_stores["alice"].count() == 1


@pytest.mark.asyncio
async def test_regenerate_does_not_add_a_second_episode(client, app):
    await _create(client)
    payload = {"model": "alice", "messages": [{"role": "user", "content": "hello"}]}
    await client.post("/v1/chat/completions", json=payload)
    await client.post("/v1/chat/completions", json=payload)
    assert app.state.test_stores["alice"].count() == 1


@pytest.mark.asyncio
async def test_streaming_chat_completion(client, app):
    await _create(client)
    payload = {"model": "alice", "messages": [{"role": "user", "content": "hello"}], "stream": True}
    async with client.stream("POST", "/v1/chat/completions", json=payload) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        raw = "".join([chunk async for chunk in resp.aiter_text()])
    assert "chat.completion.chunk" in raw
    assert '"content": "hello "' in raw or '"content":"hello "' in raw
    assert "data: [DONE]" in raw
    assert app.state.test_stores["alice"].count() == 1
