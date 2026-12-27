# Task queue (P5-2)

Database-backed background jobs with progress, cooperative cancellation,
bounded retries and downloadable result files. No broker, no Celery.

## Registering a task

```python
from pydantic import BaseModel
from app.modules.task_queue.registry import task

class ExportParams(BaseModel):
    module: str

@task("export.module", params_model=ExportParams, max_attempts=1, timeout=1800)
async def run_export(ctx, params: ExportParams) -> dict:
    await ctx.progress(10, "querying")
    if ctx.cancel_requested():
        raise TaskCanceled()
    rows = await ctx.run_blocking(build_workbook, params.module)
    return await ctx.save_result(rows, "xlsx")
```

- `params_model` validates the payload before the row is queued.
- `ctx.progress(value, message)` persists 0–100; from an executor thread use
  `ctx.progress_threadsafe(...)`.
- `ctx.run_blocking(fn, *args)` keeps CPU/blocking library work off the loop.
- `ctx.cancel_requested()` is refreshed by the worker's lease renewal (a few
  seconds); a task that does not poll cannot be stopped early.
- Returning a dict stores it in `result`; `ctx.save_result` adds `file_key`,
  `file_name` and `extension` for the download endpoint.

## Workers

- Embedded (default): `TASK_WORKER_EMBEDDED=true` starts `TASK_CONCURRENCY`
  loops in the web process at startup.
- Standalone: `python -m app.cli worker` (same concurrency setting).
- Claiming uses `FOR UPDATE SKIP LOCKED`; two processes never run the same row.
- A running task renews `locked_until` every `TASK_LOCK_SECONDS / 3`. A crashed
  process is reclaimed once the lease expires; if the attempts are exhausted the
  row becomes `failed`.
- Failures retry up to the task's `max_attempts`; the task is otherwise marked
  failed with the exception text. Timeouts cancel the coroutine and fail it.
- Finishing publishes `task.succeeded` / `task.failed` on the event bus, so the
  notification centre can react.

## API

| Endpoint | Behaviour |
|---|---|
| `GET /api/task?page=&size=&status=` | Own tasks; `task:list_all` reads everyone's |
| `GET /api/task/{id}` | Own task; someone else's is a 404 |
| `POST /api/task/{id}/cancel` | Owner, or `task:cancel_all`; queued rows cancel immediately, running rows get the cooperative flag |
| `GET /api/task/{id}/result` | Creator only; streams the stored result file |

Enqueueing is a service call (`TaskService().enqueue(...)`), not a public route:
modules decide their own permissions and parameters.

## Limits and settings

| Setting | Default | Meaning |
|---|---|---|
| `TASK_WORKER_EMBEDDED` | `true` | Run loops inside the app process |
| `TASK_CONCURRENCY` | `2` | Loops per worker process |
| `TASK_PER_USER_LIMIT` | `3` | Active (queued + running) tasks per user → 429 |
| `TASK_POLL_SECONDS` | `2.0` | Idle poll interval |
| `TASK_LOCK_SECONDS` | `60` | Lease duration |
| `TASK_RESULT_RETENTION_HOURS` | `24` | Result files removed after this window |

`task_queue.purge_results` runs daily at 04:00 and deletes expired result files.

## Frontend

The header bell polls `/api/task` every 2 s while a task is active (one initial
load plus 10 s idle polling otherwise). The popover lists status, progress,
errors, cancel and download actions. Result downloads use an authenticated blob
request.

## Permissions

| Permission | Use |
|---|---|
| `task:list_all` | See every user's tasks |
| `task:cancel_all` | Cancel tasks owned by others |

Both are declared in `module.py`; grant them via the policy page.

## Known limits

- Cooperative cancellation only: a task that never checks the flag runs to the
  end (the UI keeps showing `running`).
- Result files live until the retention job; a task's row remains after the file
  is gone and the download then returns 404.
- The worker and the web process must share the same database and storage
  backend; there is no separate result store.
