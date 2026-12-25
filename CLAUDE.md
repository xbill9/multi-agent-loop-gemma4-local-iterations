# CLAUDE.md

Sibling of `~/multi-agent-loop-gemma4-local` that makes the research loop configurable and measures how many rounds are worth running. Results and method are in README.md.

## Commands

`make check` (ruff + offline tests), `make serve [M=e4b|12b] [HW=cpu]`, `make run`, `make smoke`, `make report` (every README table from `results/`), `make stop` (only processes started from this directory, by pid file).

## Layout

- `shared/loop_policy.py` is used by the orchestrator and by `scripts/`, so the measurements replay the code the app runs. Agent directories symlink to `shared/`.
- `scripts/facts.py` is the fact checklist; running it re-downloads `data/articles.json`, which changes what past runs were scored against.
- `scripts/arms.sh` compares whole-app setups (codelab, fixed, sourced, fixed1, fixed3) and resumes; `make report` prints it, `scripts/rounds.py` counts what each round added.
- `scripts/batch.sh` runs an experiment for one machine and resumes; `scripts/stack.sh` restarts the services against the saved articles (`WIKI_CORPUS`).
- Wikipedia answers 403 to the 3050 machine; use `WIKI_CORPUS` there.

## Python

No virtualenvs; system `python3` and `pip install`. Keep pins `>=` the installed latest, never downgrade; patch breakages in code.
