from __future__ import annotations

import uvicorn

from persona_store.app import from_config
from persona_store.config import PersonaStoreConfig


def main() -> None:
    cfg = PersonaStoreConfig.from_env()
    uvicorn.run(from_config(cfg), host=cfg.host, port=cfg.port)


if __name__ == "__main__":
    main()
