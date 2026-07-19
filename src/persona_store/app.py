"""FastAPI app for persona_store. Dependencies are constructed by from_config()
for production and injected directly in tests via build_app(...)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Protocol

from fastapi import FastAPI
from persona_core.embedding import EmbeddingClient
from persona_core.qdrant_store import QdrantStore

from persona_store.config import PersonaStoreConfig
from persona_store.media import FilesystemMediaStore
from persona_store.repository import PersonaRepository


class EmbedderLike(Protocol):
    def embed(self, text: str) -> list[float]: ...


# A factory maps a persona_id to a QdrantStore scoped to that persona's memory.
# In this plan that is a per-persona collection; the cutover plan swaps it for the
# shared `persona_memory` collection + persona_id filter without changing routes.
StoreFactory = Callable[[str], QdrantStore]
EmbedderFactory = Callable[[], EmbedderLike]


class GenLike(Protocol):
    # No num_ctx: context-window sizing is the generation component's concern
    # (it knows the model), not persona-store's.
    def generate(self, prompt: str) -> str: ...
    def generate_stream(self, prompt: str) -> AsyncIterator[str]: ...


GenFactory = Callable[[], GenLike]


def build_app(
    *,
    repo: PersonaRepository,
    store_factory: StoreFactory,
    embedder_factory: EmbedderFactory,
    gen_factory: GenFactory,
    media: FilesystemMediaStore,
) -> FastAPI:
    app = FastAPI(title="persona-store")
    app.state.repo = repo
    app.state.store_factory = store_factory
    app.state.embedder_factory = embedder_factory
    app.state.gen_factory = gen_factory
    app.state.media = media

    @app.get("/health")
    async def health() -> dict:
        return {"ok": True, "service": "persona-store"}

    from persona_store.routes.media import build_router as media_router
    from persona_store.routes.personas import build_router as personas_router
    from persona_store.routes.runtime import build_router as runtime_router
    from persona_store.routes.scenarios import build_router as scenarios_router
    from persona_store.routes.v1 import build_router as v1_router

    app.include_router(personas_router())
    app.include_router(runtime_router())
    app.include_router(scenarios_router())
    app.include_router(media_router())
    app.include_router(v1_router())
    return app


def from_config(cfg: PersonaStoreConfig) -> FastAPI:
    from persona_store.pg_repository import PostgresPersonaRepository

    repo_holder: dict[str, PersonaRepository] = {}

    def store_factory(persona_id: str) -> QdrantStore:
        return QdrantStore.http(
            host=cfg.qdrant_host,
            port=cfg.qdrant_port,
            collection="persona_memory",
            vector_size=cfg.vector_size,
            persona_id=persona_id,
        )

    def embedder_factory() -> EmbeddingClient:
        return EmbeddingClient(model=cfg.embed_model, host=cfg.ollama_host)

    from persona_core.generation import GenerationClient

    def gen_factory() -> GenerationClient:
        return GenerationClient(model=cfg.chat_model, host=cfg.ollama_host)

    media = FilesystemMediaStore(cfg.media_dir)
    app = build_app(
        repo=_LazyRepo(repo_holder),
        store_factory=store_factory,
        embedder_factory=embedder_factory,
        gen_factory=gen_factory,
        media=media,
    )

    @app.on_event("startup")
    async def _connect() -> None:
        repo_holder["repo"] = await PostgresPersonaRepository.connect(cfg.database_url)

    return app


class _LazyRepo:
    """Defers to the pooled repo created on startup; lets build_app stay sync."""

    def __init__(self, holder: dict) -> None:
        self._holder = holder

    def __getattr__(self, item: str):
        return getattr(self._holder["repo"], item)
