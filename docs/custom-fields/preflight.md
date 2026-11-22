# CF-0 前置检查

核对《Black Panther 运行时自定义字段实施提示词》§2.3 的能力假设。日期：2026-11-20，
分支 `refactor/full-refactor`，HEAD `b71cf51`（另有 P4-7/P4-14/P4-15/simple-rest 未提交改动）。

## 1. 能力清单

| 能力 | 结论 | 证据 |
|---|---|---|
| Alembic 迁移 | **存在** | `backend/alembic.ini`、`backend/migrations/versions/`（最新 `20261120_b2c3d4e5f6a7_data_scope.py`）；`uv run` 下正常 |
| `seed` 命令 | **存在** | `app/cli.py:121`；实现 `app/database/seed.py:147 seed()`，`seed()` 末尾调用 `sync_permissions`（`seed.py:174`） |
| 权限注册表 | **存在** | `app/common/security/permissions.py:20 CUSTOM_PERMISSIONS`、`:38 register_module_permissions`；`app/common/security/sync.py:68 collect_declared_permissions`、`:99 sync_permissions` |
| 启动同步权限 | **存在** | `main.py:39 sync_permissions_on_startup()`（lifespan）；CLI `app/cli.py:120 sync-permissions` |
| UI schema 契约 | **存在** | `app/modules/schema/ui_schema.py:144 build_ui_schema`；`app/modules/schema/api.py:113` 的 `GET /api/schema/{module}?format=ui`（`format=jsonschema` 仍可用）；`app/modules/schema/router.py` 挂在 `/schema` |
| 前端字段类型注册表 | **存在** | `frontend/src/components/schema-form/registry.ts:30 registerFieldType`；`field-types/index.ts` 注册全部内置类型；`field-factory.tsx` 渲染表单；`crud/pages/list/column-factory.tsx` 渲染列 |
| 内置 UI 类型 | **够用** | `text / textarea / password / number / checkbox / switch / select / multiSelect / date / datetime`（`components/schema-form/field-types/{basic,choice,date}.tsx`），覆盖 §3.2 的全部类型 |
| 字段级审计 | **存在（整列）** | `app/modules/audit_log/collector.py` 用 SQLAlchemy session 事件记录每个列的变更；JSON 值经 `_jsonable` 序列化成字符串并截断到 `MAX_VALUE_LENGTH=2000`。`custom_data` 会作为整列记录，无字段级展开 |
| 事件总线 | **存在（基于审计）** | `app/modules/webhook/dispatcher.py`，由审计行 `_queue_event` 驱动 |
| 数据导入 / 导出 | **缺失** | 只有 `app/table_import.py`（从现有表生成模块代码），没有业务数据导入/导出 API。文档 §8 也未要求 |
| PostgreSQL 支持与 CI 矩阵 | **存在** | `.github/workflows/ci.yml` 矩阵 `db: [mysql, postgres]`，镜像 `mariadb:10.11`、`postgres:16-alpine`；本地可用 MariaDB 11.5.2 与 PostgreSQL 16.2 |
| `get_request()` 请求上下文 | **存在** | `app/middleware/request_context.py`（`ContextVar` + `RequestContextMiddleware`） |

Alembic 齐备，**不触发**“缺失即停止”的条件。

## 2. 现有契约与 CF 需求的差异

| 位置 | 现状 | CF 需要 | 处理任务 |
|---|---|---|---|
| `UiSchema.version` | 固定 `UI_SCHEMA_VERSION = 1`（`ui_schema.py:16`） | 响应带实体版本 `schemaVersion` | CF-6 决定：新增字段还是复用 `version` |
| `get_module_ui_schema` | `@lru_cache(maxsize=None)`，键只有 `(module, type)`（`api.py:39`） | 缓存键必须含实体版本 | CF-6 改缓存键或在函数内校验版本 |
| 前端 `UiField` | 只有 `name/type/label/labelKey/description/required/default/readOnly/hideInList/priority/options/reference/searchKey/validation/item`（`interfaces/index.d.ts:163`） | 还要 `source`、`labelI18n`、`config`、`filterable`、`sortable` | CF-6（后端）/ CF-7（前端类型） |
| 列表筛选操作符 | 前端默认发 `$contL` / `$startsL` / `$exclL`（`data-provider/utils/mapOperator.ts`），不是 `$cont` / `$starts` | §3.4 白名单只写了 `$cont` / `$starts` | CF-5 白名单必须包含 `L` 变体，或调整前端映射 |
| `CurrentUser.roles` | `list[RolePublicWithoutActions] = None`；`RolePublicWithoutActions.id` 是 `int \| None`（`modules/user/models.py:111`、`modules/role/models.py:37`） | `visible_keys` 读 `roles[*].id` | CF-4 需处理 `None` 与可选 id |
| `toy` 模型 | 无 `custom_data`、无 `__custom_fields_entity__` | `CustomFieldsMixin` | CF-1 |
| 列筛选 / 排序字段来源 | `accessorKey: field.searchKey ?? field.name`；排序取列 `id`（`useTable`），筛选取 `filter.field` | 点路径 `custom_data.<key>` | CF-4/CF-5/CF-7 |

## 3. 既有审计/事件对 `custom_data` 的影响

- 审计按**列**记录：`custom_data` 整列以 JSON 字符串进入 `changes`，`old`/`new` 各一份，
  超过 2000 字符截断。符合 CF-3 “整列差异即可”的要求。
- Webhook 事件由审计行派生，因此自定义字段变更会自动产生 `toy.updated` 类事件。
- `sensitive` 字段（§3.2）目前没有现成的按字段掩码机制：审计的掩码只按列名
  （`SENSITIVE_FIELDS`）匹配。CF-3 若要“敏感字段只记录已变更”，需要在审计采集之外
  单独处理，属于额外改动；本文档复述这一点，供实现时决策。

## 4. 结论

能力齐备，可以进入 CF-1。数据库矩阵与适配方式见
[`spike-report.md`](./spike-report.md)；与提示词假设不一致之处见
[`NOTES.md`](./NOTES.md)。
