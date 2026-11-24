# Record activity (P5-7)

One timeline per record, merging audit changes and comments. Comments are plain
text; one reply level; soft-deleted comments stay visible as a placeholder.

## API

| Endpoint | Permission | Behaviour |
|---|---|---|
| `GET /api/activity/{module}/{id}?type=&cursor=&limit=` | `{module}:show` | Merged changes + comments, newest first, cursor paging |
| `POST /api/activity/{module}/{id}/comments` | `{module}:comment` | Body ≤ 5000, ≤ 5 own/unused attachments, mentions filtered by permission and record visibility |
| `PUT /api/activity/comments/{id}` | author | Only inside `COMMENT_EDIT_WINDOW_MINUTES` |
| `DELETE /api/activity/comments/{id}` | author / `activity:moderate` | Soft delete; replies show a placeholder |
| `GET /api/activity/{module}/{id}/mentionable?q=` | `{module}:comment` | ≤ 10 users who may see the record; `q` ≥ 1 |
| `POST /api/notification...` | — | `comment.created` / `comment.mentioned` publish through the outbox |

Rate limit: `COMMENT_RATE_PER_MINUTE` (default 30/min per user) on create and
mention lookup. Excluded modules come from `ACTIVITY_EXCLUDE` (logs, event, task).

Change entries resolve labels from the list UI schema; `password` and
`custom_data` are reported as redacted ("changed"). Foreign-key fields
(`reference` in the schema) resolve both the old and new ids to the target's
display name in one batch, capped at 100 ids per page; unresolved ids stay raw.

## Frontend

`registerRecordPanel` adds an "Activity" tab to the generated edit dialog:
timeline (plain text), comment box, `@` mention picker, attachment upload,
inline editing inside the edit window and delete for the author/moderator.

## Known limits

- `mentionable` now also checks the recipient's row-level data scope for the
  record (up to 10 candidates, each cached by `load_current_user`).
- Cursor paging uses the ISO timestamp plus the per-table ids; entries sharing a
  second are ordered by id.
