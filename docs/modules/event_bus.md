# Event bus (P5-1)

Transactional outbox for domain events: audit-driven `entity.created` /
`entity.updated` / `entity.deleted` plus custom events published by services.
Other modules subscribe to react without introducing a message broker.

## How it works

1. `publish(...)` / the audit collector writes one row into `sys_event_outbox`
   **inside the business transaction**. A rollback removes the event.
2. `event_dispatcher` polls the table, claims due rows with
   `SELECT ... FOR UPDATE SKIP LOCKED`, and calls every matching handler.
3. A failed handler moves the event back to `pending` with exponential backoff;
   after `EVENT_MAX_ATTEMPTS` it becomes `failed` and is retried only through
   `POST /api/event_outbox/{id}/retry`.
4. A lease (`locked_until`) lets another instance reclaim events from a crashed
   process. Delivery is at least once, so handlers must be idempotent
   (`event.id` is a stable key).

## Subscribing

```python
from app.modules.event_bus.subscribers import Event, on_event

@on_event("toy.updated", entity="toy")
async def handle(event: Event) -> None:
    ...
```

`on_event("*")` matches every type. Handlers run sequentially per event and are
isolated from each other: one failing handler does not stop the others, but the
event is retried as a whole.

## Publishing custom events

```python
from app.modules.event_bus.events import publish

await publish("toy.exported", entity="toy", entity_id=toy.id, payload={"rows": 12})
```

Called inside a request it uses the middleware session, so it joins the current
transaction. Background jobs must pass their own session. Payload keys matching
`OPERA_LOG_MASK_KEYS` are masked before storage.

## Configuration

| Setting | Default | Meaning |
|---|---|---|
| `EVENT_DISPATCHER_ENABLED` | `true` | Start the in-process polling loop (lifespan) |
| `EVENT_MAX_ATTEMPTS` | `8` | Failures before the event becomes `failed` |
| `EVENT_BATCH_SIZE` | `50` | Events claimed per poll |
| `EVENT_POLL_SECONDS` | `2.0` | Idle poll interval |
| `EVENT_LOCK_SECONDS` | `60` | Lease duration of one claim |
| `EVENT_RETRY_BASE_SECONDS` | `2.0` | Backoff base, capped at 300 s |
| `EVENT_RETENTION_DAYS` | `7` | Delivered events are purged after this window |

## Permissions

| Permission | Use |
|---|---|
| `event:list` | `GET /api/event_outbox` (filter/paginate/sort) |
| `event:retry` | `POST /api/event_outbox/{id}/retry` on `failed` rows |

Both are declared in `module.py` and created by `python -m app.cli
sync-permissions` (or at startup). Grant them to the operator role via the
policy page.

## Scheduled job

`event_bus.purge_done` runs daily at 03:00 and deletes delivered events older
than `EVENT_RETENTION_DAYS`. It can be toggled or run manually from the job
page. The delete is idempotent; the scheduler lock only prevents duplicate work.

## Known limits

- Polling adds up to `EVENT_POLL_SECONDS` latency; there is no push channel.
- Payloads are limited to masked change lists; sensitive fields are replaced by
  `***` (audit already masks them, `publish` masks by key).
- `SKIP LOCKED` needs MariaDB 10.6+ / MySQL 8 / PostgreSQL; SQLite (tests only)
  falls back to a plain claim without cross-process protection.
- Webhook delivery keeps its own path (`webhook/dispatcher.py`) and was not
  migrated onto the outbox. Doing so is a follow-up once webhook rules become
  subscriber events.
