# Phase 5 preflight (P5-0)

Read-only check of the capabilities listed in
`~/Documents/ai/black-panther-phase5-modules-agent-prompt.md` §2.3, the facts in
§2.2 / §8, and the current test baseline. Recorded 2026-11-21; no feature code
was written for this task.

## 1. Capability matrix

| # | Capability | Status | Evidence |
|---|---|---|---|
| C1 | Default-deny RBAC, `AllowAuthenticated`, route audit | present | `backend/app/common/security/rbac.py` (`rbac` fails closed when no permission string); `permission.py:AllowAuthenticated`; `backend/tests/test_route_audit.py` (4 tests) |
| C2 | User/role state checks, `revoke_all_tokens` | present | `backend/app/modules/user/service.py:72` `revoke_all_tokens`; called on disable/role change; `tests/test_user_cache.py::test_cached_inactive_state_is_rejected`; `tests/test_token_refresh.py`, `tests/test_pat.py` |
| C3 | Sensitive-field masking + `OPERA_LOG_MASK_KEYS` | present | `backend/app/middleware/operation_log.py:36` `mask_operation_args` (recursive, depth 10, key-based); `backend/app/config/settings.py:260` |
| C4 | Permission registry + startup sync + CLI | present | `backend/app/common/security/sync.py:128` `sync_permissions_on_startup`, called from `main.py:39`; `python -m app.cli sync-permissions` (`backend/app/cli.py:120`) |
| C5 | UI schema v1 + snapshot tests | present | `backend/app/modules/schema/ui_schema.py:144` `build_ui_schema`; `GET /api/schema/{module}?format=ui` (`schema/api.py:109`); `tests/test_ui_schema.py` |
| C6 | Frontend field type + module override registries | present | `frontend/src/components/schema-form/registry.ts` (`registerFieldType`); `frontend/src/components/crud/overrides` (`registerModuleOverride`, applied in `modules/register.ts:20`) |
| C7 | Alembic + `seed` CLI | present | `backend/alembic.ini`; `python -m app.cli seed` (`app/cli.py:121`); `backend/migrations/versions/` (23 revisions) |
| C8 | pytest scaffold + CI | present | `backend/tests/conftest.py` (44 test files); `.github/workflows/ci.yml` (backend lint+pytest, frontend tsc+lint+vitest+build, docker) |
| C9 | `sys_audit_log` + `before_flush` capture | present | `backend/app/modules/audit_log/collector.py:225` `_before_flush`; migration `20261119_c4f7a1e93b58_audit_log_table.py`; `tests/test_audit_log.py` |
| C10 | Module package convention | present (backend + frontend) | `backend/app/module_spec.py:ModuleSpec` (permissions, seed, depends_on); `frontend/src/modules/registry.ts:AppModule` + `import.meta.glob`; `src/modules/register.ts` |
| C11 | Storage abstraction | present | `backend/app/extensions/file_storage.py:59` `StorageBackend`, `LocalStorage`, `S3Storage` |
| C12 | Scheduler distributed lock + `sys_job` | present | `backend/app/extensions/scheduler.py` `AsyncIOScheduler` + Redis lock per run; `sys_job` / `sys_job_log` models and migration |
| C13 | Data scope | present | `backend/app/common/model/mixin.py:47` `OwnedMixin`; `common/security/data_scope.py:49` `data_scope_condition`; `tests/test_data_scope.py` |
| C14 | PostgreSQL + CI matrix | present | `.github/workflows/ci.yml:15` `matrix.db: [mysql, postgres]` |
| C15 | PAT + Webhook with SSRF protection | partial | `api_token` module, `webhook` module (migration `20261120_a1b2c3d4e5f6`), tests `test_pat.py` / `test_webhook.py`; SSRF checks live only inside `app/modules/webhook/dispatcher.py:146` (`_is_blocked`, `_ensure_safe_url`), there is **no** reusable `app/utils/safe_http.py` |
| C16 | Profile page | present | `frontend/src/routes/index.tsx:138` `/profile`; `src/pages/profile/` |

Additional capability present outside §2.3: runtime custom fields CF-1..CF-3
(`backend/app/modules/custom_field/`, `custom_data` on `toy`,
`visible_keys` / `system_context` in `custom_field/visibility.py`), but CF-4
(read-path stripping) and later tasks are **not** done. §6 of the Phase 5
document therefore applies to export/search/dashboard/activity read paths, and
the modules must call `visible_keys` themselves; Public DTOs still expose raw
`custom_data`.

## 2. Test baseline

| Command | Result | Duration |
|---|---|---|
| `backend`: `.venv/bin/python -m pytest -q` (MariaDB 11.5.2) | 360 passed, 7 skipped | 89.9 s |
| `backend` with `TEST_DATABASE_URL` (PostgreSQL 16.2) | 360 passed, 7 skipped | 80.4 s |
| `frontend`: `npm test` (Vitest) | 10 files / 34 tests passed | 1.4 s |
| `frontend`: `npm run build` (`tsc` + Refine/Vite) | passed; pre-existing >500 kB chunk warning | 20.0 s |

### 2.1 Backend result

- MariaDB 11.5.2 (`blackpanther_test`, Redis db 15): `rc=0`, 360 passed,
  7 skipped in 89.9 s.
- The 7 skips are the CF-0 JSON spike tests
  (`tests/spike_custom_fields/`), which only run when `CF_SPIKE_DATABASE_URL`
  is set.
- PostgreSQL 16.2 (`photinia_scope_test`, local socket cluster): `rc=0`,
  360 passed, 7 skipped in 80.4 s.

## 3. §2.2 / §8 fact check

| # | Document claim | Current code | Verdict |
|---|---|---|---|
| V1 | Soft delete via `expiry_at = now()`; nothing sets a future time | `ServiceBase.batch_logic_delete` sets `now()` (`base.py:523`); no future-dated writes found | still true |
| V2 | BetterCRUD has `allow_include_deleted`, default off | present in installed better_crud 0.2.5 | still true |
| V3 | `get_paginated_list` passes `include_deleted=True`; BetterCRUD behaviour to confirm | `base.py:474` passes `include_deleted=True`, and `build_query` skips the `expiry_at` filter when `include_deleted` is true → that helper returns deleted rows. Only caller: `user/api.py:148` for login logs (a log list) | **differs from the expected "ordinary list hides deleted" assumption**; general CRUD list doesn't use this helper, but the login-log endpoint shows deleted rows. P5-4 must test both paths |
| V4 | `utils/exporter.py` has no callers; requirements has no `xlsxwriter`/`openpyxl` | no importers (only a docstring mention in `common/model/field.py`); but `pandas==2.3.3` and `xlsxwriter==3.2.0` **are** declared in `backend/pyproject.toml` and `requirements.txt`; `openpyxl` absent | **partially wrong**: dependency declaration exists, no caller exists. P5-5 removes the module and may drop the two deps |
| V5 | `GetQuerySearch` / `GetQuerySorts` exist | `better_crud/depends.py:16` and `:44` | still true (currently unused by app code) |
| V6 | `RequestContextMiddleware` is `BaseHTTPMiddleware`; `get_request()` exists | `middleware/request_context.py` | still true |
| V7 | `get_model_field` has no whitelist (raw `getattr`) | `ServiceBase.get_model_field` (`base.py:397`) now calls `_assert_queryable_field` (CF-S: column/relationship whitelist + denylist) before delegating | **no longer true**; dashboard/export/search still need their own field allowlist because CF-S only covers query filters/sorts |
| V8 | In-process `AsyncIOScheduler` via decorator | `extensions/scheduler.py:59` | still true |
| V9 | No chart or drag-layout library in `package.json` | none of `@mui/x-charts`, dnd libraries present | still true |
| V10 | BetterCRUD hooks (`on_before_*`, `on_after_*`) | implemented and used by `resource`, `user`, `department`, `role`, `custom_field` | still true |
| V11 | Audit table has `entity, entity_id, action, actor_id, actor_type, changes, trace_id, created_at` | plus `actor_name`, `token_name` (`audit_log/models.py`) | true, more columns than listed |

## 4. Blocking analysis

- Required capabilities C1–C10 are all present; nothing blocks the Phase 5
  tasks outright.
- C15's missing reusable `safe_http` does **not** block P5-6: the SSRF logic in
  `webhook/dispatcher.py` can be extracted into `app/utils/safe_http.py` as the
  first step of P5-6, keeping behaviour and tests.
- P5-4 depends on the "deleted rows never appear in ordinary lists" guarantee;
  the V3 discrepancy means this needs a test before building the recycle bin.
- P5-5 needs `openpyxl` + `defusedxml` (documented allowed additions) and must
  not build on `utils/exporter.py`.
- P5-1/P5-2/P5-6/P5-7 rely on hooks and services that exist; no dependency is
  missing.
- Frontend extension points (P5-3) do not exist yet, which is expected: P5-3 is
  the task that adds them. P5-4..P5-9 must not start before P5-3 unless they
  accept duplicated page edits.

## 5. Conclusion

**可以开始。** Build order per §4: P5-3 → P5-1 → P5-2 → P5-4 → P5-5 → P5-6 →
P5-7 → P5-8 → P5-9. Before P5-4, add the ordinary-list/soft-delete regression
test described in §3 (V3).
