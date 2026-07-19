# persona-store

Cold-path FastAPI service for the persona platform: owns persona definitions
(Postgres `JSONB`), runtime state, scenarios, media blobs, a deterministic
Markdown `/export.md` render, and the trauma->Qdrant projection. Imports only
`persona-core`; consumed by the runtime and authoring services over HTTP.

## Run

Published image:

    docker pull ghcr.io/muxu-io/persona-store:latest

Local dev:

    poetry install --with dev
    poetry run pytest
    poetry run python -m persona_store     # serves on :7600 (PERSONA_STORE_* env)

`persona-core` resolves from the public GitLab PyPI registry (configured as a
supplemental Poetry source in `pyproject.toml`).

## OpenAI-compatible `/v1` surface

Any OpenAI client (e.g. an embedded open-webui) can chat *as an authored
persona* with full runtime fidelity — the same system prompt, retrieved episodic
memory, and recent-exchange history the `persona` CLI uses.

- `GET /v1/models` — lists authored personas as OpenAI model objects.
- `POST /v1/chat/completions` — streaming (SSE) and non-streaming. Resolves the
  request `model` to a persona, assembles context server-side, generates via
  Ollama, and persists the latest exchange (dedup-keyed on the last user message,
  so an open-webui regenerate overwrites rather than appends).

**Contract: the OpenAI `model` id equals the `persona_id`.** Both endpoints rely
on this identity.

The transport is stateless (the client replays the full transcript each turn);
persona-store owns context assembly and ignores client-side history management.
Memory is per-persona, not per-conversation. Scenarios and voice are follow-ups;
this surface chats each persona in its default runtime.

Extra config (see `PERSONA_STORE_*` env):

| Var | Default | Purpose |
|-----|---------|---------|
| `PERSONA_STORE_CHAT_MODEL` | _(required)_ | Ollama model used for chat generation — operator-supplied |

The chat model must be pulled in the Ollama the store talks to
(`PERSONA_STORE_OLLAMA_HOST`). The surface is unauthenticated — intended for the
internal/loopback network only.

## CI / Release

Push to `master` runs `muxu-io/shared-workflows` checks; semantic-release cuts a
version and publishes `ghcr.io/muxu-io/persona-store:<version>`.

License: Apache-2.0.
