# Record activity (P5-7)

One timeline per record, merging audit changes and comments. Comments are plain
text; one reply level; soft-deleted comments stay visible as a placeholder.

## API

| Endpoint | Permission | Behaviour |
|---|---|---|
| `GET /api/activity/{module}/{id}?type=&cursor=&limit=` | `{module}:show` | Merged changes + comments, newest first, cursor paging |
| `POST /api/activity/{module}/{id}/comments` | `{module}:comment` | Body ≤ 5000, ≤ 5 own/unused attachments, mentions filtered by permission |
| `PUT /api/activity/comments/{id}` | author | Only inside `COMMENT_EDIT_WINDOW_MINUTES` |
| `DELETE /api/activity/comments/{id}` | author / `activity:moderate` | Soft delete; replies show a placeholder |
| `GET /api/activity/{module}/{id}/mentionable?q=` | `{module}:comment` | ≤ 10 users who may see the record; `q` ≥ 1 |
| `POST /api/notification...` | — | `comment.created` / `comment.mentioned` publish through the outbox |

Rate limit: `COMMENT_RATE_PER_MINUTE` (default 30/min per IP) on create and
mention lookup. Excluded modules come from `ACTIVITY_EXCLUDE` (logs, event, task).

Change entries resolve labels from the list UI schema; `password` and
`custom_data` are reported as redacted ("changed"). Foreign-key display names are
not resolved yet (raw ids are shown).

## Frontend

`registerRecordPanel` adds an "Activity" tab to the generated edit dialog:
timeline (plain text), comment box, delete-by-author is not exposed yet, and the
mention picker/attachments are not wired in the UI (API supports them).

## Known limits

- `mentionable` checks `{module}:show` (role SQL) but not data-scope visibility
  of the specific record; the document asks for both.
- Cursor paging uses the ISO timestamp only; entries sharing a second may shift
  between pages.
- Attachment upload from the panel is not implemented; API accepts existing
  attachment ids.
- Edit/delete buttons in the panel are not rendered yet; the API enforces both.
