# AGENTS.md

Guidance for AI coding agents working in this repository.

## Project Structure

```ini
backend/            # FastAPI + SQLModel + BetterCRUD API (see backend/AGENTS.md)
frontend/           # React + Refine + MUI admin UI (see frontend/AGENTS.md)
resources/          # README images
```

## Commands

```bash
# Backend (run inside backend/)
uv run dev        # start dev server
uv run check      # ruff lint + format check
uv run test       # pytest

# Frontend (run inside frontend/)
npm run dev       # vite dev server
npm run build     # production build
```

## Conventions

- Python: PEP 8, 88-char lines, snake_case; format and lint with `uv run ruff format . && uv run ruff check .`; fix or acknowledge all `uv run check` findings before finishing a task.
- New backend features follow the module anatomy in `backend/AGENTS.md` (models / router / api / service).
- Do not edit generated frontend pages for dynamic modules; they are rendered from backend `value_type` field metadata.
- Commits: English messages, imperative mood. Do not commit `.env`, credentials, or commented-out code.

## Docs

- Backend rules: `backend/AGENTS.md`, backend details: `backend/README.md`
- Frontend rules: `frontend/AGENTS.md`, frontend details: `frontend/README.md`
- Field metadata / dynamic module reference: see `README.md` section "Dynamic module support"

## Skills

Project-specific how-to guides live in `.agents/skills/<name>/SKILL.md` and are plain
Markdown (harness-agnostic). Read the relevant one before doing the matching task:

- `add-value-type` — adding a new UI value_type to the dynamic module system
