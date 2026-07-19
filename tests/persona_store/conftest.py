import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from persona_core.qdrant_store import QdrantStore

from persona_store.app import build_app
from persona_store.media import FilesystemMediaStore
from persona_store.repository import InMemoryPersonaRepository


class _FakeEmbedder:
    def embed(self, text: str) -> list[float]:
        return [float((len(text) % 7) + 1)] * 768


class _FakeGen:
    """Records the prompt it was asked to generate so tests can assert on the
    assembled context; returns a fixed reply for sync and streaming paths."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "hello from the persona"

    async def generate_stream(self, prompt: str):
        self.prompts.append(prompt)
        for tok in ["hello ", "from ", "the persona"]:
            yield tok


@pytest.fixture
def app(tmp_path):
    repo = InMemoryPersonaRepository()
    stores: dict[str, QdrantStore] = {}

    def store_factory(persona_id: str) -> QdrantStore:
        if persona_id not in stores:
            stores[persona_id] = QdrantStore.in_memory(
                collection="persona_memory", vector_size=768, persona_id=persona_id
            )
        return stores[persona_id]

    gen = _FakeGen()

    application = build_app(
        repo=repo,
        store_factory=store_factory,
        embedder_factory=_FakeEmbedder,
        gen_factory=lambda: gen,
        media=FilesystemMediaStore(tmp_path / "media"),
    )
    application.state.test_repo = repo
    application.state.test_stores = stores
    application.state.test_gen = gen
    return application


@pytest_asyncio.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://store") as c:
        yield c
