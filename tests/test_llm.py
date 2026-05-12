from __future__ import annotations

from paperlens.llm import check_llm_config


def test_check_llm_config_without_key(monkeypatch):
    monkeypatch.delenv("PAPERLENS_LLM_MODEL", raising=False)
    monkeypatch.delenv("PAPERLENS_LLM_API_KEY", raising=False)

    config = check_llm_config()

    assert config["configured"] is False
    assert "PAPERLENS_LLM_MODEL" in config["missing"]
    assert "PAPERLENS_LLM_API_KEY" in config["missing"]
