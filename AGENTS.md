# AGENTS.md

- `review` is a collection of PR-review helpers. Each tool is one module in `src/review_tools/` exposing `add_arguments(parser)` and `run(args, config) -> int`, registered as a subcommand in `cli.py`. Reuse `github.py` (all GitHub access goes through the `gh` CLI), `status.py` (spinner for anything slow) and `config.py`.
- No runtime dependencies in the CLI itself: tools that need packages run them in a throwaway `uv run --no-project --with ...` environment.
- `review notebook` executes a PR author's code locally. Never run it with `--yes` on a PR unless the user asked for that PR to be run.
- Keep the repo anonymous: no server URLs, usernames, email addresses, local paths, employer or people's names in code, docs, tests or commit messages. Personal settings live only in `~/.config/review/config.toml`; use `example-org/example-repo` placeholders in examples and tests.
- Python style: type annotations everywhere, verb-sentence function names, numpy docstrings. Lint with pre-commit (ruff, ruff-format), test with pytest; update `CHANGELOG.md` under `[Unreleased]`.
