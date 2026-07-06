from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import PlainTextResponse
from persona_core.export import render_export_md
from persona_core.serialization import definition_to_persona
from pydantic import BaseModel

from persona_store.projection import project_traumas
from persona_store.repository import PersonaRecord


class PersonaIn(BaseModel):
    persona_id: str
    spec_version: int = 1
    definition: dict[str, Any]
    tags: list[str] = []
    seed: dict[str, Any] | None = None


def _summary(rec: PersonaRecord, has_portrait: bool) -> dict[str, Any]:
    return {
        "persona_id": rec.persona_id,
        "name": rec.name,
        "age": rec.age,
        "role": rec.role,
        "occupation": rec.occupation,
        "era": rec.era,
        "tags": rec.tags,
        "has_portrait": has_portrait,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


def build_router() -> APIRouter:
    router = APIRouter()

    @router.get("/personas")
    async def list_personas(
        request: Request,
        role: str | None = None,
        tag: str | None = None,
        era: str | None = None,
        q: str | None = None,
        sort: str = "updated_at",
        limit: int = Query(50, ge=1, le=500),
        offset: int = Query(0, ge=0),
    ) -> dict:
        repo = request.app.state.repo
        rows = await repo.list_personas(
            role=role, tag=tag, era=era, q=q, sort=sort, limit=limit, offset=offset
        )
        media = request.app.state.media
        items = [_summary(r, media.exists(r.persona_id, "portrait")) for r in rows]
        return {"items": items, "limit": limit, "offset": offset}

    @router.get("/personas/{persona_id}")
    async def get_persona(persona_id: str, request: Request) -> Response:
        rec = await request.app.state.repo.get_persona(persona_id)
        if rec is None:
            return Response(status_code=404)
        return Response(
            content=PersonaIn(
                persona_id=rec.persona_id,
                spec_version=rec.spec_version,
                definition=rec.definition,
                tags=rec.tags,
                seed=rec.seed,
            ).model_dump_json(),
            media_type="application/json",
        )

    @router.post("/personas", status_code=201)
    async def create_persona(body: PersonaIn, request: Request) -> dict:
        repo = request.app.state.repo
        await repo.create_persona(
            PersonaRecord(
                persona_id=body.persona_id,
                spec_version=body.spec_version,
                definition=body.definition,
                tags=body.tags,
                seed=body.seed,
            )
        )
        await _project(request, body)
        return {"persona_id": body.persona_id}

    @router.put("/personas/{persona_id}")
    async def upsert_persona(persona_id: str, body: PersonaIn, request: Request) -> dict:
        repo = request.app.state.repo
        rec = PersonaRecord(
            persona_id=persona_id,
            spec_version=body.spec_version,
            definition=body.definition,
            tags=body.tags,
            seed=body.seed,
        )
        await repo.upsert_persona(rec)
        summary = await _project(request, body)
        return {"persona_id": persona_id, "projection": summary}

    @router.delete("/personas/{persona_id}", status_code=204)
    async def delete_persona(persona_id: str, request: Request) -> Response:
        await request.app.state.repo.delete_persona(persona_id)
        # memory + media cleanup is best-effort; cascade handles Postgres rows.
        return Response(status_code=204)

    @router.get("/personas/{persona_id}/export.md")
    async def export_md(persona_id: str, request: Request) -> Response:
        rec = await request.app.state.repo.get_persona(persona_id)
        if rec is None:
            return Response(status_code=404)
        persona = definition_to_persona(rec.persona_id, rec.spec_version, rec.definition)
        return PlainTextResponse(render_export_md(persona), media_type="text/markdown")

    return router


async def _project(request: Request, body: PersonaIn) -> dict[str, list[str]]:
    persona = definition_to_persona(body.persona_id, body.spec_version, body.definition)
    store = request.app.state.store_factory(body.persona_id)
    store.ensure_collection()
    embedder = request.app.state.embedder_factory()
    summary = project_traumas(persona, store, embedder)
    await request.app.state.repo.set_memory_seeded(body.persona_id, True)
    return {
        "inserted": summary.inserted,
        "changed": summary.changed,
        "deleted": summary.deleted,
    }
