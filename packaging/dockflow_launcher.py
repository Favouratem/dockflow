"""Entry point for the stand-alone dockflow.exe (PyInstaller; see packaging/build_exe.ps1).

    dockflow.exe                          start the game (double-click)
    dockflow.exe --headless --seed 3      same options as `python -m dockflow`
    dockflow.exe experiment --config experiments/quick.json
                                          same options as `python -m dockflow.experiments.runner`
"""

from __future__ import annotations

import multiprocessing
import sys

from dockflow.__main__ import main as cli_main
from dockflow.experiments.runner import main as runner_main


def run(argv: list[str]) -> int:
    if argv and argv[0] == "experiment":
        return runner_main(argv[1:])
    if not argv:  # started by double-click: open the game window
        return cli_main([])
    return cli_main(argv)


if __name__ == "__main__":
    multiprocessing.freeze_support()  # needed for `experiment --workers N` in a frozen exe
    sys.exit(run(sys.argv[1:]))
