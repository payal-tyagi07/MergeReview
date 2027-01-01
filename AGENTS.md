# Agent Instructions

## Project context

MergeReview is a GitHub App for automated pull-request reviews. Its intended flow is: verified FastAPI webhook → Redis/Celery job queue → diff and pgvector context retrieval → pluggable OpenAI/Anthropic LLM review → Docker sandbox checks → inline and summary GitHub comments.

This repository is currently documentation-first: `Readme.md` is the primary project specification and source code is not present yet. Treat the architecture and project structure in [Readme.md](Readme.md) as planned implementation guidance, not existing behavior.

## Implementation conventions

- Use Python 3.11+ and FastAPI for the API.
- Preserve webhook security: verify GitHub signatures, authenticate app installations, validate payloads, and make processing idempotent.
- Keep Redis/Celery enqueueing separate from review execution so webhook responses remain fast.
- Keep LLM providers behind a provider abstraction and require validated JSON output before posting comments.
- Never execute untrusted repository code outside an isolated Docker sandbox.
- Protect external API and infrastructure cost: enforce rate limits, diff-size limits, token budgets, retries, and bounded concurrency.
- Store infrastructure configuration in environment variables and `.env.example`; never commit secrets or private keys.

## Validation

Before completion, use the project-wide checks documented in [Readme.md](Readme.md): `pytest` and `ruff check .`. The README also defines `make test`, `make lint`, and `make dev` once Make targets are implemented.

For Docker changes, additionally validate with `docker compose config` and, when feasible, `docker compose up --build`.

## Documentation

- Update `Readme.md` when public behavior, architecture, environment variables, endpoints, or setup steps change.
- Keep changes focused; do not add infrastructure or generated artifacts unless required by the task.

## Current repository state

Only `README.md` and `AGENTS.md` exist. There is no `app/`, `tests/`,
`pyproject.toml`, `docker-compose.yml`, or `Makefile` yet. Create only
the files required by the current task prompt.

## Phased delivery

Implement one phase at a time. Phase boundaries:
- Phase 1: webhook ingestion + signature verification only.
- Phase 2: Redis/Celery queue + worker scaffold.
- Phase 3: LLM review with validated JSON output.
- Phase 4: pgvector context retrieval.
- Phase 5: Docker sandbox, idempotency hardening, observability.

Do NOT introduce later-phase infrastructure ahead of time unless the
task prompt explicitly asks for it.

## Packaging & dependencies

- Use `pyproject.toml` for dependencies and tooling.
- Pin dependency versions. Do not add unpinned deps.
- Do not create `requirements.txt`.
- Python 3.11+; keep the version pinned in `pyproject.toml`.

## Code style

- All public functions and methods must have type hints.
- Use `pydantic-settings` for configuration; no bare `os.environ`.
- No bare `except:` and no silent exception swallowing.
- Use `logging` (JSON-ready), never `print`.
- Ruff line length: 100. Fix all `ruff check .` findings before finishing.

## Testing conventions

- Tests live under `tests/`, named `test_*.py`.
- Use FastAPI `TestClient` or `httpx.AsyncClient`.
- Unit tests must not require real Redis, Postgres, or network access;
  stub or monkeypatch those.
- Every new endpoint or task needs at least one happy-path test and one
  failure-path test.

## Never commit

- `.env`, `keys/`, `*.pem`, `private-key.pem`, `credentials.json`,
  `*.sqlite*`, `.venv/`, `__pycache__/`.