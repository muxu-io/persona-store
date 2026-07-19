from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PersonaStoreConfig:
    host: str = "0.0.0.0"  # nosec B104
    port: int = 7600
    database_url: str = ""  # postgresql://user:pass@host:5432/db
    qdrant_host: str = "qdrant"
    qdrant_port: int = 6333
    vector_size: int = 768
    embed_model: str = "nomic-embed-text"
    ollama_host: str | None = None
    chat_model: str = ""  # required; operator-supplied, no baked-in model choice
    media_dir: Path = Path("/data/media")

    @classmethod
    def from_env(cls) -> PersonaStoreConfig:
        return cls(
            host=os.environ.get("PERSONA_STORE_HOST", "0.0.0.0"),  # nosec B104
            port=int(os.environ.get("PERSONA_STORE_PORT", "7600")),
            database_url=os.environ.get("PERSONA_STORE_DATABASE_URL", ""),
            qdrant_host=os.environ.get("PERSONA_STORE_QDRANT_HOST", "qdrant"),
            qdrant_port=int(os.environ.get("PERSONA_STORE_QDRANT_PORT", "6333")),
            vector_size=int(os.environ.get("PERSONA_STORE_VECTOR_SIZE", "768")),
            embed_model=os.environ.get("PERSONA_STORE_EMBED_MODEL", "nomic-embed-text"),
            ollama_host=os.environ.get("PERSONA_STORE_OLLAMA_HOST") or None,
            chat_model=os.environ.get("PERSONA_STORE_CHAT_MODEL", ""),
            media_dir=Path(os.environ.get("PERSONA_STORE_MEDIA_DIR", "/data/media")),
        )
