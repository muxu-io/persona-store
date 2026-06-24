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

## CI / Release

Push to `master` runs `muxu-io/shared-workflows` checks; semantic-release cuts a
version and publishes `ghcr.io/muxu-io/persona-store:<version>`.

License: Apache-2.0.
