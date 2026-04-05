# CLAUDE.md - AI Agent Instructions

## Project: AITicketCreator
AI-powered multi-agent pipeline converting project briefs into structured tickets.

## Architecture
- FastAPI (port 8000): HTTP layer + LangGraph orchestration
- MCP Server (port 8001): Pure tools, SSE transport
- PostgreSQL (port 5432): Storage
- Langfuse (port 3000): Observability

## Development Commands
- Start: docker-compose up --build
- Tests: pytest tests/ -v --cov=api --cov=mcp_server
- Lint: pylint api/ mcp_server/ --fail-under=8.0
- Types: mypy api/ mcp_server/ --strict
- Format: black api/ mcp_server/ && isort api/ mcp_server/

## Key Rules
- Zero business logic in routers — only mcp_client.call_tool() calls
- No LangGraph inside MCP Server
- No orchestration in MCP Server — pure tools only
- Type hints on every function
- Docstring on every class and public function
