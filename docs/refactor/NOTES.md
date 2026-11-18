# Refactor Notes

Working log for the refactor driven by `~/Downloads/black-panther-refactor-agent-prompt.md`.
Deviations from the document's assumptions are recorded here as required by §1.6.

## Baseline drift (repo state vs. document, recorded 2026-11-18)

The repository has moved past the reviewed baseline commit `0b3bd69` before this
refactor started. Confirmed differences (all verified by reading current code):

| Document assumption | Current reality | Impact |
|---|---|---|
| BetterCRUD 0.1.9 | better_crud 0.2.5 | Verify hooks/API against 0.2.5, not 0.1.9 |
| SQLModel 0.0.22 locked | sqlmodel 0.0.39 | P2-2 `sqlmodel._compat` situation re-checked before touching |
| FastAPI 0.111 | fastapi 0.135.1 | — |
| Python ≥3.10 | Python 3.12, managed with `uv`, deps in `backend/pyproject.toml` (requirements.txt kept but secondary) | P0-0 dev deps go to pyproject dependency-groups + requirements-dev.txt |
| Backend error messages are zh | Backend error messages are English | Keep English (no mass translation either way) |
| `backend/.env`/`frontend/.env` tracked | Already untracked (commit `7d74776`); `backend/.env.example` exists | P0-1 partially done before start |
| `print(code)` in captcha api | Already removed | P0-2 only needs GETDEL + tests |
| `RequestPermission("role.add_user")` | `role:authorize` already used; `role.add_user` still present (2 sites) | P0-10 continues |
| fastapi-limiter unused | Replaced pre-start by a custom fixed-window limiter `app/common/security/rate_limit.py` with tests, wired to `/api/auth/login` and `/api/auth/captcha` | P0-3 considered satisfied; not reintroducing fastapi-limiter |
| A prior "WIP" working tree | Committed as baseline `2847bda` on branch `refactor/full-refactor` (contains unrelated changes: dependency upgrades, shared/value-types.json, email extension, rate limiter, .github/workflows) | Not attributable to specific doc tasks; kept intact |

## Task notes

- **P0-0**: No Docker daemon available in the working environment. `docker-compose.test.yml`
  is provided, but integration tests are also runnable directly against the local
  MariaDB (3306) / Redis (6379). conftest derives test credentials from `backend/.env`
  and uses a dedicated `<database>_test` database plus Redis db 15, so dev data is
  never touched.
- **P0-3**: implemented pre-start as a custom limiter; kept.
- **P0-8**: `data.sql` remains the seed source (until P3-1); new permission rows are
  appended as INSERTs.
