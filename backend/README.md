# BlackPanther - Backend

## Technology Stack
- ⚡ [**FastAPI**](https://fastapi.tiangolo.com) for the Python API.
- ✒️ [BetterCRUD](https://github.com/bigrivi/better_crud) Quickly implement CRUD functions
- 🧰 [SQLModel](https://sqlmodel.tiangolo.com) for the Python SQL database interactions (ORM).
- 🔍 [Pydantic](https://docs.pydantic.dev), used by FastAPI, for the data validation and settings management.

## Project Advantages
- 🎤 Fully Async: Leverages Python's async capabilities for non-blocking database operations.
- 🎷 Scalable project directory structure
- 👜 Module pluggable

## Requirements
- **Python:** Version 3.12 (matches the `backend/.venv` created with `uv`).
- **Redis server**
- **Database**: MariaDB/MySQL or PostgreSQL (both are exercised by the test suite); other SQLAlchemy databases work too

## Getting Started

1. Install dependencies
```bash
uv venv --python 3.12 .venv
VIRTUAL_ENV="$PWD/.venv" uv pip install -r requirements.txt
```

2. Create the schema and the base data
```bash
uv run alembic upgrade head
INITIAL_ADMIN_PASSWORD='<at least 8 characters>' uv run python -m app.cli seed
```
`seed` creates the base enums, parameters, the `admin` role with every declared
permission, the `admin` account, the default dashboard and the sidebar menu
tree (`sys_menu`). It is idempotent: running it again creates
nothing and never overwrites an existing user or password. The account has no
`last_pwd_modify_date`, so the first login is flagged `is_first_login`.

3. Copy **.env.example** to **.env** and fill in real values (`TOKEN_SECRET_KEY` is required; use at least 32 random characters in prod). See `app/config/settings.py` for all options.

4. Start the development server
```bash
uv run dev
```
This runs uvicorn with `--reload-dir app` and
`--timeout-graceful-shutdown 5`: without a bound, an open notification SSE
stream (any logged-in tab) blocks every reload's graceful shutdown forever,
leaving the port bound but unresponsive.

## CLI

```bash
uv run python -m app.cli sync-permissions   # insert resource/action rows for declared permissions
uv run python -m app.cli seed               # create base data + admin account (needs INITIAL_ADMIN_PASSWORD)
uv run python -m app.cli gen module blog --fields "title:text,done:switch,owner:reference(user)"
```

`gen module` writes `app/modules/<name>/{models,service,api,router,__init__}.py` in the
shape of the `toy` example and refuses to overwrite an existing directory. Supported
field types: `text`, `textarea`, `switch`, `checkbox`, `number`, `date`, `datetime`,
and `reference(<module>)` (which adds the `<name>_id` column, the relationship and the
joined public field). After generating, run `sync-permissions`, grant `<name>:*` to
the roles that need it, and add labels to `frontend/src/locales/{en,zh}.json`.

## Deployment
For details, see Deploying [FastAPI](https://fastapi.tiangolo.com/deployment/)

## License

MIT
