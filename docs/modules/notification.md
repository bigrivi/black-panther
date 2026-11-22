# Notification centre (P5-6, core)

In-app notifications driven by the event bus: rules pick recipients, templates
render the text, a delivery ledger keeps at-least-once delivery idempotent.

> Status: in-app notifications, email/Webhook channels (encrypted secrets,
> test endpoint) and the SSE endpoint are implemented. The header bell still
> polls every 30 s; the browser does not consume SSE yet.

## How it works

1. `notify_on_event` subscribes to every event (`@on_event("*")`).
2. Enabled rules matching `event_type` (or `*`) and `entity` are applied.
   `condition` supports `{field, op: eq|in, value}` against the event payload.
3. Recipients come from `recipients.users`, `recipients.roles`, and
   `recipients.dynamic` (`actor`, or any payload key holding a user id, e.g.
   `recipient_id` for password changes).
4. For CRUD entities, a recipient must hold `{entity}:show`; the check is a SQL
   join against role/action/resource rows (active roles only).
5. Preferences disable a channel per user/event unless the rule is `mandatory`.
6. A `notification_delivery` row is inserted per (event, rule, user, channel)
   before the in-app row; a unique constraint makes redelivery a no-op.
7. Templates are rendered by a restricted `{{ variable }}` replacement with an
   allowlist. Unknown expressions render as empty text; no Jinja, no
   expressions. Links must be single-slash site paths (`//` and schemes are
   dropped); titles ≤ 200 and bodies ≤ 2000 characters.

## Defaults

`ensure_defaults` runs as a scheduler start task and inserts (idempotently):

| Template | Rule | Recipients | Channels | Mandatory |
|---|---|---|---|---|
| `task_done` | `task.succeeded` / `task.failed` | the event actor | in-app | no |
| `password_changed` | `auth.password_changed` | `recipient_id` from the payload | in-app + email | yes |
| `comment_mention` | `comment.mentioned` | the `recipients` list from the payload | in-app | no |

`UserService.update_password` publishes `auth.password_changed` (same
transaction) for both self-service and admin resets.

## API

| Endpoint | Behaviour |
|---|---|
| `GET /api/notification?page=&size=&unread=` | Own notifications |
| `GET /api/notification/unread_count` | Unread badge |
| `POST /api/notification/{id}/read` | Mark one (someone else's → 404) |
| `POST /api/notification/read_all` | Mark all own |
| `DELETE /api/notification/{id}` | Delete own |
| `GET/PUT /api/notification/preferences` | In-app channel preferences |

Admin CRUD is registered through dynamic modules:

- `notification_rule` (`notification_rule:list/show/create/edit/delete`)
- `notification_template` (`notification_template:*`)

## Frontend

- Header bell polls `/api/notification/unread_count` and the newest unread rows
  every 30 s; it navigates to the notification list.
- `/notifications` lists all/unread, marks read/all-read and deletes.
- Text is rendered as plain text (no HTML/Markdown).

## Channels

`notification_channel` rows hold `email`/`webhook` configuration. Values whose
key contains `password`, `secret`, `token` or `key` are Fernet-encrypted with
`SECRETS_ENCRYPTION_KEY` (required; creation fails without it) and masked as
`***` in API responses. Rules list channel names; `inapp` writes the row,
`email`/`webhook` enqueue `notify.deliver` (3 attempts).

- Email uses the existing SMTP settings and the per-user hourly cap
  `NOTIFY_EMAIL_RATE_PER_HOUR`.
- Webhooks POST JSON through `app/utils/safe_http.py` (http/https only, no
  internal addresses, no redirects, bounded response).
- `POST /api/notification_channel/{id}/test` sends a test email or webhook.
- Permissions: `notification_channel:list/create/edit/delete/test`.

## SSE

`GET /api/notification/stream` (authenticated) subscribes to Redis
`notify:user:{id}`, emits heartbeats every 15 s, sets `X-Accel-Buffering: no`
and limits concurrent streams per user with `NOTIFY_MAX_STREAMS_PER_USER`.
Over the limit the oldest stream is closed through `notify:control:{id}`
instead of rejecting the new one. Each heartbeat revalidates the token (or PAT)
and the account state, so an expired session or disabled user ends the stream.
Notification creation publishes a small JSON payload after commit, which also
reaches other instances through Redis. The frontend consumes the stream with
1s→30s backoff and keeps a 30 s poll as a fallback.

## Not implemented (follow-up)

1. Localized templates (only `en` is seeded; the renderer always picks `en`).

The browser bell consumes the SSE stream with 1s→30s backoff and keeps the 30s
poll as a fallback. `notification.purge` runs daily at 04:30: it deletes rows
older than `NOTIFICATION_RETENTION_DAYS` (90) and keeps at most 1000 per user
(reading-oldest first). Recipients are filtered by `{entity}:show` **and** the
caller's data scope, so scoped-out rows are never announced. The `/notifications`
page has per-event in-app switches.
