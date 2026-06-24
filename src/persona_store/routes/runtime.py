from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from persona_store.repository import PersonaNotFound, RuntimeRecord


class RuntimeIn(BaseModel):
    session_count: int = 0
    last_session_at: datetime | None = None
    last_sleep_pass_at: datetime | None = None
    memory_seeded: bool = False


def build_router() -> APIRouter:
    router = APIRouter()

    @router.get("/personas/{persona_id}/runtime")
    async def get_runtime(persona_id: str, request: Request) -> Response:
        rec = await request.app.state.repo.get_runtime(persona_id)
        if rec is None:
            return Response(status_code=404)
        return Response(
            content=RuntimeIn(
                session_count=rec.session_count,
                last_session_at=rec.last_session_at,
                last_sleep_pass_at=rec.last_sleep_pass_at,
                memory_seeded=rec.memory_seeded,
            ).model_dump_json(),
            media_type="application/json",
        )

    @router.put("/personas/{persona_id}/runtime")
    async def put_runtime(persona_id: str, body: RuntimeIn, request: Request) -> Response:
        try:
            await request.app.state.repo.put_runtime(
                RuntimeRecord(
                    persona_id=persona_id,
                    session_count=body.session_count,
                    last_session_at=body.last_session_at,
                    last_sleep_pass_at=body.last_sleep_pass_at,
                    memory_seeded=body.memory_seeded,
                )
            )
        except PersonaNotFound:
            return Response(status_code=404)
        return Response(status_code=204)

    return router
