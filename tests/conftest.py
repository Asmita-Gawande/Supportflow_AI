import sys
from pathlib import Path

import pytest

# Add the project root folder to Python's search path,
# so tests can do "import main" and "from decision_engine import ..."
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Every test starts with no API keys, even if .env has real ones."""
    for name in (
        "GEMINI_API_KEY",
        "GEMINI_MODEL",
        "SUPPORTFLOW_API_KEY",
        "WEBHOOK_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)