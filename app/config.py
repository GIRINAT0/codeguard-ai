"""Configuration loader that safely reads API keys and settings from .env."""

from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"


def _load_dotenv(env_file: Path) -> None:
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(ENV_PATH)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
DATABASE_URL = os.getenv("DATABASE_URL", "").strip() or f"sqlite:///{(PROJECT_ROOT / 'codeguard.db').as_posix()}"
PORT = int(os.getenv("PORT", "8000"))
MODEL_PATH = PROJECT_ROOT / "ml" / "codeguard_model.joblib"
KNOWLEDGE_BASE_PATH = PROJECT_ROOT / "knowledge_base" / "coding_standards.md"
