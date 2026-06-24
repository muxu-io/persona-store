import pytest


@pytest.mark.asyncio
async def test_media_put_then_get(client):
    await client.post("/personas", json={"persona_id": "ada", "definition": {"identity": {}}})
    put = await client.put(
        "/personas/ada/media/voice-sample.wav",
        content=b"RIFFfake",
        headers={"content-type": "application/octet-stream"},
    )
    assert put.status_code == 204
    got = await client.get("/personas/ada/media/voice-sample.wav")
    assert got.status_code == 200 and got.content == b"RIFFfake"


@pytest.mark.asyncio
async def test_media_get_missing_404(client):
    assert (await client.get("/personas/ada/media/nope.png")).status_code == 404
