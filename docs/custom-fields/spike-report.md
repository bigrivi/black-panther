# CF-0 验证 spike 报告

日期：2026-11-20。spike 代码：`backend/tests/spike_custom_fields/`，默认 **skip**，
只有设置 `CF_SPIKE_DATABASE_URL` 才会执行。未写入正式功能代码。

实测环境：

| 数据库 | 版本 | 说明 |
|---|---|---|
| MariaDB | 11.5.2（Homebrew，本地 `blackpanther_test`） | CI 是 `mariadb:10.11`，本次未在 10.11 上重复执行 |
| PostgreSQL | 16.2（本地 socket 实例 `photinia_scope_test`） | CI 是 `postgres:16-alpine` |
| MySQL 8 | **未实测** | 本机没有 MySQL 8，Docker daemon 不可用；CI 矩阵也只有 MariaDB |

复现命令：

```bash
cd backend
CF_SPIKE_DATABASE_URL='mysql+aiomysql://bp_test:bp_test_local@127.0.0.1:3306/blackpanther_test' \
  .venv/bin/python -m pytest tests/spike_custom_fields -q -p no:cacheprovider
CF_SPIKE_DATABASE_URL='postgresql+asyncpg://postgres@/photinia_scope_test?host=...' \
  .venv/bin/python -m pytest tests/spike_custom_fields -q -p no:cacheprovider
```

结果：MariaDB 7 passed，PostgreSQL 7 passed；`test_request_serializer.py`（不需要数据库）
2 passed。

## 1. BetterCRUD 调用链

源码：`backend/.venv/lib/python3.12/site-packages/better_crud/service/sqlalchemy/service.py`。

### 1.1 列表（筛选与排序）

```
crud_get_many (:265)
  -> _build_query (:222)
       -> create_search_condition (:137)
            -> create_search_field_object_condition (:86)
                 -> get_model_field(field, joins) (:732)
                 -> build_query_expression(model_field, operator, value) (:664)
       -> prepare_order (:68)
            -> get_model_field(field, joins) (:732)
            -> field.asc() / field.desc()
```

- `get_model_field` 先把字段名按 `.` 拆开；有点号就按**关系路径**查 `relationships`，
  没点号才 `getattr(entity, field)`。所以 `custom_data.priority` 必须先在
  `ServiceBase.get_model_field` 拦截，否则报 `InvalidFieldException` 或解析成关系。
- 三个方法都是实例方法：`ServiceBase` 覆盖 `get_model_field` /
  `build_query_expression` / `prepare_order` 即可（CF-5 的三个点）。
- `s` 参数解码后的值**全是字符串**；`$in` / `$between` 用 `value.split(",")`
  （F3 成立）。`$cont` 用 `like('%{}%')`，不转义（F4 成立）。
- 项目现有 `ServiceBase._build_query` 会在 `super()` 之后追加数据范围条件（P4-7），
  自定义字段的覆盖不影响它。

### 1.2 创建

```
crud_create_one (:310)
  -> _create_one_entity (:326)
       -> on_before_create(model, background_tasks=...) (:334)
       -> model.model_dump(exclude_unset=True)
       -> if extra_data: model_data.update(extra_data)
       -> request.state.auth_persist / params_filter 覆盖
       -> entity = self.entity(**model_data)
       -> db_session.add(entity); await db_session.flush()
       -> on_after_create(entity, model=..., background_tasks=...) (:377)
  -> await db_session.commit() (:322)
```

- `on_before_create` 的签名是 `(model, background_tasks=None) -> dict | None`；
  返回的字典会合并进写入数据，**这是注入 `custom_data` 的干净位置**。
- 钩子在同一个 session、同一个事务内，commit 在钩子之后。

### 1.3 更新

```
crud_update_one (:405)
  -> _update_one_entity (:424)
       -> entity = await self._get(id, db_session, options=...)   # 实体已加载
       -> on_before_update(entity, model, background_tasks=...) (:449)
       -> model_data.update(extra_data) if extra_data
       -> 对每个 key setattr(entity, key, value)
       -> db_session.add(entity)                                  # 未 flush
  -> await db_session.commit() (:418)
  -> on_after_update(entity, model=..., background_tasks=...) (:421)
```

- 更新时**实体已加载**，`on_before_update` 能拿到旧值；但 BetterCRUD 的 `_get`
  不带 `FOR UPDATE`。CF-3 的行锁需要在钩子里用 `db.session` 显式执行
  `select(...).with_for_update()`（`get_db_session` 产出的就是 `db.session`，
  `app/common/depends.py`）。
- 钩子返回的 `extra_data` 会覆盖同名的 `model_data`，可用于“根据旧值算新值”。

### 1.4 响应序列化

- `serialize={"base": ToyPublic}` → `get_serialize_model`（`helper.py:139`）按路由取
  模型，`get_one`/`get_many` 缺省回落到 `base`。
- `factory.py:471` 把它包成
  `ResponseModel[Union[Page[ToyPublic], list[ToyPublic]]]`（列表）。
- FastAPI 在请求处理链内完成序列化；实测 `field_serializer` 里调用 `get_request()`
  能拿到当前 `Request`，单条与列表都一样；无请求上下文时返回空字典（默认拒绝）。
  验证见 `tests/spike_custom_fields/test_request_serializer.py`。
- 结论：CF-4 用 `field_serializer("custom_data")` 剥键可行，且能覆盖列表/详情/创建
  响应。嵌套引用中的 `ToyPublic` 也会走同一个序列化器。

## 2. 数据库行为矩阵

spike 用一个独立 `MetaData` 的 `SpikeRow(id, text_plain, custom_data JSON)`，并实现了
CF-5 三个覆盖点的缩微版本（`JsonField` + `SpikeService`）。

| 验证项 | MariaDB 11.5 | PostgreSQL 16 | MySQL 8 |
|---|---|---|---|
| 文本 `$eq` / `$in` | 可，**大小写不敏感** | 可，**大小写敏感**（与普通列一致） | 未实测 |
| 文本 `$starts` / `$cont` | 可，大小写不敏感 | 可，大小写敏感 | 未实测 |
| `$contL` / `$startsL`（前端实际发送） | 可 | 可（需 `lower()`） | 未实测 |
| 中文 | 可 | 可 | 未实测 |
| emoji | **需适配**：见 §2.1 | 可 | 未实测 |
| `%` / `_` 转义 | 可：`LIKE ... ESCAPE '\'` | 同左 | 未实测 |
| 数字 `$gt` / `$gte` / `$between` / `$in` | 可（传字符串也能比较） | 可，但**参数必须先转 float**；传字符串报 `operator does not exist: double precision > character varying` | 未实测 |
| 布尔 `$eq true/false` | **需按 JSON 文本比较**：`as_boolean()` 的 CASE 对缺失键落到 `false` | 可：`as_boolean()` / `is_()` | 未实测 |
| 日期 `YYYY-MM-DD` 字符串比较 | 可 | 可 | 未实测 |
| UTC ISO datetime 字符串比较 | 可 | 可 | 未实测 |
| `$isnull`：键缺失 / JSON null / 整列为 NULL | 可，用文本表达式 `.is_(None)` 得到 `[6,7]`（列 NULL、JSON null）与 `[1..6]`（键缺失） | 同左 | 未实测 |
| `col["k"].is_(None)` | **只匹配键缺失**，不匹配 JSON null | 匹配两者 | 未实测 |
| 排序 NULL 位置（默认） | ASC：NULL 在前；DESC：NULL 在后 | ASC：NULL 在后；DESC：NULL 在前 | 未实测 |
| 排序前置 `expr.is_(None)` | ASC/DESC 都变成 NULL 在后，与 PG 一致 | 一致 | 未实测 |
| 特殊键名（引号 / `$` / 点号） | 引号键名查不到；`$`、点号可以 | 三者都可以 | 未实测 |

### 2.1 MariaDB 的两个坑（必须写进 CF-5）

1. **`JSON_UNQUOTE` 返回 utf8mb3，吞掉 4 字节字符。**
   `custom_data` 列本身是 `longtext utf8mb4_bin`，存进去的是
   `{"t": "\\u4e2d\\u6587\\ud83d\\ude00"}`；但 `JSON_UNQUOTE(JSON_EXTRACT(...))`
   返回 `utf8mb3_general_ci`，emoji 变成 `?`。SQLAlchemy 的
   `col["k"].as_string()` 正是基于 `JSON_UNQUOTE`，所以：
   - `$eq 中文😀` / `$cont 😀` 在 MariaDB 报
     `Illegal mix of collations (utf8mb3_general_ci,CAST) and (utf8mb4_uca1400_ai_ci,COERCIBLE)`；
   - 改用 `JSON_VALUE(col, '$.k')` 后返回 utf8mb4，emoji 正常。
   - `JSON_VALUE` 对缺失键与 JSON null 都返回 SQL NULL，正好满足 `$isnull`。
   - 适配：MariaDB/MySQL 分支用
     `LOWER(JSON_VALUE(col, '$."key"'))`；PostgreSQL 用 `col["key"].as_string()`。
2. **MariaDB 的 `as_boolean()` 对缺失键返回 `false` 而不是 NULL。**
   编译结果是
   `CASE JSON_EXTRACT(...) WHEN 'null' THEN NULL WHEN true THEN true ELSE false END`。
   所以 `$isnull` 不能建立在 `as_boolean()` 上；`$eq false` 也会把缺失键算进去。
   适配：
   - `$isnull` / `$notnull` 统一用文本表达式 `.is_(None)` / `.isnot(None)`；
   - 布尔比较按 JSON 文本渲染：MariaDB 的 `JSON_VALUE` 输出 `'1'`/`'0'`，
     PG 的 `->>` 输出 `'true'`/`'false'`；或保留 `as_boolean()` 比较并额外加
     `text_expr.isnot(None)` 排除缺失键。

### 2.2 连接字符集与 emoji

- `custom_data` 在 MariaDB 上进行 `INSERT` 时，4 字节字符能否落库取决于**连接字符集**：
  - `charset=utf8mb4`（pymysql 默认）：`中文😀` 可以写入；
  - `charset=utf8`（utf8mb3）：写入普通 `varchar` 也报
    `DataError 1366 Incorrect string value: '\xF0\x9F\x98\x80'`。
- 仓库现状：`backend/.env` 与 CI 的 MariaDB URL 都是 `?charset=utf8`。也就是说，
  **当前部署配置下 emoji 在所有文本列都存不进去**，与自定义字段无关。
- 建议（需人工决定，CF-0 未改配置）：把 MariaDB 连接串改为 `charset=utf8mb4`
  （`backend/.env`、`.github/workflows/ci.yml`、部署环境）。若暂不改，则文档中把
  MariaDB 的 emoji 标为“不支持”；中文与其余字符不受影响。

### 2.3 键名安全

- JSON 路径始终作为绑定参数传入（编译结果里的 `:custom_data_1`），不存在把值拼进
  SQL 的问题；`JSON_VALUE` 的路径是字符串字面量，因此键名必须在写入定义时按
  `^[a-z][a-z0-9_]{1,39}$` 校验（§3.2 已规定），CF-5 只使用已校验的定义。
- 实测含引号的键名在 MariaDB 上不可查；`$`、点号可用。由于键名白名单不允许这些
  字符，实际不可达；保留白名单即可。
- 值里的 `"' OR 1=1 --"` 只作为字面量处理（spike 断言返回空集）。

## 3. 结论与建议矩阵

| 数据库 | 结论 | 必须的适配 |
|---|---|---|
| MariaDB 10.6+ / 11.x | **可支持** | 文本/日期/布尔用 `JSON_VALUE`；文本加 `LOWER` 以匹配普通列的 ci 行为；`$isnull` 用文本表达式；布尔按 `'1'/'0'` 比较；排序前置 `expr.is_(None)`；`$cont/$starts` 转义 `% _ \` 并 `ESCAPE '\'`；支持前端发来的 `$contL/$startsL` |
| PostgreSQL 14+ / 16 | **可支持** | 数字参数先转 float；文本保持大小写敏感；其余同上（NULL 排序、isnull、转义） |
| MySQL 8 | **未实测，暂定可用** | 预计与 MariaDB 同用 `JSON_VALUE`（8.0.21+）；需要在 CI 增加 MySQL 8 作业后才能定论 |

建议的最终矩阵：MariaDB 10.11（已有 CI）、PostgreSQL 16（已有 CI）为必测；
MySQL 8 作为可选作业（需新增 CI 服务，本次因无 Docker 未做）。

## 4. 交给 CF-5 的实现清单

1. `ServiceBase.get_model_field` 先识别 `custom_data.` 前缀，键必须来自定义；
   非根实体路径（`a.b.custom_data.x`）拒绝。
2. 文本/日期/datetime：MariaDB → `LOWER(JSON_VALUE(...))`，其他 → `as_string()`；
   排序时同类型表达式。
3. 数字：`as_float()`，值先 `float()`；拒绝 NaN/inf。
4. 布尔：按方言比较 JSON 文本（`'1'/'0'` vs `'true'/'false'`），不要用
   `as_boolean().is_(None)`。
5. `$isnull/$notnull`：文本表达式 `.is_(None)` / `.isnot(None)`。
6. `$cont/$starts`（含 `L` 变体）：`_escape_like` + `escape="\\"`；
   `L` 变体与 MariaDB 分支同时 `lower()` 表达式和模式。
7. 排序：`order_by(expr.is_(None), expr.asc()/desc())`，保证两库 NULL 都在后。
8. 操作符白名单补上 `$contL`、`$startsL`、`$exclL`（前端实际发送）。
9. 数据库差异集中在一个小函数里按 `engine.dialect` 分支，不要把方言判断散落到
   `CustomFieldRef`。

## 5. 未验证 / 待人工决定

- MySQL 8 未在任何数据库上执行（无 Docker、无本机实例）。
- CI 的 MariaDB 10.11 未复跑；本地是 11.5.2，`JSON_VALUE` / `LOWER` 行为预计一致，
  但应在 CI 跑一遍 spike 后再定稿。
- MariaDB 的 emoji 需要连接字符集改为 utf8mb4；当前 `.env` 与 CI 都是 `charset=utf8`。
  这是部署配置变更，未执行。
- `sensitive` 字段的审计掩码没有现成机制（审计只按列名掩码），需要 CF-3 另行决定。
