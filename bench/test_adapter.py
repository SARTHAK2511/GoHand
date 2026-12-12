"""Sanity: GoHandAgent loads through Harbor's agent-import path and builds the same config as FreehandAgent.
Run: bench/.venv/bin/python bench/test_adapter.py   (from the repo root)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def check(tmp_path):
    from harbor.agents.factory import AgentFactory
    from harbor.models.agent.name import AgentName  # noqa: F401
    from harbor.models.trial.config import AgentConfig

    cfg = AgentConfig(import_path="adapter:GoHandAgent", model_name="zai.glm-5",
                      kwargs={"provider": "openai-chat", "api_base": "https://api.portkey.ai/v1",
                              "api_key_env": "PORTKEY_API_KEY", "max_cost_usd": "3"})
    ag = AgentFactory.create_agent_from_config(cfg, logs_dir=tmp_path)
    assert type(ag).__name__ == "GoHandAgent" and ag.name() == "gohand"
    c = ag._config()
    assert c["model"] == "zai.glm-5" and c["provider"] == "openai-chat" and c["max_cost_usd"] == 3

    from freehand.integrations.harbor import FreehandAgent
    fa = FreehandAgent(logs_dir=tmp_path, model_name="zai.glm-5", provider="openai-chat",
                       api_base="https://api.portkey.ai/v1", api_key_env="PORTKEY_API_KEY", max_cost_usd="3")
    assert fa._config() == c


if __name__ == "__main__":
    import tempfile
    check(Path(tempfile.mkdtemp()))
    print("ok")
