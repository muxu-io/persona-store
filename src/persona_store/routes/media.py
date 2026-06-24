from __future__ import annotations

from fastapi import APIRouter, Request, Response


def build_router() -> APIRouter:
    router = APIRouter()

    @router.put("/personas/{persona_id}/media/{name}", status_code=204)
    async def put_media(persona_id: str, name: str, request: Request) -> Response:
        data = await request.body()
        request.app.state.media.put(persona_id, name, data)
        return Response(status_code=204)

    @router.get("/personas/{persona_id}/media/{name}")
    async def get_media(persona_id: str, name: str, request: Request) -> Response:
        data = request.app.state.media.get(persona_id, name)
        if data is None:
            return Response(status_code=404)
        return Response(content=data, media_type="application/octet-stream")

    return router
