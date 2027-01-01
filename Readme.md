# MergeReview

**A GitHub App that automatically reviews pull requests and posts inline bug, security, and style comments — using an async queue + LLM pipeline.**

> Like a junior developer who reads your code changes and leaves comments. Within seconds of opening a PR.

<!-- TODO: add a screenshot or short GIF of a review comment on a PR -->
<!-- ![MergeReview in action](docs/demo.gif) -->

---

## The problem

When a developer opens a Pull Request on GitHub, someone has to review the code before merging. Reviewers are slow, busy, and often miss bugs. Students and solo developers frequently have **nobody to review their code at all**.

MergeReview reads the PR automatically and posts review comments like:

```
auth.js line 42 — Bug: password is compared with == instead of a hash check.
Suggestion: use bcrypt.compare().
```

---

## How it works

1. **Install** the bot on your GitHub repo (one-click GitHub App install).
2. **Open a PR** — change some code, click "Create Pull Request".
3. **GitHub notifies MergeReview** via a webhook (`PR #12 was opened`).
4. **The API** receives it, verifies the signature really came from GitHub, and enqueues a job.
5. **A background worker** picks up the job:
   - downloads the code diff (changed lines only)
   - looks up relevant context from your repo using a vector database (pgvector)
   - sends the diff + context to an LLM with instructions: *"find bugs, security issues, style problems — return JSON"*
   - optionally runs a linter or tests in a Docker sandbox
6. **The bot posts comments** directly on the PR — inline on each problematic line — plus a summary.
7. You see the review on GitHub **within seconds**, like a real human reviewer.

### Example

You push a PR that adds:

```python
def get_user(id):
    query = f"SELECT * FROM users WHERE id = {id}"
    return db.execute(query)
```

MergeReview comments:

> **Security — SQL injection (line 2)**
> The query is built with an f-string. Use parameterized queries:
> ```python
> db.execute("SELECT * FROM users WHERE id = %s", (id,))
> ```

That is the entire product experience — simple on the surface, deep engineering underneath.

---

## Architecture

```
                 ┌──────────────────────┐
   GitHub  ────▶ │  Webhook endpoint    │
  (PR events)    │  verify signature    │
                 └──────────┬───────────┘
                            │ enqueue
                            ▼
                 ┌──────────────────────┐
                 │  Redis queue         │
                 └──────────┬───────────┘
                            │
                            ▼
                 ┌──────────────────────┐      ┌─────────────────┐
                 │  Worker (Celery/RQ)  │◀────▶│  pgvector       │
                 │  1. fetch diff       │      │  repo context   │
                 │  2. retrieve context │      └─────────────────┘
                 │  3. LLM review (JSON)│
                 │  4. sandbox lint/test│      ┌─────────────────┐
                 │  5. post comments    │◀────▶│  Docker sandbox │
                 └──────────┬───────────┘      └─────────────────┘
                            │
                            ▼
                 ┌──────────────────────┐
                 │  GitHub PR review    │
                 │  inline + summary    │
                 └──────────────────────┘
```

### Backend components

| Piece | What it does |
|---|---|
| **API server** (FastAPI) | Receives webhooks, authenticates, validates, enqueues jobs |
| **PostgreSQL** | Stores repos, PRs, reviews, usage, users |
| **Redis + Celery workers** | Runs the slow AI work in the background |
| **pgvector** | Stores embedded repo code so the bot understands context |
| **S3 / MinIO** | Stores diffs, logs, artifacts |
| **Docker sandbox** | Safely runs untrusted repo code (linters / tests) |
| **Idempotency + retries** | Same PR update never double-posts comments; failures retry safely |
| **Rate limits + cost tracking** | Prevents abuse; tracks tokens / $ per PR |
| **Prometheus / Grafana + Sentry** | Dashboards + error tracking |

---

## Tech stack

- **Language:** Python 3.11+
- **API:** FastAPI + Uvicorn
- **Queue:** Redis + Celery
- **Database:** PostgreSQL 16 + pgvector
- **Object storage:** MinIO (S3-compatible)
- **Sandboxing:** Docker
- **LLM:** OpenAI / Anthropic (pluggable)
- **Observability:** Prometheus, Grafana, Sentry
- **Containerization:** Docker Compose

---

## Project structure

```
mergereview/
├── app/
│   ├── main.py              # FastAPI app + webhook endpoint
│   ├── config.py            # Settings (pydantic-settings)
│   ├── github/
│   │   ├── auth.py          # App JWT + installation tokens
│   │   ├── webhooks.py      # Signature verification, event parsing
│   │   └── client.py        # GitHub API wrapper (diffs, comments)
│   ├── workers/
│   │   ├── celery_app.py
│   │   └── review.py        # The review pipeline task
│   ├── review/
│   │   ├── prompts.py       # LLM prompts
│   │   ├── llm.py           # Provider abstraction
│   │   ├── parser.py        # JSON validation of LLM output
│   │   └── context.py       # pgvector retrieval
│   ├── sandbox/
│   │   └── runner.py        # Docker lint/test execution
│   ├── db/
│   │   ├── models.py
│   │   └── session.py
│   └── observability/
│       └── metrics.py       # Prometheus counters, cost tracking
├── tests/
├── docker-compose.yml
├── .env.example
├── Dockerfile
└── README.md
```

---

## Getting started

### Prerequisites

- Docker + Docker Compose
- A GitHub account
- An LLM API key (OpenAI or Anthropic)

### 1. Clone and configure

```bash
git clone https://github.com/<your-username>/mergereview.git
cd mergereview
cp .env.example .env
```

### 2. Fill in `.env`

```env
# GitHub App
GITHUB_APP_ID=123456
GITHUB_PRIVATE_KEY_PATH=./keys/private-key.pem
GITHUB_WEBHOOK_SECRET=your-webhook-secret

# LLM
LLM_PROVIDER=openai
LLM_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini

# Infra
DATABASE_URL=postgresql://mergereview:mergereview@db:5432/mergereview
REDIS_URL=redis://redis:6379/0
S3_ENDPOINT=http://minio:9000
S3_ACCESS_KEY=minio
S3_SECRET_KEY=minio123
S3_BUCKET=mergereview

# Limits
MAX_DIFF_LINES=2000
DAILY_TOKEN_BUDGET=500000
```

### 3. Start the stack

```bash
docker compose up --build
```

This starts: API (`:8000`), worker, Redis, Postgres + pgvector, MinIO, Prometheus (`:9090`), Grafana (`:3000`).

### 4. Create the GitHub App

1. Go to **GitHub → Settings → Developer settings → GitHub Apps → New GitHub App**.
2. **Webhook URL:** your public endpoint, e.g. `https://<your-host>/webhooks/github`
3. **Webhook secret:** same value as `GITHUB_WEBHOOK_SECRET`.
4. **Permissions:**
   - Pull requests: *Read & write*
   - Contents: *Read*
   - Checks: *Read & write* (if you enable the sandbox linter)
5. **Subscribe to events:** Pull request, (optional) Push.
6. Download the private key → save as `./keys/private-key.pem`.
7. Install the app on a repo of your choice.

> **Local testing:** expose `:8000` with `ngrok http 8000` and use the ngrok URL as the Webhook URL.

---

## Phase 1: run the webhook service

Create a local environment file from the example and set a webhook secret:

```bash
cp .env.example .env
pip install -e ".[dev]"
```

Start the service:

```bash
uvicorn app.main:app --reload
```

The health check is available at `GET http://localhost:8000/healthz`. GitHub pull request webhooks should be sent to `POST http://localhost:8000/webhooks/github` with `X-Hub-Signature-256` set to `sha256=<HMAC-SHA256 of the raw body>`.

Run tests and lint:

```bash
pytest
ruff check .
```

---

## API endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/webhooks/github` | Receives GitHub webhook events (signature-verified) |
| `GET` | `/healthz` | Liveness probe |
| `GET` | `/readyz` | Readiness probe (DB + Redis) |
| `GET` | `/metrics` | Prometheus metrics |
| `GET` | `/reviews/{pr_id}` | Stored review result for a PR |

---

## Observability & cost control

- **Metrics:** `reviews_total`, `review_latency_seconds`, `llm_tokens_total`, `llm_cost_usd_total`, `webhook_retries_total`.
- **Dashboards:** Grafana panels for latency, error rate, tokens/$ per PR.
- **Errors:** Sentry captures worker failures with PR context.
- **Guards:** per-installation rate limits, daily token budgets, `MAX_DIFF_LINES` truncation, idempotency keys so the same PR update never double-posts.

---

## Roadmap

- [x] Webhook ingestion with signature verification
- [x] Async queue + worker pipeline
- [x] Inline PR comments + summary
- [x] pgvector context retrieval
- [ ] Docker sandbox linter/test execution
- [ ] Configurable review rules (`.mergereview.yml`)
- [ ] Multi-language linters
- [ ] Dashboard for usage & cost per repo

---

## Contributing

Issues and PRs are welcome. Please run `pytest` and `ruff check .` before submitting.

```bash
make test      # run test suite
make lint      # ruff + mypy
make dev       # start stack with hot reload
```

---

## License

MIT — see [LICENSE](LICENSE).

---

**MergeReview** — automatic pull request reviews with inline bug, security, and style comments, powered by an async queue + LLM pipeline.