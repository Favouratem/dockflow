# Submission checklist

Tick each item in the final review before zipping.

| Required item | Where | Status |
| --- | --- | --- |
| Complete, runnable source code | `src/dockflow/`, started with `python -m dockflow` | [x] |
| README with setup and execution | `README.md` | [x] |
| Dependency file | `requirements.txt` (pinned) and `pyproject.toml` | [x] |
| Modular implementation | Structure in README and `docs/technical_documentation.md` | [x] |
| Automated tests for central logic | `tests/`, `pytest --cov` (target ≥ 80% of core, strategies, persistence) | [x] |
| Assets with documented sources | `assets/ASSET_SOURCES.md` (all own work) | [x] |
| Example output data | `data/example_output/`, full results in `data/results/` | [x] |
| Analysis / evaluation of results | `analysis/evaluation.ipynb`, `docs/evaluation.md` | [x] |
| User stories / requirements | `docs/user_stories.md` | [x] |
| Technical documentation | `docs/technical_documentation.md` | [x] |
| User guide | `docs/user_guide.md` | [x] |
| Reflection on limitations and improvements | `docs/reflection.md` | [ ] Part 2 written for all four packages |
| Manual test protocol executed | `docs/test_protocol.md` | [ ] run once, results filled in |
| Work visible | `CONTRIBUTORS.md`, pull requests, `docs/meetings/` | [ ] progress notes in `docs/meetings/` |
| Clean submission folder | `.gitignore`; no `output/`, caches, venvs or IDE files | [ ] check before zipping |

Before zipping:

```bash
git status            # nothing uncommitted
ruff check .
pytest --cov
git clean -ndX        # lists ignored files that would be left out
```
