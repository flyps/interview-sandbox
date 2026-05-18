Hivemind is a multi-user AI chat console built on FastAPI with a Vite + React frontend.

## Prerequisites

Developers need these installed locally:

- Bun 1.2+ for frontend dependencies and project scripts.
- Python 3.12+ for the FastAPI backend.
- `uv` for backend dependency management.
- Git for normal development workflow.

For e2e tests, Playwright browsers must be installed once:

```bash
bunx playwright install
```

## Architecture

- `backend/app`: FastAPI, SQLAlchemy, SQLite, deterministic LangGraph-shaped assistant orchestration.
- `src/main.tsx`: Vite entry point that mounts the React app.
- `src/components`: React chat UI, project sidebar, model selector, and tool-call widgets.
- `tests/e2e`: Playwright happy path for login, personal chat, project membership, shared chat, streaming, and tool UI.
- `.data/hivemind-sandbox.sqlite`: generated local database.

## Commands

```bash
bun run dev
bun run test   # full test suite, alternatively use `bun run test:backend` or `bun run test:frontend`
bun run build  # production build and typecheck
bun run start  # preview the built Vite app after `bun run build`
```

Backend Python entry points should run through `uv run python -m ...`.
The frontend reads `VITE_API_BASE_URL` from `.env`; it defaults to http://localhost:8000.

## Expected Behavior

- Email plus any non-empty password logs in.
- Personal chats are visible only to the owner.
- Project chats are visible only to project members.
- Deleting a chat also removes its messages, tool calls, and chat-scoped draft estimates.
- The chat path is a LangGraph graph with nodes for context loading, routing, tool calls, mock generation, Anthropic generation, and persistence.
- `mock-fast` streams deterministic responses and can call estimate/history tools.
- `claude-4-6-sonnet` uses Anthropic when `ANTHROPIC_API_KEY` is set. Override the real API model id with `ANTHROPIC_MODEL`.
