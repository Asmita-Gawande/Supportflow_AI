import sys
from pathlib import Path

# Add the project root folder to Python's search path,
# so tests can do "import main" and "from decision_engine import ..."
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))