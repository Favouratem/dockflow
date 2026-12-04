"""Entry point: python -m dockflow (game) or python -m dockflow --headless [--seed N] ..."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dockflow.config import Difficulty, ScenarioConfig
from dockflow.core.layout import TerminalLayout
from dockflow.core.simulation import Simulation


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dockflow", description=__doc__)
    parser.add_argument("--headless", action="store_true", help="run one shift without a window")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--layout", type=Path, help="terminal layout JSON (headless only)")
    parser.add_argument(
        "--difficulty", choices=[d.value for d in Difficulty], default=Difficulty.NORMAL.value
    )
    args = parser.parse_args(argv)

    if not args.headless:
        try:
            from dockflow.ui.app import main as game_main
        except ImportError:
            print("The game needs pygame-ce: pip install pygame-ce. Use --headless meanwhile.")
            return 1
        return game_main()

    config = ScenarioConfig.preset(Difficulty(args.difficulty), seed=args.seed)
    layout = TerminalLayout.from_json(args.layout) if args.layout else None
    sim = Simulation(config, layout=layout)
    results = sim.run()
    width = max(len(name) for name in results)
    for name, value in results.items():
        print(f"{name:<{width}}  {value}")
    grade = sim.grade()
    print(f"{'grade':<{width}}  {grade.star_text} {grade.title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
