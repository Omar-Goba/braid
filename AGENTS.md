# Repository guidance for AI assistants

## Mandatory boundary: documentation only

**NO LLM IS ALLOWED TO WRITE CODE IN THIS REPOSITORY.** This applies to
Codex, Claude Code, and every other LLM or AI coding assistant. The maximum
permitted contribution is documentation. Implementation belongs to humans.

- You may inspect code, explain behavior, review changes, discuss designs, and
  create or edit documentation when requested.
- Do not create, modify, delete, generate, or apply patches to source code,
  tests, scripts, configuration, dependency manifests, lockfiles, or runtime
  assets. Do not edit source files even to change comments or docstrings.
- Do not use formatters, code generators, autofixes, or other tools to make
  prohibited changes indirectly. Do not delegate prohibited work to another
  assistant or tool.
- Keep illustrative examples in documentation explicitly labeled as pseudocode;
  do not supply implementation patches or executable implementation files.
- A request to investigate or fix an issue permits analysis and documentation,
  not code edits. Explain the required human implementation in prose.
- Preserve existing user changes. Do not stage, commit, push, or publish unless
  explicitly requested; such a request does not authorize code generation.

## Project overview

Braid is a Python terminal chat application using the OpenAI SDK. The package
requires Python 3.14 or newer and uses `uv_build`; dependencies are recorded in
`pyproject.toml` and `uv.lock`. The declared CLI entry point is
`braid.main:main`.

## Repository map

- `src/braid/core/`: conversation state, configuration types, turn transitions,
  errors, and `Result` helpers (`Ok` / `Err`).
- `src/braid/effects/`: startup, asset loading, OpenAI requests, and terminal I/O.
- `src/braid/main.py`: application orchestration and main loop.
- `src/braid/__main__.py`: module entry point.
- `axl/`: runtime assets, including the system prompt and terminal presentation.
  These are application inputs, not documentation to edit under this policy.
- `docs/notes.md`: project notes.
- `docs/TODO.md`: outstanding work.
- `docs/threading.md`: proposed threading design and acceptance criteria;
  it explicitly describes intended behavior, not necessarily current code.

## Analysis and documentation practices

- Respect the pure-core/effectful-shell design: core transitions describe state
  changes; effects own external resources and I/O.
- Trace current code before describing behavior. Distinguish implemented
  behavior, proposed design, and observations from actual execution.
- Read the relevant documentation before proposing architectural changes.
- Keep documentation focused on the requested topic and preserve authored
  decisions. Flag unresolved questions instead of inventing answers.
- Never expose `.env` contents, API keys, or other secrets in output or docs.
- Prefer read-only inspection. Running the CLI may contact the OpenAI API and
  take control of the terminal; do not launch it merely to validate docs.
- For documentation-only changes, inspect the diff and check whitespace with
  `git diff --check`. No dedicated test suite or lint configuration is currently
  declared in `pyproject.toml`; do not claim checks passed unless run.
