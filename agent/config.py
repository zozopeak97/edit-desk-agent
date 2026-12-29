"""Stage 3, choosing the model. Everything is an environment variable, so any OpenAI-compatible server works."""
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _env(name, default, cast=str):
    return field(default_factory=lambda: cast(os.environ.get(name, default)))


@dataclass
class Config:
    base_url: str = _env("AGENT_BASE_URL", "http://127.0.0.1:8555/v1")
    model: str = _env("AGENT_MODEL", "qwen2.5-1.5b-instruct")
    api_key: str = _env("AGENT_API_KEY", "")
    temperature: float = _env("AGENT_TEMPERATURE", "0", float)
    top_p: float = _env("AGENT_TOP_P", "0.9", float)
    max_tokens: int = _env("AGENT_MAX_TOKENS", "200", int)
    timeout: float = _env("AGENT_TIMEOUT", "120", float)
    context_chars: int = _env("AGENT_CONTEXT_CHARS", "4000", int)
    max_steps: int = _env("AGENT_MAX_STEPS", "4", int)
    db: str = _env("AGENT_DB", str(ROOT / "agent.db"))
    docs: str = _env("AGENT_DOCS", str(ROOT / "samples" / "docs"))
