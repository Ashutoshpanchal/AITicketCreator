# AITicketCreator

AI-powered multi-agent pipeline that converts plain-text project briefs into structured,
hierarchical tickets (Epic → Story → Task) and pushes them directly to your ticket
management system (GoodDay, Jira, or Linear).

## Architecture

```
  HTTP :8000         ┌─────────────────────┐
  ──────────────────▶│    FastAPI (api/)    │
                     │  LangGraph workflow  │
                     │  Background workers  │
                     └────────┬────────────┘
                              │ asyncpg
                     ┌────────▼────────────┐
  :5432              │    PostgreSQL        │
                     └─────────────────────┘
                     ┌─────────────────────┐
  :3000              │    Langfuse          │◀── LLM traces
                     │  (ClickHouse :8123)  │
                     └─────────────────────┘
```

### Services

| Service     | Port | Description                          |
|-------------|------|--------------------------------------|
| FastAPI     | 8000 | HTTP API + LangGraph orchestration   |
| PostgreSQL  | 5432 | Persistent storage                   |
| ClickHouse  | 8123 | Langfuse analytics backend           |
| Langfuse    | 3000 | LLM observability and tracing        |

### LangGraph Workflow

```
planner_node
    │
    ├── needs_clarification? ──YES──▶ clarify_node ──▶ planner_node
    │
    NO
    ▼
breakdown_node
    ▼
validator_node
    │
    ├── validation_errors? ──YES (max 3 retries)──▶ breakdown_node
    │
    NO
    ▼
diff_node
    │
    ├── net_new_tasks empty? ──YES──▶ END
    │
    NO
    ▼
push_node
    │
    ├── failed_tasks? ──NO──▶ END
    │
    YES
    ▼
retry_node
    │
    ├── retry_count >= 3 ──YES──▶ END
    │
    NO
    ▼
push_node
```

### Code Agents (Claude Agent SDK)

Defined as `.claude/agents/*.md` — invoked via Claude Code, not inside LangGraph:

- `code-writer` — implements features from tickets
- `code-reviewer` — reviews and scores implementation files
- `code-tester` — writes pytest unit tests

## Prerequisites

- Docker and Docker Compose
- An OpenAI-compatible API key (OpenAI, NVIDIA NIM, Ollama, etc.)
- A ticket provider account (GoodDay / Jira / Linear)

## Setup

### 1. Clone and configure

```bash
git clone <repo-url>
cd AITicketCreator
cp .env.example .env
```

Edit `.env` with your values:

```dotenv
LLM_API_KEY=sk-your-openai-key
LLM_MODEL_NAME=gpt-4o-mini
TICKET_PROVIDER=goodday
GOODDAY_API_KEY=your-goodday-key
GOODDAY_PROJECT_ID=your-project-id
```

### 2. Start all services

```bash
docker-compose up --build
```

### 3. Run database migrations

```bash
docker-compose exec api alembic upgrade head
```

### 4. Set up Langfuse (optional)

1. Open `http://localhost:3000` and create an account
2. Create a project and copy its public/secret keys into `.env`:
   ```dotenv
   LANGFUSE_PUBLIC_KEY=pk-lf-...
   LANGFUSE_SECRET_KEY=sk-lf-...
   LANGFUSE_HOST=http://langfuse:3000
   ```
3. Restart the api: `docker-compose restart api`

## Usage

### Trigger the pipeline (no body — uses sample-project brief)

```bash
curl -X POST http://localhost:8000/api/run
```

### Trigger with a custom brief

```bash
curl -X POST http://localhost:8000/api/run \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "My SaaS Platform",
    "brief_doc": "Build a modern SaaS platform with user authentication, subscription billing via Stripe, admin dashboard, REST API, and email notifications."
  }'
```

Response:
```json
{
  "job_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "status": "accepted",
  "message": "Pipeline job ... accepted and running in background."
}
```

### Poll job status

```bash
curl http://localhost:8000/api/planning/status/{job_id}
```

### Get planning for a project

```bash
curl http://localhost:8000/api/planning/{project_name}
```

### List tasks

```bash
curl http://localhost:8000/api/tasks/{planning_id}
```

### Assign a task

```bash
curl -X POST http://localhost:8000/api/tasks/assign \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "task-uuid",
    "user_email": "dev@company.com",
    "role": "dev"
  }'
```

### Get failed pushes

```bash
curl http://localhost:8000/api/tasks/failed/{planning_id}
```

## Development

### Run tests

```bash
pytest tests/ -v --cov=api
```

### Lint and format

```bash
pylint api/ --fail-under=8.0
mypy api/ --strict
black api/ && isort api/
```

### Run locally without Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Start PostgreSQL separately, then:
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

## Configuration Reference

| Variable              | Description                        | Default                    |
|-----------------------|------------------------------------|----------------------------|
| `TICKET_PROVIDER`     | Provider: goodday/jira/linear      | `goodday`                  |
| `GOODDAY_API_KEY`     | GoodDay API key                    | -                          |
| `GOODDAY_PROJECT_ID`  | GoodDay project ID                 | -                          |
| `JIRA_API_KEY`        | Jira API token                     | -                          |
| `JIRA_BASE_URL`       | Jira base URL                      | -                          |
| `JIRA_PROJECT_KEY`    | Jira project key                   | -                          |
| `LINEAR_API_KEY`      | Linear API key                     | -                          |
| `LINEAR_TEAM_ID`      | Linear team ID                     | -                          |
| `DATABASE_URL`        | PostgreSQL connection URL          | `postgresql+asyncpg://...` |
| `LLM_API_KEY`         | LLM provider API key               | -                          |
| `LLM_BASE_URL`        | LLM endpoint base URL              | OpenAI default             |
| `LLM_MODEL_NAME`      | Model identifier                   | `gpt-4o-mini`              |
| `LANGFUSE_PUBLIC_KEY` | Langfuse public key                | -                          |
| `LANGFUSE_SECRET_KEY` | Langfuse secret key                | -                          |
| `LANGFUSE_HOST`       | Langfuse host URL                  | `http://langfuse:3000`     |

## Switching Ticket Providers

Change a single env var — no code changes required:

```dotenv
# Switch to Jira
TICKET_PROVIDER=jira
JIRA_API_KEY=your-api-token
JIRA_BASE_URL=https://your-org.atlassian.net
JIRA_PROJECT_KEY=PROJ
```

## Project Structure

```
AITicketCreator/
├── api/                        # FastAPI application
│   ├── config.py               # Settings with pydantic-settings
│   ├── main.py                 # FastAPI entry point
│   ├── worker.py               # Background pipeline runner
│   ├── agents/                 # LLM agent logic
│   │   ├── llm.py              # ModelRouter wrapper + Langfuse tracing
│   │   ├── planner.py          # Planning agent
│   │   ├── breakdown.py        # Task breakdown agent
│   │   ├── validator.py        # Validation agent
│   │   └── clarify.py          # Clarification agent
│   ├── graph/                  # LangGraph workflow
│   │   ├── state.py            # ProjectState TypedDict
│   │   ├── workflow.py         # Graph construction
│   │   └── nodes/              # Individual workflow nodes
│   ├── providers/              # Ticket provider integrations
│   │   ├── base.py             # Abstract provider interface
│   │   ├── factory.py          # Provider factory
│   │   ├── goodday.py
│   │   ├── jira.py
│   │   └── linear.py
│   ├── services/               # Business logic layer
│   │   ├── db.py               # Database operations
│   │   └── tickets.py          # Ticket push operations
│   ├── routers/                # FastAPI route handlers
│   └── schemas/                # Pydantic request/response models
├── models/                     # LLM model clients
│   ├── router.py               # ModelRouter (OpenAI / Ollama)
│   ├── openai_client.py
│   └── local_client.py
├── db/                         # Database layer
│   ├── models.py               # SQLAlchemy ORM models
│   └── migrations/             # Alembic migrations
├── .claude/agents/             # Claude Agent SDK agent definitions
│   ├── code-writer.md
│   ├── code-reviewer.md
│   └── code-tester.md
├── tests/                      # Test suite
│   ├── unit/
│   └── integration/
├── projects/                   # Project brief files
│   └── sample-project/
│       └── brief.md
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## License

MIT
