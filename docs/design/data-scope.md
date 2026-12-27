# 数据权限（Data Scope）设计

状态：**APPROVED**（2026-11-20，人工确认）。第 8 节的六个问题已按
「全部采纳文档推荐」拍板，决策记录见 §8。实现任务 P4-7 依此文档执行。

## 1. 目标

给现有 RBAC 增加行级数据范围控制，四个档位（国内 admin 的常见约定）：

| 档位 | 语义 |
|---|---|
| `ALL` | 全部数据 |
| `DEPARTMENT_AND_BELOW` | 本部门及所有下级部门 |
| `DEPARTMENT` | 仅本部门 |
| `SELF` | 仅本人创建的数据 |

范围挂在**角色**上（不是用户上），因为现有权限模型就是 `角色 → 动作`；
用户的数据范围由其所拥有的角色合并得到。

非目标：字段级权限、跨租户隔离、审批流。这些不在本次范围（§11）。

## 2. 现状与注入点（已读代码确认）

### 2.1 现有权限模型

- `Role`（`app/modules/role/models.py`）只持有 `actions`（`RoleActionLink` 多对多）。
  没有数据范围字段。
- `CurrentUser`（`app/modules/user/models.py`）有 `permissions: list[str]`、
  `roles: list[RolePublicWithoutActions]`、`department_id`。**没有** `department.path`。
- 部门树已存在：`Department.path` 形如 `,1,3,`，`DepartmentService.get_descendants()`
  用 `path LIKE '<path>%'` 取子树。

### 2.2 两条查询路径（关键事实）

当前代码里存在**两条互不相交**的查询构造路径，只改一处会漏掉一半入口：

1. **CRUD 路由**（`/api/toy` 等，由 better_crud 生成）走
   `better_crud/service/sqlalchemy/service.py::_build_query`。
   只有 `crud_get_many` 用它。
2. **应用内辅助方法**（`app/common/service/base.py::ServiceBase.build_query`）
   被 `get_list` / `get_paginated_list` / `get_one` 使用，调用方是
   `role/service.py`、`user/service.py`、`department/service.py`、
   `attachment_file/service.py`、`middleware/operation_log.py` 等。
   注意这个方法名没有下划线，**不是**对 better_crud 的重写。

### 2.3 详情 / 更新 / 删除不走任何 query builder

better_crud 的 `_get()`（`service.py:584`）直接
`db_session.get(self.entity, id, options=...)`，绕开 `_build_query`。
而 `crud_get_one`、`_update_one_entity`、`crud_delete_many`、`crud_recover_one`
**全部**经由 `_get()`。

结论：**只在 `_build_query` 里加条件，只能保护列表**；详情、更新、删除、恢复
仍然可以按 id 越权访问。这是本设计最重要的一条约束，也是文档 §P1-4 中
「如何同时覆盖列表、详情、更新、删除」的实际答案——必须额外覆写 `_get`。

### 2.4 better_crud 自带的两个候选钩子

- `query.filters` / `GetQuerySearch(query_filter)`：只能拼 `search` 字典，
  支持 `$eq`/`$in` 等操作符，**不能**表达「部门子树」这种子查询，且同样只作用于
  `get_many`。不适合。
- `auth.filter_`（`request.state.auth_filter`）：同上，仅列表，且是 search 字典。
- `auth.persist`（`request.state.auth_persist`）：在 `_create_one_entity` 里
  合并进 `model_data`（`service.py:342`），**只作用于创建**。适合用来盖
  `created_by` / `department_id` 归属戳。

## 3. 数据模型方案

### 3.1 角色上的范围枚举

```python
class DataScope(IntNameEnum):      # 与现有 IntNameEnum 一致，落库为 int
    ALL = 1, "all"
    DEPARTMENT_AND_BELOW = 2, "department_and_below"
    DEPARTMENT = 3, "department"
    SELF = 4, "self"
```

`Role.data_scope: DataScope = Field(default=DataScope.SELF)`。

默认取最严的 `SELF` 而不是 `ALL`：新角色默认最小权限，符合 P0-8 已确立的
fail-closed 原则。**这一条需要人工确认**，因为存量角色的行为会因此改变（见 §6）。

### 3.2 业务表的归属列

```python
class OwnedMixin(SQLModel):
    created_by: int | None = Field(default=None, sa_type=BIGINT,
                                   foreign_key="user.id", index=True)
    department_id: int | None = Field(default=None, sa_type=BIGINT,
                                      foreign_key="department.id", index=True)
```

需要 `SELF` 的表混入 `OwnedMixin`；需要按部门过滤的表至少要 `department_id`。
`created_by` 与 `department_id` 分开存而不是靠 `User.department_id` 反查：
用户换部门后，历史数据仍应归属创建时的部门，否则审计语义会漂移。

`toy` 已经有业务语义的 `department_id`（`ToyBase`），迁移时不要重复加列。

### 3.3 用户自身的范围解析

用户的「有效范围」= 其全部有效角色 `data_scope` 的并集（见 §4）。
`SELF` 需要 `user.id`；`DEPARTMENT*` 需要该用户部门的 `path`。
`CurrentUser` 目前没有 `path`，两个选项：

- (a) 把 `department_path` 加进 `CurrentUser` 投影（`UserService.get_current_user_data`
  已经 joinedload 了 `roles`，再加一个 `Department` join 即可），随 P1-2 的用户缓存一起走。
- (b) 每次查询时用标量子查询取 path。

推荐 (a)：省一次往返，且缓存失效机制已就绪。

## 4. 多角色合并规则

取**并集**（越宽越好），与现有 `permissions` 的合并方式一致
（`UserService.get_current_user_data` 对 roles 的 actions 取 `set` 并集）。

条件展开为 OR：

```
scope_conditions = []
if any(role.data_scope == ALL):        # 短路，不再拼其他条件
    return None
if DEPARTMENT_AND_BELOW in scopes:
    scope_conditions.append(entity.department_id.in_(
        select(Department.id).where(Department.path.like(user_dept_path + "%"))))
if DEPARTMENT in scopes:
    scope_conditions.append(entity.department_id == user.department_id)
if SELF in scopes:
    scope_conditions.append(entity.created_by == user.id)
```

若 `scope_conditions` 为空（用户无有效角色，或该角色对当前资源无 `list` 权限），
**返回恒假条件**，而不是放行。同样遵循 fail-closed。

边界：用户 `department_id` 为 `NULL` 时，`DEPARTMENT*` 两档无法成立（部门条件直接
跳过），只剩 `SELF`；若该用户也没有 `SELF`，结果就是恒假。这符合预期，但需要一条
测试固定住，避免实现时误写成 `department_id IS NULL` 匹配。

`is_superuser` 的处理见 §8 第 3 条。注意：当前代码里 `is_superuser` 只在
`User`/`UserBase` 上声明（`app/modules/user/models.py:42`），**没有任何一处读取它**
——RBAC 也不看它。所以引入「超级用户绕过范围」是新增行为，不是保持现状。

## 5. 查询注入点设计

### 5.1 单一条件构造函数

在 `app/common/security/data_scope.py` 提供：

```python
def data_scope_condition(
    entity: type,
    request: Request,
    owner_field: str = "created_by",
) -> ColumnElement | None
```

返回 `None` 表示不过滤（`ALL` 或 `is_superuser`）。返回 `false()` 表示拒绝一切。
不依赖 `db.session`，只用 `request.user` + `Department` 子查询。

`owner_field` 存在的原因是日志表用 `user_id` 而不是 `created_by`
（`OperationLogBase.user_id` / `LoginLogBase.user_id`）。归属列名由每个 Service 覆写
一个类属性 `scope_owner_field = "created_by"` 指定，默认值即 `created_by`。

### 5.2 三处接线

1. `ServiceBase._build_query`（覆写 better_crud 版本）：在 `stmt.where(*conds)` 前
   `conds.append(condition)`。覆盖列表。
2. `ServiceBase._get`（覆写）：把 `db_session.get` 换成
   `select(entity).where(pk == id, condition)`。覆盖详情、更新、删除、恢复——
   因为这四者都经由 `_get`。找不到时保持现有 `NotFoundError` / `None` 语义，
   让越权与不存在返回同一个 404，不泄露记录是否存在。
3. `ServiceBase.build_query`（应用内辅助方法）：**这一处要谨慎**。它不只服务于
   HTTP 入口，还被这些内部逻辑使用：

   | 调用方 | 用途 |
   |---|---|
   | `department/service.py:40` `get_descendants` | 部门树改父节点时批量改 path |
   | `department/api.py:45` | 部门树接口 |
   | `role/service.py:93,116` | 角色下用户列表 |
   | `attachment_file/service.py:71` | 清理未引用附件 |

   直接在这里加条件会让「部门树维护」「角色成员管理」跟着被过滤。
   推荐给它和 `get_list` / `get_paginated_list` / `get_one` 增加显式的
   `scope: bool = True` 参数，上述内部调用点显式传 `scope=False`，
   并逐个复核（每处都要能说清为什么可以不受约束）。
   若复核成本过高，退而只做 1 与 2，第 3 条留待实现时按调用点判断——
   但那样 `get_list` 就成了绕过范围的后门，必须在 docstring 里写清楚。

三处都调用同一个 `data_scope_condition()`，避免规则分叉。

### 5.3 内部调用必须绕过

`ServiceBase.get()`（`app/common/service/base.py:42`，走 `db.session.get`）是**应用内部**
用的第 4 条路径，被登录（`auth/service.py`）、操作日志回填
（`middleware/operation_log.py:122`）、角色授权（`role/service.py`）使用。
它必须**保持不过滤**：登录时还没有「当前用户」，若给它加范围条件会直接打死登录。

因此边界要划清楚：

- 对外（HTTP → CRUD 路由）经过 `_build_query` / `_get`，受范围约束。
- 对内（Python 调用 `ServiceBase.get` / `get_list` 等）默认不受约束，
  由调用方自己负责。

这条边界必须写进 docstring，否则后来者会以为 `get()` 是安全的读接口。

### 5.4 归属戳写入

创建时用 better_crud 的 `auth.persist`：

```python
auth={"persist": lambda request: {
    "created_by": request.user.id,
    "department_id": request.user.department_id,
}}
```

只在 `_create_one_entity` 生效（`service.py:342`），正好对应需要的地方。
`crud_update_one` 不经过该分支，因此归属列不会被客户端改写——这正是想要的行为，
但**需要一条测试锁住**：更新请求里带 `created_by` 必须被忽略。

## 6. 对现有模块的影响与迁移

| 模块 | 影响 |
|---|---|
| `role` | 新增 `data_scope` 列；角色表单 / 列表增加一个下拉 |
| `user` / `department` / `position` / `resource` / `parameter` / `enum` | 系统模块，**不**加 `OwnedMixin`，不参与范围过滤（它们本身就是权限配置面） |
| `toy` | 已有 `department_id`，只需补 `created_by`，作为验证样例 |
| `login_log` / `operation_log` | 已有 `user_id` 列（`app/modules/*/models.py`），可直接按 `SELF` 过滤；但它们只有 `only: ["get_many"]`，走 `crud_get_many`，`_build_query` 一处即可覆盖 |
| 前端 | 角色表单多一个字段；动态模块页面无需改动（过滤在服务端） |

迁移步骤（手工 SQL，放 `backend/migrations/`，与现有约定一致）：

1. `ALTER TABLE role ADD COLUMN data_scope INT NOT NULL DEFAULT 4;`
2. 存量角色回填：**必须显式决定**。若沿用默认值 4（`SELF`），所有存量角色会突然
   只能看到自己创建的数据。可行做法是先回填 `1`（`ALL`）保持现状，再让管理员
   逐个收紧。推荐后者。
3. 业务表加 `created_by` / `department_id`，回填 `created_by` 用「未知」策略：
   存量行 `created_by` 为 `NULL` 时，`SELF` 条件需要额外放行 `NULL`，否则老数据
   对所有人不可见。**这是必须人工拍板的点**（§8）。

## 7. 备选方案与取舍

### 方案 A（推荐）：服务层条件注入

即 §5：`_build_query` + `_get` + `build_query` 三处注入同一条件函数。

- 优点：覆盖所有 CRUD 动词；规则集中在一处；不依赖 better_crud 未来版本。
- 缺点：需要覆写 `_get`，属于对第三方库内部方法的依赖；升级 better_crud 时
  需复核签名（当前 0.2.5，`_get(id, db_session, options)`）。

### 方案 B：只做列表过滤（用 better_crud `auth.filter_`）

- 优点：零覆写，纯配置。
- 缺点：**不安全**。详情、更新、删除仍可按 id 越权。只能作为「UI 层面减少噪音」
  的手段，不能当作权限边界。若采用，必须同时把详情/更新/删除的 id 校验挪到
  业务层手工做，实际工作量更大。

### 方案 C：每张业务表各写一个 scoped repository

- 优点：显式，无魔法，容易读。
- 缺点：与现有 `ServiceBase` 继承体系冲突，等于放弃 better_crud 的 CRUD 生成；
  新增模块要重复实现。与「写一个 Model 就得到完整页面」的产品目标相悖。

### 方案 D：数据库层（MariaDB 无 RLS）

MariaDB 没有 PostgreSQL 的 row-level security；用视图模拟需要为每个用户/角色
建视图，不可行。排除。

**结论**：选 A。B 只能作为补充，C 与项目方向冲突。

## 8. 人工决策记录（已批准）

批准日期 2026-11-20，六个问题全部采纳文档推荐：

1. **存量角色的默认范围**：`Role.data_scope` 列默认 `SELF`（新角色 fail-closed）；
   迁移时把存量角色显式回填为 `ALL`，保持升级瞬间行为不变，再由管理员逐个收紧。
2. **`created_by IS NULL` 的存量数据**：仅 `ALL`（或超级用户）可见，不使用
   `created_by IS NULL` 放行。一次性回填脚本作为运维手段记录在
   `docs/refactor/NOTES.md`，不放进常规迁移。
3. **`is_superuser`**：绕过数据范围，但不绕过审计。注意这是新增行为：代码里此前
   没有任何地方读取该字段。
4. **日志模块**：纳入范围控制。`login_log` / `operation_log` 以 `user_id` 作为归属列，
   没有部门列，因此只受 `SELF` 档位约束。
5. **范围粒度**：只做「角色 × 资源」。动作级范围留到有真实需求时再评估。
6. **写入校验**：非 `ALL` 的 `department_id` 一律由服务端用当前用户的部门覆盖；
   只有 `ALL` 才允许请求体指定。`created_by` 始终由服务端写入。

实现时对本文档的两处细化（均记入 `NOTES.md`）：

- 是否参与范围控制由**模型**声明（`OwnedMixin` 设置类属性），而不是每个 Service
  手写属性，这样「继承 `OwnedMixin` 即自动生效」（P4-7 要求 5）无需额外接线。
- 归属列名默认 `created_by`，日志模型覆写为 `user_id`；模型没有
  `department_id` 时，部门两档条件直接跳过，不报错。
