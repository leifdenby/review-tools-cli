# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [semantic versioning](https://semver.org/).

## [Unreleased]

### Added

- `review notebook <PR>`: runs the notebooks a pull request changes, at its head commit, in a throwaway `uv` environment with a live status line (current step, cell N/M, elapsed time), then opens them in JupyterLab (or as static HTML with `--html`). Shows the code and asks before running it unless `--yes` is given. [\#1](https://github.com/leifdenby/review-tools-cli/pull/1), @leifdenby
- Optional settings file `~/.config/review/config.toml` (`cache_dir`, `[notebook] with`). [\#1](https://github.com/leifdenby/review-tools-cli/pull/1), @leifdenby
