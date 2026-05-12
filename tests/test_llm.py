from __future__ import annotations

from paperlens.llm import check_llm_config


def test_check_llm_config_without_key(monkeypatch):
    monkeypatch.delenv("PAPERLENS_LLM_MODEL", raising=False)
    monkeypatch.delenv("PAPERLENS_LLM_API_KEY", raising=False)

    config = check_llm_config()

    assert config["configured"] is False
    assert "PAPERLENS_LLM_MODEL" in config["missing"]
    assert "PAPERLENS_LLM_API_KEY" in config["missing"]


def test_check_local_openai_does_not_require_api_key(monkeypatch):
    monkeypatch.setenv("PAPERLENS_LLM_PROVIDER", "local-openai")
    monkeypatch.setenv("PAPERLENS_LLM_MODEL", "llama3.1")
    monkeypatch.delenv("PAPERLENS_LLM_API_KEY", raising=False)
    monkeypatch.delenv("PAPERLENS_LLM_BASE_URL", raising=False)

    config = check_llm_config()

    assert config["configured"] is True
    assert config["missing"] == []
    assert config["base_url"] == "http://localhost:11434/v1"
