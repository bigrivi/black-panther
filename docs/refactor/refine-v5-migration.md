# Refine v5 / React 19 迁移评估（P4-16）

只读评估。**本任务未修改任何依赖、配置或代码**。以下是基于官方迁移指南与本仓库
实际用法得出的结论，供维护者决定是否排期。

## 1. 结论

**建议暂不迁移。**

- 收益是长期维护性（v4 已停止演进、v5 才支持 React 19），当前没有功能需求驱动。
- 迁移面覆盖前端全部 CRUD 页面，但仓库没有任何浏览器级 e2e；`useTable` 包装器与
  自定义 data provider 的分页契约是**类型检查发现不了的静默回归**高危区。
- `@refinedev/mui` 的最新版已到 8.x（迁移指南写的是 7.x），二者 peer 要求不同
  （8.x 强制 `@mui/x-data-grid ^8.24`），需要先做一个版本决策。
- 建议单开 `chore/refine-v5` 分支，在发布稳定版本之后、配合一轮人工回归执行；
  不建议与当前重构混在一起。

建议的触发条件（满足任一即排期）：

1. 需要升级到 React 19；
2. Refine v4 出现无法回避的安全或兼容问题；
3. 新功能依赖只有 v5 才有的 API（目前没有）。

## 2. 评估依据

- 官方指南：<https://refine.dev/core/docs/migration-guide/4x-to-5x/>（2026-11-20 读取）
- 版本与类型事实来自 npm registry 与包内 `.d.ts`，不是记忆：

```bash
npm view @refinedev/core@latest version peerDependencies
npm view @refinedev/mui@latest version peerDependencies
npm pack @refinedev/core@5.0.12 && tar xzf refinedev-core-5.0.12.tgz
```

- 类型核对过的关键结论：`useTable` 返回 `currentPage`/`setCurrentPage`；
  `useCustom` 返回 `{ query, result }`；`useCustomMutation` 无顶层 `isLoading`；
  `useList` 返回 `{ query, result }`；`useCan`、`useGetIdentity`、`useForm`
  （`refineCore.formLoading` 保留）不变；`useHandleNotification` 仍导出且签名不变；
  `useResource`、`useRouterType`、`useRouterContext` 已移除；`ThemedLayoutV2`
  改名为 `ThemedLayout`。

## 3. 版本现状与目标

| 包 | 现在 | v5 生态 | 备注 |
|---|---|---|---|
| `@refinedev/core` | 4.57.9 | 5.0.12 | 必须 `@tanstack/react-query@5` |
| `@tanstack/react-query` | 4.36.1（传递依赖） | ^5.81.5 | 需显式加入 `dependencies` |
| `@refinedev/mui` | 6.1.1 | 7.0.1 或 8.0.2 | 见 §4.1 |
| `@refinedev/react-router` | 1.x | 2.0.4 | 仍要求 `react-router ^7.0.2`，仓库已满足 |
| `@refinedev/react-hook-form` | 4.x | 5.0.4 | 要求 `react-hook-form ^7.57`（仓库 7.6x） |
| `@refinedev/simple-rest` | 已移除 | — | 本仓库只用到 `getApiUrl`，已改为自实现，不再有迁移成本 |
| `@refinedev/kbar` | 1.3.6 | 2.0.1 | 导出名不变 |
| `@refinedev/devtools` | 1.1.32 | 2.0.5 | `src` 未使用；2.x 的 peer 固定 `@refinedev/cli 2.16.52` |
| `react` / `react-dom` | 18.3.1 | 18 或 19 | v5 不强制 React 19 |
| `@mui/material` | 6.4.11 | 6.1.7+ | 两者都兼容现有 MUI 6 |

### 3.1 `@refinedev/mui` 选 7 还是 8

| | 7.0.1 | 8.0.2 |
|---|---|---|
| peer `@refinedev/core` | ^5.0.0 | ^5.0.0 |
| peer `@mui/x-data-grid` | ^7.23.5 | ^8.24.0 |
| 迁移指南 | 对应版本 | 指南发布之后的新 major |
| 本仓库影响 | 新增一个未使用的 peer | 同上，且版本更高 |

仓库只用 `useAutocomplete`、按钮、字段组件、`ThemedLayout`，不使用 DataGrid。
两个版本都能用；建议选 8.x（当前 latest，避免刚迁完就落后一个 major），代价是
多一个不会被使用的 `@mui/x-data-grid` 依赖。若希望安装体积最小，选 7.0.1。

## 4. 命中本仓库的破坏性变更

| 变更 | v5 行为 | 本仓库位置 | 类型检查能否发现 |
|---|---|---|---|
| `Pagination.current` → `currentPage` | data provider 收到 `{ currentPage, pageSize, mode }` | `providers/data-provider/utils/handlePagination.ts` | **不能**（会永远取默认第 1 页） |
| `useTable` 返回 `current`/`setCurrent` | `currentPage`/`setCurrentPage` | `hooks/useTable/index.tsx` | 能 |
| `hasPagination` / `initialCurrent` / `initialPageSize` 等移除 | `pagination: { currentPage, pageSize, mode }` | `hooks/useTable/index.tsx` 与 3 处调用 | 能 |
| `useCustom` 返回 `{ query, result }` | 无顶层 `data` | 6 个文件、6 处调用 | 能 |
| `useCustomMutation` 无顶层 `isLoading` | 用 `mutation.isPending` | 7 个文件 | 能 |
| `useList` 返回 `{ query, result }` | 无顶层 `data` | 5 个文件、6 处调用 | 能 |
| `useDelete` 无顶层 `isLoading` | 用 `mutation.isPending` | `components/delete/index.tsx` | 能 |
| `useLogin` 直接返回 `UseMutationResult` | 无顶层 `isLoading` | `pages/login/index.tsx` | 能 |
| `metaData` → `meta` | 参数改名 | `components/delete/index.tsx`（2 处） | 能 |
| `useResource` 移除 | `useResourceParams` | 4 个文件 | 能 |
| `useNavigation` 移除 | `useGo` / `useBack` | `pages/resources/.../ResourceDropdown.tsx` | 能 |
| `useRouterType` / `useRouterContext` 移除 | 只能用自己的 router | `components/sider/index.tsx` | 能 |
| `useLogout({ v3LegacyAuthProviderCompatible })` 移除 | 直接 `useLogout()` | `components/sider/index.tsx` | 能 |
| `ITreeMenu` → `TreeMenuItem`，`list` 恒为字符串 | 菜单项 `label` 在顶层，`route` 可能为空 | `components/sider/index.tsx` | 部分：`meta.label` 仍能通过类型，但会渲染空菜单 |
| `ThemedLayoutV2` / `ThemedTitleV2` / `RefineThemedLayoutV2*` | 去掉 `V2` | 4 个文件 | 能 |
| `options.useNewQueryKeys` 移除 | 直接删除 | `App.tsx` | 能 |
| Resource `options` → `meta` | — | 已全部使用 `meta`，无需改 | — |
| `useHandleNotification` | 仍存在，签名不变 | 16 处 | 无需改 |

`useCan`（14 处）、`useGetIdentity`、`useInvalidate`、`useAutocomplete`
（`autocompleteProps`/`onSearch` 都在）不受影响；`useForm` 的
`refineCore.formLoading`/`onFinish`/`saveButtonProps` 保留。

## 5. 受影响文件清单

依赖与配置：

- `frontend/package.json`（8 个 Refine 包 + `@tanstack/react-query@5` + 可能的 `@mui/x-data-grid`）
- `frontend/package-lock.json`（重新生成）

数据层（2）：

- `src/providers/data-provider/utils/handlePagination.ts`（`current` → `currentPage`，风险最高的一行）
- `src/providers/data-provider/provider.ts`（`custom` 的 `sort` → `sorters`；`getList` 已正确）

表格与表单（5）：

- `src/hooks/useTable/index.tsx`（`hasPagination` → `pagination.mode`，`current`/`setCurrent` 改名）
- `src/components/crud/hooks/useModuleForm.ts`（`useCustom` → `result.data`，`useResource` → `useResourceParams`）
- `src/components/crud/index.tsx`（`useResource`，3 处）
- `src/components/crud/pages/list/index.tsx`（`useCustom` + `useResource`）
- `src/hooks/useEditForm/index.ts`（类型别名来自 `@refinedev/react-hook-form@5`，预计仅版本）

组件（6）：

- `src/components/delete/index.tsx`（`isLoading`、`metaData`）
- `src/components/change-history/index.tsx`（`useList` + `useResource`）
- `src/components/form/elements/reference-node/index.tsx`（`useList`）
- `src/components/filter/reference-node/index.tsx`（`useList`）
- `src/components/sider/index.tsx`（legacy router 分支、`TreeMenuItem`、`label`）
- `src/components/header/index.tsx`（`RefineThemedLayoutHeaderProps`）

页面（12）：

- `src/pages/login/index.tsx`（`useLogin.isPending`、`useCustom`、`ThemedTitle`）
- `src/pages/profile/{basic-info,password,tokens,sessions}.tsx`（`useCustom`/`useCustomMutation`）
- `src/pages/users/components/{password,org-sider}/index.tsx`（`useCustomMutation` / `useList`）
- `src/pages/policy/list.tsx`（`useList` ×2、`useCustomMutation`）
- `src/pages/jobs/list.tsx`（`useCustom`、`useCustomMutation`、`hasPagination`）
- `src/pages/enums/components/drawer-form/index.tsx`（`formLoading` 不变，预计只查类型）
- `src/pages/resources/list.tsx`、`src/pages/resources/components/list/ResourceDropdown.tsx`
- `src/pages/departments/components/drawer-form/index.tsx`（`useCustom`）

装配（3）：

- `src/App.tsx`（移除 `useNewQueryKeys`，`@refinedev/kbar@2`）
- `src/routes/index.tsx`（`ThemedLayout`）
- `src/theme.ts`（`RefineThemes` 名称不变，验证即可）

合计约 25 个文件、250~400 行改动，其中绝大多数是机械改名。

## 6. 工作量分级

| 级别 | 内容 | 估计 |
|---|---|---|
| S | 依赖升级、`V2` 改名、`metaData`、`useResource`、`useNavigation`、`useNewQueryKeys`、`hasPagination` | 2~3 小时 |
| M | 返回类型重构（`useCustom`/`useCustomMutation`/`useList`/`useDelete`/`useLogin`）约 20 个文件；`useTable` 包装器；sider 重写 | 4~6 小时 |
| L | 浏览器级回归：11 个列表页的筛选/排序/分页/行操作、动态模块表单、权限菜单、`/profile` 五个 tab、登录/登出 | 0.5~1 天（无 e2e，只能手测） |

整体：**1.5~2.5 人日**（含人工回归）。若同时升 React 19，再加 0.5~1 天，
因为 `react-hook-form-mui@7`、MUI 6、Vitest 2 目前只在 React 18 下验证过。

## 7. 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| `handlePagination` 用 `current` | 所有列表页静默停在第 1 页，类型检查不报错 | 迁移后手测每个列表的第 2 页；为 `handlePagination` 补一个单测 |
| 自定义 `useTable` 包装器 | 列筛选/排序/分页的状态同步是我们自己写的，v5 只保证 core 的 `useTable` 无破坏性变更 | 现有 3 个 vitest 只覆盖纯函数，需人工过一遍 4 个使用该 hook 的页面 |
| `useCustom` 语义 | axios 拦截器已解包 `response.data`；v5 的 `result.data` 是 custom 响应的 `data` 字段，容易出现一层套一层的错误 | 逐个核对 6 处调用，尤其是 `schema`、部门树、验证码、profile |
| 菜单渲染 | `TreeMenuItem.meta?.label` 仍能通过类型，但 v5 把 `label` 放到顶层，会渲染空菜单 | 迁移后必须人工看侧边栏与权限过滤 |
| `@mui/x-data-grid` 新增 peer | 安装体积增加；版本与现有 `@mui/x-date-pickers@7` 不一致但互不依赖 | 选 7.x 可避免；选 8.x 时接受一个未使用的包 |
| TanStack Query 5 | `cacheTime`→`gcTime`、`isLoading`→`isPending` 等；仓库没有自定义 QueryClient 配置，风险集中在 Refine 内部 | 只通过公开 hook 使用查询，不改内部默认值 |
| 无 e2e | 上述任何一项都只能靠人工回归发现 | 迁移单独成 PR，附手工回归清单 |

## 8. 迁移步骤

1. 从 `main` 拉 `chore/refine-v5`，先只改 `frontend/package.json` 与锁文件，跑
   `npx tsc --noEmit` 收集完整错误清单（预计 40~60 条），不要边改边猜。
2. 可选：`npx @refinedev/codemod@latest refine4-to-refine5`。官方明确说它覆盖不了
   复杂解构与自定义包装，本仓库的 `hooks/useTable` 与 data provider 必然需要手改；
   建议先手工改这两处，再决定是否用 codemod 处理其余机械改名。
3. 顺序：数据层（`handlePagination`、`custom`）→ `useTable` 包装器 → 返回类型
   （`useCustom`/`useCustomMutation`/`useList`/`useDelete`/`useLogin`）→ `useResource`
   → sider → 布局改名 → `App.tsx`。
4. 每步跑 `npx tsc --noEmit && npm run lint && npm test`，最后 `npm run build`。
5. 人工回归清单：登录/登出、侧边栏（含权限过滤）、每个列表页的第 2 页与排序筛选、
   行删除、动态模块创建/编辑、`/profile` 五个 tab、`/jobs`、`/online-users`、
   `/attachments`、`/audit-logs`、语言切换。
6. 可选的 React 19 升级放在同分支的第二个提交，单独验证。

## 9. 回滚

- 迁移只改前端源码与 `package.json`/锁文件，**不涉及数据库、迁移脚本或 API 契约**。
- 回滚方式：`git revert` 对应提交，或直接把生产环境回退到上一个前端镜像
  （P3-2 后前端是 nginx 静态站点，回退即换镜像）。
- 不需要数据修复；`localStorage` 中 Refine 的表格状态键可能因查询键结构变化而失效，
  用户可以重新筛选，不影响数据。

## 10. 未验证 / 未覆盖

- 未实际安装 v5 并运行，因此上面的错误条数是估算，不是实测。
- 未验证 `@refinedev/mui@8` 与 `material-react-table@3.2.1`、`react-hook-form-mui@7.6`
  的共同工作（三者互不依赖，但都依赖 MUI 6）。
- 未评估 React 19 对现有 25 个 vitest 用例与 `@testing-library/react@16` 的影响。
- 未评估 `@refinedev/devtools@2` 与 `refine dev` CLI 的交互（该包未在 `src` 中使用）。

## 11. 执行记录（2026-12-27）

在 `chore/refine-v5` 分支执行本评估，决议如下：

- `@refinedev/mui` 选 8.0.2（需 `@mui/x-data-grid ^8.24` peer，实际未使用，
  显式加入依赖）；`@refinedev/core` 5.0.12；`react-router` 2.0.4；
  `react-hook-form` 集成 5.0.4；`kbar` 2.0.1；`devtools` 2.0.5，
  其 peer 要求 `@refinedev/cli` 精确 2.16.52；显式加入
  `@tanstack/react-query ^5.81.5`。
- **React 仍为 18、MUI 仍为 6**（v5 与 mui 8 均兼容），React 19 升级后置。
- `npm install` 后 `tsc` 报 66 条错误，全部按 §8 顺序修复至 0；
  其中 §4 的静默回归 `handlePagination.current → currentPage` 已改，
  并新增 `handlePagination.spec.ts` 单测锁定该契约。
- 菜单项标签改用 v5 顶层 `label`（回退 `meta.label`/资源名），
  移除了 legacy router 分支（`useRouterType`/`useRouterContext`/`useTitle`）。
- 验证：`tsc`、`lint`、Vitest 65 passed、`npm run build` 通过；
  未做浏览器级回归（登录、分页第 2 页、排序筛选、侧边栏权限过滤、
  profile 各 tab），上线前需按 §8 清单手测。
- 附带同分支修复：语言包由 XHR 异步加载改为静态打包并移至
  `src/locales/`（消除首屏标签定格为原始 key 的竞态）。

## 12. React 19 / MUI 记录（2026-12-27）

同分支第二阶段升级，结论：

- React 19.3 完成：`react`/`react-dom`/`@types/*` 升至 19，
  `@mui/lab` 钉到 6.0.0-beta.14 正式版（此前解析到的 dev 快照 peer 只允许
  React 18）。源码修复：`JSX.Element` 改为显式类型导入、`useRef` 补初始值、
  `cloneElement` 的元素类型加 `any`。验证：tsc/lint/65 测试/构建全过。
- MUI 停留在 6.5.0（最新 6 线）：`@mui/material`/`@mui/system`/
  `@mui/icons-material` 6.5.0，emotion 11.14。**MUI 7 不能升**：
  `@refinedev/mui` 7.0.1 与 8.0.2 的 peer 都锁定
  `@mui/material ^6.1.7`、`@mui/lab ^6.0.0-beta.14`；
  `@mui/x-charts`/`x-date-pickers`/`x-tree-view` 7.29 与
  `@mui/x-data-grid` 8.29 的 peer 允许 material 6 + React 19。
  MUI 大版本升级需等 Refine 放开 peer，或接受不支持的组合（不做）。
- Vite 4.5 + `@vitejs/plugin-react` 4 保留：React 19 构建正常；
  Vite 6/8 + plugin-react 新线与 Vitest 的组合升级另行排期。
