# AITicketCreator

AI-powered multi-agent pipeline that converts plain-text project briefs into structured,
hierarchical tickets (Epic -> Story -> Task) and pushes them directly to your ticket
management system (GoodDay, Jira, or Linear).

## Architecture

```
                     ┌─────────────────────┐
  HTTP :8000         │    FastAPI (api/)    │
  ──────────────────▶│  LangGraph workflow  │
                     │  Background workers  │
                     └────────┬────────────┘
                              │ HTTP /tools/
                     ┌────────▼────────────┐
  SSE  :8001         │   MCP Server        │
                     │  (mcp_server/)      │
                     │  Pure tool layer    │
                     └────────┬────────────┘
                              │ asyncpg
                     ┌────────▼────────────┐
  :5432              │    PostgreSQL        │
                     └─────────────────────┘
                     ┌─────────────────────┐
  :3000              │    Langfuse          │
                     │  Observability       │
                     └─────────────────────┘
```

### Services

| Service     | Port | Description                              |
|-------------|------|------------------------------------------|
| FastAPI     | 8000 | HTTP API + LangGraph orchestration       |
| MCP Server  | 8001 | Pure tool layer, SSE transport           |
| PostgreSQL  | 5432 | Persistent storage                       |
| Nginx       | 80   | Reverse proxy to FastAPI                 |
| Langfuse    | 3000 | AI observability and tracing             |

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

## Prerequisites

- Docker and Docker Compose
- An OpenAI API key (gpt-4o-mini)
- A ticket provider account (GoodDay / Jira / Linear)

## Setup

### 1. Clone and configure

```bash
git clone <repo-url>
cd AITicketCreator
cp .env.example .env
```

Edit `.env` and fill in your actual values:

```dotenv
OPENAI_API_KEY=sk-your-openai-key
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

### 4. Verify services are healthy

```bash
curl http://localhost:8000/health
curl http://localhost:8001/health
```

## Usage

### Trigger the planning pipeline

```bash
curl -X POST http://localhost:8000/api/planning/run \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "My SaaS Platform",
    "brief_doc": "Build a modern SaaS platform with user authentication, subscription billing via Stripe, admin dashboard, REST API, email notifications, and deployment on AWS."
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

### List tasks for a planning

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

### Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### Run tests

```bash
# All tests with coverage
pytest tests/ -v --cov=api --cov=mcp_server

# Unit tests only
pytest tests/unit/ -v

# Integration tests only
pytest tests/integration/ -v
```

### Lint and format

```bash
# Lint
pylint api/ mcp_server/ --fail-under=8.0

# Type check
mypy api/ mcp_server/ --strict

# Format
black api/ mcp_server/ tests/
isort api/ mcp_server/ tests/
```

### Run locally without Docker

```bash
# Start PostgreSQL separately, then:

# Start MCP Server
uvicorn mcp_server.server:mcp --host 0.0.0.0 --port 8001

# Start FastAPI
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

## Configuration Reference

All configuration is done through environment variables (see `.env.example`):

| Variable              | Description                          | Default                         |
|-----------------------|--------------------------------------|---------------------------------|
| `TICKET_PROVIDER`     | Provider: goodday/jira/linear        | `goodday`                       |
| `GOODDAY_API_KEY`     | GoodDay API key                      | -                               |
| `GOODDAY_PROJECT_ID`  | GoodDay project ID                   | -                               |
| `JIRA_API_KEY`        | Jira API token                       | -                               |
| `JIRA_BASE_URL`       | Jira base URL                        | -                               |
| `JIRA_PROJECT_KEY`    | Jira project key                     | -                               |
| `LINEAR_API_KEY`      | Linear API key                       | -                               |
| `LINEAR_TEAM_ID`      | Linear team ID                       | -                               |
| `DATABASE_URL`        | PostgreSQL connection URL            | `postgresql+asyncpg://...`      |
| `OPENAI_API_KEY`      | OpenAI API key                       | -                               |
| `MCP_SERVER_URL`      | MCP server URL for FastAPI           | `http://mcp_server:8001/sse`    |
| `LANGFUSE_PUBLIC_KEY` | Langfuse public key                  | -                               |
| `LANGFUSE_SECRET_KEY` | Langfuse secret key                  | -                               |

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
│   ├── mcp_client.py           # HTTP client for MCP Server
│   ├── worker.py               # Background pipeline runner
│   ├── graph/                  # LangGraph workflow
│   │   ├── state.py            # ProjectState TypedDict
│   │   ├── workflow.py         # Graph construction
│   │   └── nodes/              # Individual workflow nodes
│   ├── routers/                # FastAPI route handlers
│   └── schemas/                # Pydantic request/response models
├── mcp_server/                 # MCP Tool Server
│   ├── config.py               # MCPSettings
│   ├── server.py               # FastMCP server with all tools
│   ├── providers/              # Ticket provider implementations
│   └── tools/                  # Pure tool functions
│       ├── db_tools.py         # Database operations
│       ├── agent_tools.py      # OpenAI agent operations
│       └── ticket_tools.py     # Provider push operations
├── db/                         # Database layer
│   ├── models.py               # SQLAlchemy ORM models
│   └── migrations/             # Alembic migrations
├── tests/                      # Test suite
│   ├── unit/                   # Unit tests
│   └── integration/            # Integration tests
├── nginx/                      # Nginx configuration
├── projects/                   # Project data directory
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## License

MIT
