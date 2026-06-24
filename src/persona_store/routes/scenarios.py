from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from persona_store.repository import PersonaNotFound, ScenarioRecord


class ScenarioIn(BaseModel):
    title: str
    body: dict[str, Any]


def build_router() -> APIRouter:
    router = APIRouter()

    @router.get("/personas/{persona_id}/scenarios")
    async def list_scenarios(persona_id: str, request: Request) -> dict:
        rows = await request.app.state.repo.list_scenarios(persona_id)
        return {"items": [{"scenario_id": r.scenario_id, "title": r.title} for r in rows]}

    @router.get("/personas/{persona_id}/scenarios/{scenario_id}")
    async def get_scenario(persona_id: str, scenario_id: str, request: Request) -> Response:
        rec = await request.app.state.repo.get_scenario(persona_id, scenario_id)
        if rec is None:
            return Response(status_code=404)
        return Response(
            content=ScenarioIn(title=rec.title, body=rec.body).model_dump_json(),
            media_type="application/json",
        )

    @router.put("/personas/{persona_id}/scenarios/{scenario_id}")
    async def put_scenario(
        persona_id: str, scenario_id: str, body: ScenarioIn, request: Request
    ) -> Response:
        try:
            await request.app.state.repo.put_scenario(
                ScenarioRecord(persona_id, scenario_id, body.title, body.body)
            )
        except PersonaNotFound:
            return Response(status_code=404)
        return Response(status_code=204)

    @router.delete("/personas/{persona_id}/scenarios/{scenario_id}", status_code=204)
    async def delete_scenario(persona_id: str, scenario_id: str, request: Request) -> Response:
        await request.app.state.repo.delete_scenario(persona_id, scenario_id)
        return Response(status_code=204)

    return router
