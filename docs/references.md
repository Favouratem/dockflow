# References

Online documentation for the tools, algorithms and methods DockFlow is built on. Every link
was checked on 19 December 2026: each page loaded and its title matched the topic.

## Python language and standard library

The simulation core uses only the standard library.

| Topic | Used for |
| --- | --- |
| [The Python Tutorial](https://docs.python.org/3/tutorial/) | Language basics |
| [heapq](https://docs.python.org/3/library/heapq.html) | The priority queue behind A\* |
| [random](https://docs.python.org/3/library/random.html) | Seeded random numbers for truck arrivals |
| [dataclasses](https://docs.python.org/3/library/dataclasses.html), [enum](https://docs.python.org/3/library/enum.html), [abc](https://docs.python.org/3/library/abc.html), [typing](https://docs.python.org/3/library/typing.html) | Trucks, pallets and the strategy interfaces |
| [csv](https://docs.python.org/3/library/csv.html), [json](https://docs.python.org/3/library/json.html), [pathlib](https://docs.python.org/3/library/pathlib.html) | Run logs, settings, high scores and layouts |
| [argparse](https://docs.python.org/3/library/argparse.html) | Command-line options such as `--headless` and `--seed` |
| [concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html) | Running the 1,080 experiment runs on several workers |
| [logging](https://docs.python.org/3/library/logging.html) | Warnings, e.g. for missing assets |
| [venv](https://docs.python.org/3/library/venv.html) | The virtual environment the game runs in |
| [Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/) | Project and dependency setup |

## Game window (pygame-ce)

| Topic | Used for |
| --- | --- |
| [pygame-ce documentation](https://pyga.me/docs/) and [introduction tutorial](https://pyga.me/docs/tutorials/en/intro-to-pygame.html) | Getting started with the game library |
| [display](https://pyga.me/docs/ref/display.html), [draw](https://pyga.me/docs/ref/draw.html) | The window and drawing the terminal |
| [event](https://pyga.me/docs/ref/event.html) | Mouse and keyboard input |
| [time](https://pyga.me/docs/ref/time.html) | The 60 fps clock |
| [mixer](https://pyga.me/docs/ref/mixer.html) | Sound |
| [Game Loop – Game Programming Patterns](https://gameprogrammingpatterns.com/game-loop.html), [Fix Your Timestep!](https://gafferongames.com/post/fix_your_timestep/) | Keeping fixed simulation steps separate from the drawing rate |

## Algorithms

| Topic | Used for |
| --- | --- |
| [Introduction to the A\* Algorithm](https://www.redblobgames.com/pathfinding/a-star/introduction.html), [Implementation of A\*](https://www.redblobgames.com/pathfinding/a-star/implementation.html) | Grid pathfinding for forklifts, with Python code |
| [A\* search algorithm](https://en.wikipedia.org/wiki/A*_search_algorithm), [Breadth-first search](https://en.wikipedia.org/wiki/Breadth-first_search) | Background for A\* and for the BFS reference it is tested against |
| [Hungarian algorithm](https://en.wikipedia.org/wiki/Hungarian_algorithm), [cp-algorithms: Hungarian Algorithm](https://cp-algorithms.com/graph/hungarian-algorithm.html) | Dock-door assignment, and the built-in Kuhn-Munkres fallback |
| [scipy.optimize.linear_sum_assignment](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linear_sum_assignment.html) | The library solver used when SciPy is installed |
| [Strategy pattern](https://refactoring.guru/design-patterns/strategy) | Swappable door strategies and dispatch rules |

## Simulation and experiment

| Topic | Used for |
| --- | --- |
| [Cross-docking](https://en.wikipedia.org/wiki/Cross-docking) | The real-world operation being modelled |
| [Discrete-event simulation](https://en.wikipedia.org/wiki/Discrete-event_simulation) | The modelling approach |
| [Variance reduction](https://en.wikipedia.org/wiki/Variance_reduction) | Common random numbers: every strategy runs on the same seeds |
| [pandas User Guide](https://pandas.pydata.org/docs/user_guide/index.html), [Matplotlib Tutorials](https://matplotlib.org/stable/tutorials/index.html), [Jupyter Notebook](https://jupyter-notebook.readthedocs.io/en/stable/) | The analysis notebook |

## Testing and quality

| Topic | Used for |
| --- | --- |
| [pytest: Get Started](https://docs.pytest.org/en/stable/getting-started.html), [parametrize](https://docs.pytest.org/en/stable/how-to/parametrize.html) | Automated tests, e.g. the tests run for every strategy pair |
| [pytest-cov](https://pytest-cov.readthedocs.io/en/latest/) | Test coverage |
| [Ruff](https://docs.astral.sh/ruff/) | The linter |

## GitHub and delivery

| Topic | Used for |
| --- | --- |
| [Building and testing Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python) | The CI workflow |
| [Configuring issue templates](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/configuring-issue-templates-for-your-repository) | The user-story issue template |
| [Creating a pull request template](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/creating-a-pull-request-template-for-your-repository), [Pull requests](https://docs.github.com/en/pull-requests/reference/pull-requests) | Pull requests and their self-review checklist |
| [PyInstaller Manual](https://pyinstaller.org/en/stable/) | Building the Windows executable |
