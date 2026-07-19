from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from persona_core.serialization import definition_to_persona
from persona_core.triggering import precompute_dimension_embeddings
from pydantic import BaseModel

from persona_store.chat import ChatMessage, persist_turn, prepare_turn, web_session_id


class ChatMessageIn(BaseModel):
    role: str
    content: str = ""


class ChatCompletionRequest(BaseModel):
    model: str
    messages: list[ChatMessageIn]
    stream: bool = False


def _model_not_found(model: str) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={
            "error": {
                "message": f"model '{model}' not found",
                "type": "invalid_request_error",
                "code": "model_not_found",
            }
        },
    )


def _completion_payload(persona_id: str, text: str) -> dict:
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": persona_id,
        "choices": [
            {"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}
        ],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


def _stream_completion(gen, store, embedder, persona_id, session_id, prepared) -> StreamingResponse:
    cid = f"chatcmpl-{uuid.uuid4().hex}"
    created = int(time.time())

    def _chunk(delta: dict, finish_reason=None) -> str:
        payload = {
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": persona_id,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        return f"data: {json.dumps(payload)}\n\n"

    async def event_stream() -> AsyncIterator[str]:
        yield _chunk({"role": "assistant"})
        parts: list[str] = []
        async for tok in gen.generate_stream(prepared.prompt):
            parts.append(tok)
            yield _chunk({"content": tok})
        # persist before signalling completion so a client that stops at [DONE]
        # still gets memory written
        await asyncio.to_thread(
            persist_turn,
            store=store,
            embedder=embedder,
            persona_id=persona_id,
            session_id=session_id,
            user_message=prepared.latest_user,
            assistant_message="".join(parts),
        )
        yield _chunk({}, finish_reason="stop")
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


def build_router() -> APIRouter:
    router = APIRouter()

    @router.get("/v1/models")
    async def list_models(request: Request) -> dict:
        rows = await request.app.state.repo.list_personas(limit=500, offset=0)
        data = [
            {
                "id": r.persona_id,
                "object": "model",
                "created": 0,
                "owned_by": "persona-store",
                "name": r.name or r.persona_id,
            }
            for r in rows
        ]
        return {"object": "list", "data": data}

    @router.post("/v1/chat/completions")
    async def chat_completions(body: ChatCompletionRequest, request: Request):
        rec = await request.app.state.repo.get_persona(body.model)
        if rec is None:
            return _model_not_found(body.model)

        messages = [ChatMessage(role=m.role, content=m.content) for m in body.messages]
        if not any(m.role == "user" for m in messages):
            return JSONResponse(
                status_code=400,
                content={
                    "error": {
                        "message": "no user message",
                        "type": "invalid_request_error",
                        "code": "invalid_request",
                    }
                },
            )

        embedder = request.app.state.embedder_factory()
        persona = definition_to_persona(rec.persona_id, rec.spec_version, rec.definition)
        precompute_dimension_embeddings(persona, embedder)

        store = request.app.state.store_factory(body.model)
        store.ensure_collection()
        session_id = web_session_id(body.model)

        gen = request.app.state.gen_factory()
        prepared = prepare_turn(
            persona=persona,
            store=store,
            embedder=embedder,
            messages=messages,
            session_id=session_id,
        )

        if body.stream:
            return _stream_completion(gen, store, embedder, body.model, session_id, prepared)

        text = await asyncio.to_thread(gen.generate, prepared.prompt)
        persist_turn(
            store=store,
            embedder=embedder,
            persona_id=body.model,
            session_id=session_id,
            user_message=prepared.latest_user,
            assistant_message=text,
        )
        return JSONResponse(_completion_payload(body.model, text))

    return router
