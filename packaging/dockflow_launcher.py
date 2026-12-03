"""Entry point for the stand-alone dockflow.exe (built with PyInstaller, see packaging/build_exe.ps1).

    dockflow.exe                          run one Normal shift and wait for Enter (double-click)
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
    if not argv:  # started by double-click: show one shift and keep the window open
        print("DockFlow - one Normal shift, FCFS door assignment + FIFO dispatching\n")
        code = cli_main(["--headless"])
        print("\nRun `dockflow.exe --help` or `dockflow.exe experiment --help` for options.")
        input("Press Enter to close...")
        return code
    return cli_main(argv)


if __name__ == "__main__":
    multiprocessing.freeze_support()  # needed for `experiment --workers N` in a frozen exe
    sys.exit(run(sys.argv[1:]))
