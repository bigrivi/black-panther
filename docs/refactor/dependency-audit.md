# Dependency audit (P3-6)

Inventory only. **No dependency was upgraded in this task** (the refactor prompt
forbids batch upgrades; each bump needs its own commit and test run).

Commands used:

```bash
cd backend && uvx pip-audit -r requirements.txt
cd frontend && npm audit --registry=https://registry.npmjs.org --json
```

`npm audit` must be pointed at the public registry: the default npmmirror
endpoint answers `[NOT_IMPLEMENTED] /-/npm/v1/security/*`.

## 1. Backend — `pip-audit`

**28 advisories in 4 packages** (was 36 in 6 packages before PyJWT replaced
python-jose in this task).

| Package | Current | Advisories | Fix | Verdict |
|---|---|---|---|---|
| `python-jose` | ~~3.3.0~~ | PYSEC-2024-232/233, 2025-185, 2026-4298 | 3.4.0 | **removed** in this task |
| `python-multipart` | 0.0.9 | PYSEC-2026-1851/1852, 3036/3037/3038/3039/3040 | 0.0.31 | directly fixable |
| `aiomysql` | 0.2.0 | PYSEC-2026-1110 | 0.3.0 | directly fixable |
| `python-dotenv` | 1.0.1 | PYSEC-2026-2270 | 1.2.2 | directly fixable |
| `starlette` | 0.52.1 | PYSEC-2026-161/248/249/2280/2281 | 1.3.1 | **fixed after this audit**: starlette 1.10.0 shipped with FastAPI 0.154.0 |

Notes:

- `python-jose` is gone: `common/security/jwt.py` now imports `PyJWT==2.15.1`,
  and `uv.lock` no longer carries `python-jose`, `ecdsa`, `rsa` or `six`.
  `tests/test_jwt.py` pins the error contract (`Token expired` vs
  `Invalid token`), the P0-4 refresh tests still pass.
- `python-multipart` 0.0.9 → 0.0.31 is a patch-level-range bump used only for
  `UploadFile` parsing; low risk, one test run away.
- `aiomysql` 0.2.0 → 0.3.0 is required for `engine.dispose()` behaviour and the
  test fixture that creates the `*_test` database; needs a full integration run.
- `starlette` 0.52.1 is pinned directly in `requirements.txt`, but FastAPI
  0.135.1 declares only `starlette>=0.46.0` — there is **no 0.x version that
  fixes these advisories**, so the fix means moving to the 1.x line, which
  FastAPI has not been released against. This was the one item that needed a
  human decision; it was approved and done as its own commit (FastAPI 0.154.0 +
  starlette 1.10.0, see `NOTES.md`). Re-running `pip-audit` afterwards leaves
  18 advisories in 3 packages, none of them starlette.
- `python-dotenv` 1.0.1 → 1.2.2 is a 1.x bump; `load_dotenv` is all we use
  (`app/config/settings.py`, `tests/conftest.py`), so it is a safe patch.

## 2. Frontend — `npm audit`

**44 advisories: 5 critical, 28 high, 8 moderate, 3 low.** Almost all of them
are transitive dev/build-tool dependencies; the shipped bundle is only affected
through the entries marked “runtime” below.

### Directly fixable

| Package | Current | Severity | Fix |
|---|---|---|---|
| `vitest` | 2.1.9 | critical | 5.1.1 (semver-major) |
| `vite` | 4.3.1 | high | 7.x via the vitest bump (semver-major) |
| `react-router` | 7.0.2 | high | `npm audit fix` (within 7.x) |

`vitest`/`vite` are test/build tooling that never ships to users, so the risk is
confined to a developer machine; the bump is still a major-version change and
belongs in its own PR with a `npm test` + `npm run build` run.
`react-router` is **runtime** code (every page navigates through it) and the
advisories are XSS/open-redirect/SSR ones — the highest-value fix of the three.

### Resolved after the audit: `@refinedev/simple-rest`

| Package | Severity | Why |
|---|---|---|
| `@refinedev/simple-rest` 5.0.1 | high | pins `query-string` 7, which pulls `decode-uri-component` ≤0.2.2 |
| `decode-uri-component` | high | same chain; only reachable through Refine's REST provider |

`@refinedev/simple-rest` was **runtime** (it was the base of our data provider).
The provider overrode all eight CRUD methods and kept only `getApiUrl`, so the
package was removed instead of waiting for upstream: `getApiUrl` is now a
one-line field, and the two `stringify` calls use a local `URLSearchParams`
helper (`src/providers/data-provider/utils/stringify.ts`). `query-string` and
`decode-uri-component` are no longer installed. Removing the package also
exposed that `axios` had only ever been hoisted through it, so `axios` is now a
declared dependency (see "Undeclared direct imports" below).

### Transitive dev/build tooling (fixable by `npm audit fix`)

`form-data`, `handlebars`, `proxy-addr`, `tinypool`, `axios`, `body-parser`,
`brace-expansion`, `browserslist`, `express`, `fast-uri`, `figlet`, `flatted`,
`glob`, `http-proxy-middleware`, `js-yaml`, `lodash`, `lodash-es`, `minimatch`,
`nanoid`, `path-to-regexp`, `picomatch`, `postcss`, `rollup`, `source-map-js`,
`tmp`, `turbo-stream`, `ws`, `@vitest/mocker`, `ajv`, `esbuild`,
`follow-redirects`, `qs`, `sanitize-html`, `vite-node`, `yaml`, `@babel/core`,
`external-editor`, `inquirer`.

Two of these deserve a note:

- `axios` was **runtime** but undeclared; it resolved only through
  `@refinedev/simple-rest`. It is now declared (`axios ^1.21.1`) after that
  package was removed.
- `sanitize-html`, `follow-redirects` and `qs` are runtime dependencies of the
  Refine/MUI stack.

### Undeclared direct imports

- `src/components/form/elements/date-picker` imports `dayjs`, which is not in
  `package.json`; it resolves because `@refinedev/mui`/MUI date pickers hoist it.
  Still a one-line fix.
- `axios` used to be in this list and is now declared.

## 3. Unused dependencies (report only — do not delete yet)

Verified with `grep -rn` over `app/` and `main.py` (no matches outside the
files named):

| Dependency | Where it is imported | Status |
|---|---|---|
| `aiohttp` | nowhere | unused |
| `sqlalchemy_utils` | nowhere | unused |
| `pandas` | `app/utils/exporter.py` | unused: nothing imports the module |
| `xlsxwriter` | `app/utils/exporter.py` | unused, same reason |
| `pillow` | `app/utils/thumbnail.py` | unused: nothing imports the module |

Also dead but not a dependency question: `app/utils/zip.py`, and the
`ExportField` metadata in `app/common/model/field.py` that only
`app/utils/exporter.py` reads (the docstring there already says it matches
nothing today).

Confirmed **used**: `aiofiles`, `filestorage` (`app/extensions/file_storage.py`),
`user-agents` (`app/utils/request.py`), `stackprinter`
(`app/extensions/logger.py`), `fastapi_events` (`app/registrar.py`),
`fastapi_pagination` (`app/common/service/base.py`), `apscheduler`
(`app/extensions/scheduler.py`).

Removing the five unused ones would shrink the image, but it deletes a
scaffold feature (`exporter`/`thumbnail`) that downstream users may rely on, so
it is left as a recommendation.

## 4. Recommended follow-up order

1. `python-multipart` → 0.0.31 (backend, patch, one test run).
2. `react-router` → latest 7.x (frontend, runtime, `npm audit fix`).
3. `aiomysql` → 0.3.0 (backend, needs the MariaDB integration suite).
4. Declare `dayjs` in `frontend/package.json` (`axios` is already declared).
5. `vitest`/`vite` major bump (frontend, dev tooling, own PR).
6. `starlette` + FastAPI 1.x-line decision (backend, needs a human call).

Item 7 of the original list (`@refinedev/simple-rest`) is done: the package was
removed together with its `query-string` chain.
