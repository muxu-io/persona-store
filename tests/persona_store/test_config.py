from persona_store.config import PersonaStoreConfig


def test_chat_model_has_no_baked_in_default():
    # persona-store must not hardcode a specific Ollama model; the operator
    # supplies it via PERSONA_STORE_CHAT_MODEL.
    cfg = PersonaStoreConfig()
    assert cfg.chat_model == ""


def test_chat_config_from_env(monkeypatch):
    monkeypatch.setenv("PERSONA_STORE_CHAT_MODEL", "my-model")
    cfg = PersonaStoreConfig.from_env()
    assert cfg.chat_model == "my-model"
