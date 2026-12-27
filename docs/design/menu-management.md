# 菜单管理（Menu Management）设计

状态：**草案，待人工决策**。本文档只做设计，不含实现代码（P4-6）。
实现需在本设计确认后另立任务。

## 1. 目标与非目标

目标：给出「菜单由谁定义、存在哪里、如何与权限和动态模块共存」的可选方案，
并说清每种方案的成本与风险，供人工选型。

非目标：本任务不实现菜单管理页面，不改变现有菜单行为，不引入新的前端状态库。

## 2. 现状（已读代码确认）

### 2.1 后端：`Resource` 只是权限分组

- `backend/app/modules/resource/models.py:10` 的 `ResourceBase` 只有
  `name`、`key`、`description`；`Resource` 另有 `BaseMixin` 的
  `id/valid_state/created_at/updated_at/expiry_at` 和 `actions` 关系。
  **没有** `parent_id/path/icon/order/hidden/type`。
- 行不是手写的：`app/common/security/sync.py:112` 由
  `collect_declared_permissions()` 逐 feature 创建
  `Resource(name=feature, key=feature)`，再由 `Action` 承载
  `resource:action`（P1-1）。`key` 目前就是 CRUD feature 名（如 `user`、
  `toy`），不是菜单 ID。
- 运行时权限由「角色 → Action」合并成 `CurrentUser.permissions`
  （`app/modules/user/service.py:111`），前端只认 `resource:action` 字符串。
- 系统模块清单在 `app/config/settings.py:207` 的 `SYSTEM_MODULES`：
  这些模块有手写前端页面，`GET /api/schema`（`app/modules/schema/api.py:84`）
  不会返回它们。
- `GET /api/schema` 只返回「当前用户持有 `<module>:list` 且不在
  `SYSTEM_MODULES`」的模块，`module` 是 feature 名，`name` 取自
  `Resource.name`（当前等于 feature，除非管理员改过）。

### 2.2 前端：菜单与路由都在代码里

- `frontend/src/resources.tsx:7` 的 `SYSTEM_RESOURCES(t)` 硬编码了
  dashboard、system_manager 分组及其 16 个子项、`profile`（`meta.hide`）。
  每项显式给出 `list/create/edit/show` 路径，路径与 feature 名并不总相同
  （`user` → `/users`，`login_log` → `/login-logs`）。
- `frontend/src/resources.tsx:171` 的 `resources()` =
  静态 `base` + `mergeResources(business, declared)`。
  `frontend/src/modules/merge.ts:39` 的规则：
  - 名字与后端业务模块相同的前端资源**替换**生成项；
  - 新名字**追加**；
  - 基础里已有的名字**忽略**；
  - 有业务模块时追加合成分组 `business_modules`。
- 菜单树完全由 Refine 的 `useMenu` 从 `resources` 推导：
  `meta.parent` 组树，`meta.label` 作标题，`meta.icon` 作图标，
  `meta.hide` 隐藏（`frontend/src/components/sider/index.tsx:80,100` 用
  `CanAccess` 包住每项，按 `resource:list` 过滤）。
- 菜单可见性 = `useAccessControlProvider` 的
  `permissions.includes("${resource}:${action}")`；
  `business_modules` 被特判为无条件放行
  （`frontend/src/hooks/useAccessControlProvider/index.ts`）。
- 路由是独立硬编码的：`frontend/src/routes/index.tsx` 列出系统页，
  日志页由 `src/modules/logs` 贡献，动态模块走 `/:resource` 兜底；
  业务模块页面本身仍由通用 `List/Create/Edit` 组件渲染。
- 图标是编译期 import 的 MUI 组件（`<Settings />`），不是字符串。
- i18n：系统项用 `menus.*` 键；动态模块用 `<module>.title` 约定，
  缺键时回退 `Resource.name`；模块自己的词条由
  `src/modules/<name>/index.ts` 的 `locales` 注入（P4-10）。

### 2.3 由此得到的约束

1. 菜单的**显示元数据**（父子、顺序、图标、隐藏、标题）与
   **可导航性**（路由组件、路径）是两件事。把前者放数据库容易，
   把后者放数据库等于让数据库决定加载哪个前端组件，本设计不采用。
2. `Resource.key` 是权限资源名，被 `role/action` 授权和 `/api/schema`
   引用；若把它同时当菜单 ID，重命名/删除会影响授权历史。
3. 分组项（`system_manager`、`business_modules`）没有自己的页面。
   当前 `business_modules` 在前端被特判放行；`system_manager` 与
   `dashboard` 在代码里没有对应的 `resource:action` 行（`SYSTEM_MODULES`
   只是排除清单，`sync_permissions` 不为其建 Action）。**新装数据库里
   这些分组能否显示取决于是否还存在历史授权行，这一点需要在真实环境确认。**
   任何后端驱动菜单都必须显式决定「分组如何授权」。

## 3. 方案 A：保持前端定义菜单，只让动态模块自动出现

即当前实现（P1-3 + P4-10），不新增能力。

| 维度 | 影响 |
| --- | --- |
| 权限模型 | 不变。菜单可见性继续由 `resource:list` 决定。 |
| 动态模块 | 已解决：`module:list` 控制 `/api/schema`，前端合并生成项；模块可用自己的 `resources` 覆盖标题/路径/父级。 |
| i18n | 系统项 `menus.*`；模块项 `<module>.title`，由模块 `locales` 提供。 |
| 图标 | 系统项在代码中 import；模块可在自己的 `resources` 里提供 `meta.icon`，否则无图标。 |
| 迁移成本 | 零。 |
| 管理能力 | 管理员**不能**改菜单：改名、排序、隐藏、换图标都要发版。 |
| 风险 | 菜单与 feature 名、路径的对应关系分散在 `resources.tsx`、`routes/index.tsx`、`merge.ts`，新增系统页要改三处（动态模块不受影响）。 |

适用：菜单不需要运营配置；接受「加菜单 = 改前端」。

## 4. 方案 B：后端驱动菜单（扩展 `Resource`）

给 `Resource` 增加菜单元数据，前端从 `GET /user/me/menus` 生成 `resources`。

### 4.1 概念模型

`Resource` 增加（列名仅为建议）：

| 列 | 语义 |
| --- | --- |
| `type` | `directory` / `menu`；`directory` 只分组，不要求页面 |
| `parent_id` | 自关联外键，形成树；根为空 |
| `path` | 菜单指向的前端路径；`directory` 为空 |
| `icon` | 图标名（受控枚举），不是组件路径 |
| `order` | 同级排序，升序 |
| `hidden` | 不在侧栏显示，但路由可达（如 `profile`） |
| `label_key` | i18n 键；留空时回退 `name` |

`key` 继续作为权限资源名（`resource:action` 的前半段）；菜单 ID 就用
`key`，但需要新增唯一约束，且规定「重命名只改 `name`，不改 `key`」。
一种更干净的变体是**单独的表** `menu(id, resource_key, parent_id, ...)`，
与 `Resource` 一对一/一对零，避免权限行被迫携带菜单元数据；代价是
多一张表和一次 join。方案 B 的其余讨论对两种建模都成立。

### 4.2 接口与前端

- 新接口 `GET /api/user/me/menus`：按当前用户权限过滤，返回扁平或嵌套项，
  含 `key/type/parentKey/path/icon/order/labelKey/hidden`。
- 前端用返回值替换 `SYSTEM_RESOURCES + business_modules` 的生成部分；
  `dashboard` 也可入库（`type=menu`，无权限要求）。
- **路由组件仍在前端**：`path` 只用于导航；未知 `path` 渲染 404，
  路由表（哪个 path 对应哪个组件）继续由 `routes/index.tsx` 与模块 `routes`
  提供。数据库不能指定任意组件，否则等于远程代码加载。
- 业务模块的生成项（P4-10）可作为菜单行由种子写入；前端模块的
  `resources` 覆盖规则保留为「显示层覆盖」，优先级高于后端行。

### 4.3 各维度影响

| 维度 | 影响 |
| --- | --- |
| 权限模型 | 菜单与权限解耦成「显示树」和「授权集合」。分组需要显式规则：给 `directory` 一个「登录即可见」的判定（类似现在 `business_modules` 的特判），或为其生成 `:list` 权限并默认授予所有角色。按钮级权限（`create/edit/delete`）不受影响。 |
| 动态模块 | `/api/schema` 可保留（只负责字段 schema），菜单改由 me/menus 返回；也可合并。模块删除后菜单行残留，但用户已无 `module:list`，会被权限过滤隐藏；需要定期清理或标记失效。`module.py` 可声明默认父级/排序/图标，种子按 key 只增不改。 |
| i18n | 存 `label_key` 而不是文案，翻译仍在 locale 文件；管理员自定义名称（非键）无法自动翻译，只能单语或让管理员为每种语言各填一列（不建议）。动态模块继续用 `<module>.title` 约定。 |
| 图标 | 存受控图标名，前端维护 `name → MUI 组件` 注册表；未知名字回退默认图标。不要允许任意 import 路径（打包体积、路径注入）。 |
| 迁移成本 | 最大：加列/加表 + 数据迁移（把 `resources.tsx` 的 16 项和路径回填）+ 删除前端静态清单 + 路由表仍需保留 + 新增管理页与测试。旧库的 `system_manager` 等分组需要补行。 |
| 管理能力 | 最强：菜单 CRUD 可直接复用现有 `resource` 页面（加菜单元数据字段后，P2 的动态表单即可编辑）。 |

### 4.4 需要额外定义的行为

- 删除/停用（`expiry_at` 软删）父节点时，子节点如何处理（级联隐藏/上移）。
- 防止 `parent_id` 成环。
- `order` 冲突时的稳定次序。
- 菜单 `path` 与 `routes` 实际路径不一致时以谁为准（建议以路由表为准，
  菜单只做导航入口）。

## 5. 方案 C：混合（系统页面静态，业务模块后端驱动）

系统页（user/role/position/department/resource/policy/enum/parameter/日志/
在线用户/附件/任务）继续由 `resources.tsx` 静态定义；**只有业务模块**的
菜单元数据由后端/模块提供。

### 5.1 形态

- 后端 `GET /api/schema` 的每项增加可选菜单字段：
  `parent`（缺省 `business_modules`）、`order`、`hidden`、`labelKey`
  （缺省 `<module>.title`）、`icon`（受控名）。
- 数据来源优先 `module.py` 的菜单声明，其次 `Resource` 上的可选列；
  P4-10 的前端模块 `resources` 仍然可以覆盖（显示层最后一道）。
- 分组 `business_modules` 保持前端静态，并继续在权限提供器中特判放行。
- 系统分组与子项完全保持现状，零迁移。

### 5.2 各维度影响

| 维度 | 影响 |
| --- | --- |
| 权限模型 | 不变：静态项继续走 `resource:list` 特判/授权；业务项继续 `module:list`。不用决定「分组如何授权」，因为分组仍是静态项。 |
| 动态模块 | 直接受益：模块可声明排序、图标、隐藏；删除目录即消失（`/api/schema` 不再返回），不会产生跨库残留。 |
| i18n | 后端只给 `labelKey`，文案由模块 `locales` 提供；回退规则与现在一致。 |
| 图标 | 模块声明受控图标名，前端注册表解析；或继续由模块 `resources` 直接给组件（更简单，但仅前端模块能设）。 |
| 迁移成本 | 小：`/api/schema` 响应加字段（向后兼容），`ModuleSpec` 加可选菜单声明，前端合并时读取；不需要数据库迁移。 |
| 管理能力 | 中：管理员不能改菜单顺序/名称，除非先把元数据落到 `Resource` 列；这可以做为后续增量（C → B 的一部分），不影响系统页。 |

### 5.3 与 A 的区别

A 的模块菜单完全由前端模块代码决定（模块要带 `index.ts` 才有标题/图标）；
C 允许**只有后端**的模块（例如用 `import-table` 生成的模块）也获得正确的
排序/图标/父级，不需要手写前端文件。这是 C 的主要价值。

## 6. 方案对比

| 维度 | A：纯前端 | B：全部后端 | C：混合 |
| --- | --- | --- | --- |
| 权限模型改动 | 无 | 需新增分组授权规则与菜单/权限边界 | 无 |
| 动态模块 | 已生效；纯后端模块无标题/图标 | 需种子与清理策略 | 纯后端模块也能有菜单元数据 |
| i18n | 代码键 | 键存库，自定义文案不可译 | 键由模块提供 |
| 图标 | 代码 import | 受控图标名注册表 | 模块声明或前端覆盖 |
| 路由组件 | 代码 | 仍在代码（数据库只存 path） | 代码 |
| 迁移成本 | 0 | 高（表结构、回填、管理页、测试） | 低（响应字段+可选声明） |
| 管理员可配 | 否 | 是 | 部分（取决于是否落库） |
| 失败模式 | 菜单散落在三处文件 | 库中 path 与代码路由漂移；模块删除后残留行 | 系统与业务两套规则，需要文档说明 |

**建议**：若近期没有「运营人员改菜单」的明确需求，选 **A**；
若希望纯后端模块也有可排序、可设图标的菜单，选 **C**；
只有在「非开发人员必须在线改菜单」成为硬需求时，才付 B 的成本。
B 可以分两步走：先落库元数据但前端仍以代码路由为准（C + 管理页），
再放开给管理员编辑。

## 7. 需要人工决策的问题

1. 菜单管理是否是产品需求？如果需要，使用者是谁（超管、运营、租户管理员）？
2. 菜单是**全局一份**，还是按角色/租户不同？后者会把菜单变成授权的一部分，
   成本显著上升。
3. 分组节点如何授权：沿用 `business_modules` 式的无条件放行，还是生成
   `directory:list` 并默认授予所有角色？
4. 菜单与权限资源是否继续一对一？若允许「一个权限资源对多个菜单」
   （不同入口）或「有菜单无权限」，需要独立表。
5. 菜单标题只存 i18n 键（不可自由改名），还是允许自由文本（不可翻译）？
6. 图标采用受控枚举，还是允许上传图片/SVG？上传会引入文件存储与 XSS 面。
7. 是否接受「数据库只存 path，路由组件仍在前端」这一边界？
8. 存量升级：是否把当前 `resources.tsx` 回填为菜单行？回填后以哪边为准？
9. 动态模块被删除后，其菜单行是立即清除、软删，还是保留并靠权限隐藏？
10. `system_manager`/`dashboard` 当前缺少 `:list` 权限行的现象是否符合预期？
    需要在真实部署库确认，再决定分组授权方案。

## 8. 若继续推进需要改动的文件（预估，非本次实现）

- 方案 B：`backend/app/modules/resource/models.py`、新迁移、
  `sync_permissions`（回填/建菜单行）、`user` 或新模块的 `me/menus` 接口、
  `frontend/src/resources.tsx`（改为读取接口）、`routes/index.tsx`
  （路由表仍保留）、图标注册表、菜单管理页与测试。
- 方案 C：`backend/app/module_spec.py`（可选菜单声明）、
  `backend/app/modules/schema/api.py`（响应字段）、
  `frontend/src/modules/{registry,merge}.ts`、`resources.tsx` 的合并顺序、
  文档与测试；无数据库迁移。
