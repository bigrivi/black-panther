# Request-scoped transactions: inventory and decision (P3-5)

Status: **inventory only, no behaviour change**. See "Decision" for why the
implementation was deferred (allowed by §P3-5.5 of the refactor prompt).

## 1. How a session is created today

`app/middleware/fastapi_sqlalchemy.py` builds one `AsyncSession` per request:

```python
async with db(commit_on_exit=self.commit_on_exit):
    return await call_next(request)
```

- `SQLAlchemyMiddleware` is registered in `app/registrar.py` with
  `custom_engine=engine` and **`commit_on_exit=False`**, i.e. the middleware
  never commits. It only rolls back when the handler raised
  (`DBSession.__aexit__`), then closes the session.
- `db.session` is a `ContextVar`, so nested `async with db():` blocks (used by
  the log writers and the scheduler task) get their **own** session on top of
  the request one.
- `app/common/depends.py:get_db_session` hands that request session to
  BetterCRUD (`app/extensions/crud.py`), so the CRUD routes and the hand-written
  services share one session — but not one transaction (see §2).

## 2. Every `commit()` / `flush()` in the write paths

### 2.1 BetterCRUD (third-party, `.venv/.../better_crud/service/sqlalchemy/`)

| Line | Method | Business flow | Semantics |
|---|---|---|---|
| `service.py:323` | `crud_create_one` | `POST /api/{module}` | commits unconditionally |
| `service.py:376` | `_create_one_entity` | same | `flush()` so the new id exists for `on_after_create` |
| `service.py:398` | `crud_create_many` | bulk create | commits, rolls back on exception |
| `service.py:513` | `crud_update_one` | `PUT /api/{module}/{id}` | commits **before** `on_after_update` runs |
| `service.py:559` | `crud_recover_one` | undelete | commits |
| `service.py:582` | `_batch_delete` | `DELETE …/bulk` | commits |
| `service.py:603` | `_soft_delete` | `DELETE …/{id}` | commits |

**Conclusion of the source read:** the commit is inside the library method; there
is no flag, hook or config switch to disable it (`BetterCrudGlobalConfig` only
exposes the session factory, which we already point at `db.session`). The only
way to remove it is to override `crud_create_one`, `crud_update_one`,
`_batch_delete`, `_soft_delete` and `crud_recover_one` in `ServiceBase` and
re-implement them. The refactor prompt explicitly forbids that
("不要破坏它的提交语义").

Note also that `crud_update_one` commits *before* `on_after_update`, so any hook
that writes (e.g. `DepartmentService.on_after_update` recalculating the tree)
runs in a **second** transaction.

### 2.2 `app/common/service/base.py` (our own layer)

| Line | Method | Business flow |
|---|---|---|
| `188` | `batch_delete` | hard delete of a list (CRUD bulk delete) |
| `195` | `delete_many` | hard delete by statement (CRUD bulk delete) |
| `202` | `batch_update` | disable/enable, soft delete (`expiry_at`), arbitrary bulk update |
| `228-229` | `delete` | delete one entity (called by `on_after_delete` helpers) |
| `234-235` | `delete_by_id` | same, looked up by id |

Outside a request these are also reached by
`AttachmentFileService.clear_un_used_attachment` (see below), which is driven by
the scheduler, not by a request.

### 2.3 Module services

| Line | Method | Business flow | Notes |
|---|---|---|---|
| `modules/auth/service.py:91` | `login` (bad password) | increments `num_error_login`, locks the account | must persist **even though** the request ends in 400 |
| `modules/auth/service.py:127` | `login` (success) | reset counter, `last_ip`, `last_login_date` | then issues tokens |
| `modules/user/service.py:124-125` | `update_password` | password + `last_pwd_modify_date`, then `revoke_all_tokens` | revoke happens after the commit |
| `modules/role/service.py:39` | `update_role_actions` | replace a role's permissions | single commit at the end, after the validation loop |
| `modules/role/service.py:61` | `add_role_actions` | grant permissions | single commit |
| `modules/role/service.py:82` | `delete_role_actions` | revoke permissions | single commit |
| `modules/role/service.py:106` | `add_user_to_role` | insert `user_role_link` rows | commit only when something was added |
| `modules/role/service.py:128` | `remove_user_for_role` | delete `user_role_link` rows | commit |
| `modules/department/service.py:35` | `on_after_update` | recompute the materialised `path` of the subtree | runs after BetterCRUD already committed the row |
| `modules/attachment_file/service.py:43` | `upload` | store file + insert `attachment_file` row | |
| `modules/attachment_file/service.py:55,66` | `used_attachment` / `discard_attachment` | flip `is_used` | committed only when `auto_commit=True`; otherwise the caller's request ends and the change is lost |
| `modules/login_log/service.py:39` | `LoginLogService.create` | background task after login | opens its **own** `db()` session |
| `modules/operation_log/service.py:25` | `OperationLogService.create` | `OperationLogMiddleware`, after the response | own `db()` session |

### 2.4 Startup / CLI (deliberately outside any request)

| Line | Flow |
|---|---|
| `app/common/security/sync.py:109,119` | `sync_permissions` at startup and from `seed` |
| `app/database/seed.py:57,98,135,171,177` | `python -m app.cli seed` (idempotent, own `SessionLocal`) |
| `app/modules/attachment_file/service.py:69-79` | `clear_un_used_attachment`, scheduled job, own `db()` |

## 3. Why the implementation was not done in this task

1. **BetterCRUD commits mid-request and cannot be disabled** (§2.1). A
   middleware-level "commit on success / rollback on error" would therefore be
   decorative for every CRUD route: the row is already committed by the library
   before the middleware sees the response, and a later failure can no longer
   undo it.
2. **Several writers must persist without a request.** The scheduler cleanup,
   the login/operation log background tasks, the startup permission sync and the
   CLI seed all rely on explicit commits. Dropping the commits from
   `ServiceBase` (as §P3-5.3 asks) would silently lose those writes — the
   scheduler cleanup would delete the files from disk but never mark the rows,
   and *that* is data loss rather than an atomicity improvement.
3. The one flow the prompt names concretely — `update_role_actions` — is
   already atomic: it validates every `action_id` before touching
   `role.actions`, then commits once. The failure window is only the cache
   invalidation that happens *after* the commit (a stale cache, not a partial
   write). A regression test now covers this (`tests/test_transactions.py`).

Per §P3-5.5 of the prompt ("若盘点后发现风险过高 … 只提交盘点文档与结论"),
this task ships the inventory, the BetterCRUD findings and the regression test,
and leaves the transaction model unchanged.

## 4. What a follow-up PR would have to do

If request-level transactions are still wanted later:

1. `SQLAlchemyMiddleware.dispatch`: after `call_next`, `commit()` when
   `response.status_code < 400`, `rollback()` otherwise (the exception path
   already rolls back in `DBSession.__aexit__`).
2. Override the five BetterCRUD write methods in `ServiceBase` to replace their
   `commit()` with `flush()` — this is the part that needs its own review, since
   it changes the library's documented contract and every CRUD route's failure
   behaviour.
3. Keep explicit commits for the non-request writers listed in §2.4 (or wrap
   them in their own `db()` context, which they mostly already do).
4. Make the log writers use the request session when one exists, so an audit row
   never outlives a rolled-back business write.
5. Only then can `update_role_actions`, `add_user_to_role`,
   `DepartmentService.on_after_update` and the attachment `is_used` flag become
   atomic with the rest of the request.
