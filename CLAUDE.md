# CLAUDE.md - AI Agent Instructions

## Project: AITicketCreator
AI-powered multi-agent pipeline converting project briefs into structured tickets.

## Architecture
- FastAPI (port 8000): HTTP layer + LangGraph orchestration
- PostgreSQL (port 5432): Storage
- ClickHouse (port 8123): Langfuse analytics backend
- Langfuse (port 3000): LLM observability and tracing

## Development Commands
- Start: docker-compose up --build
- Migrations: docker-compose exec api alembic upgrade head
- Tests: pytest tests/ -v --cov=api
- Lint: pylint api/ --fail-under=8.0
- Types: mypy api/ --strict
- Format: black api/ && isort api/

## Key Rules
- Zero business logic in routers — call services/agents directly
- All LLM calls go through api/agents/llm.py (call_llm)
- All DB operations go through api/services/db.py
- All ticket pushes go through api/services/tickets.py
- LangGraph nodes live in api/graph/nodes/ — no business logic, just orchestration
- Type hints on every function
- Docstring on every class and public function
