import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"


def test_core_and_strategies_never_import_pygame():
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "import dockflow.core.simulation, dockflow.strategies.dispatch,"
        " dockflow.strategies.door_assignment, dockflow.experiments.runner;"
        "print('pygame' in sys.modules)"
    )
    out = subprocess.run(
        [sys.executable, "-c", code, str(SRC)], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "False"
