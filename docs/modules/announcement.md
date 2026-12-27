# Announcements (follow-up)

RuoYi-style broadcast notices on top of the notification centre's publish
path. An announcement is content an administrator pushes to everyone, a set
of departments, or picked users; each user tracks their own read state.

## Model

- `sys_announcement`: title, plain-text body, `pinned`, `scope_type`
  (`all|department|users`), `scope_ids` (JSON id list), `publisher_id`.
  Soft delete via `expiry_at`.
- `sys_announcement_read`: one row per opener, unique `(announcement, user)`.

## API

| Endpoint | Permission | Behaviour |
|---|---|---|
| `GET /api/announcement/mine` | authenticated | Visible announcements, pinned first, with `read` flags |
| `GET /api/announcement/unread_count` | authenticated | `{count}` of visible unread items |
| `POST /api/announcement/{id}/read` | authenticated | Idempotent; 404 when not visible |
| `GET /api/announcement` | `announcement:list` | Admin console list (all live rows) |
| `POST /api/announcement` | `announcement:create` | Publishes `announcement.published` through the outbox |
| `PUT /api/announcement/{id}` | `announcement:edit` | Patch, revalidates the scope |
| `DELETE /api/announcement/{id}` | `announcement:delete` | Soft delete |

Visibility is scope filtering, not row data scope: `all` always matches,
`department` matches the caller's `department_id`, `users` matches the
caller's id. Scoped announcements require non-empty `scope_ids`.

## Frontend

`pages/announcements` lists the inbox (admins see the full list), marks rows
read, and hosts the create/edit dialog with scope selection. The scope column
renders through `DictLabel` when a `SYS_ANNOUNCEMENT_SCOPE` dictionary exists.
