<p align="center">
  <a href="https://github.com/bigrivi/black-panther">
  <img src="resources/black-panter.png" alt="BlackPanther is a Full stack web application scaffold,Using FastAPI,BetterCRUD,Refine and more." width="300" height="auto">
  </a>
</p>
<p align="center" markdown=1>
  <i>Full-stack Web application scaffolding,low-code builder, the perfect combination of <b>Refine</b> and <b>BetterCRUD</b></i>
</p>
<hr>
<p align="center">
  <a href="https://github.com/bigrivi/black-panther/actions/workflows/ci.yml"><img src="https://github.com/bigrivi/black-panther/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
</p>
<p align="center">
    <img src="resources/combination.svg" width="40%" height="auto">
</p>

**BlackPanther** is a complete full-stack web application scaffolding that uses FastAPI, BetterCRUD, Refine, and more.
He has defined a set of good front-end and back-end development best practices to quickly develop products such as CRM, CMS, Admin Dashboard and other different types of management systems

At the same time, **BlackPanther** is also a low-code builder that provides a series of low-code components and solutions

I like [Refine](https://refine.dev/) very much, I think it's a good solution for the front-end to produce products quickly, and I have always hoped that Refine can be combined with [BetterCRUD](https://github.com/bigrivi/better_crud) to generate strong productivity, which is also the original intention of this project

⭐ If you find BlackPanther useful, please consider giving us a star on GitHub! Your support helps us continue to innovate and deliver exciting features.

## Technology Stack

- ⚡ [**FastAPI**](https://fastapi.tiangolo.com) for the Python backend API.
    - ✒️ [BetterCRUD](https://github.com/bigrivi/better_crud) Quickly implement CRUD functions
    - 🧰 [SQLModel](https://sqlmodel.tiangolo.com) for the Python SQL database interactions (ORM).
    - 🔍 [Pydantic](https://docs.pydantic.dev), used by FastAPI, for the data validation and settings management.
- 🚀 [React](https://react.dev) for the frontend.
    - 🐱 Using TypeScript, hooks, Vite, and other parts of a modern frontend stack.
    - ☣️ [Refine](https://refine.dev/) v5 for the frontend CRUD pages (React 19).
    - 🔷 [Material UI](material-ui.com) 6 for the frontend ui components.
    - 🐩 [Material React Table](https://www.material-react-table.com/) for the list page tables
    - 💅 [react-hook-form-mui](https://github.com/dohomi/react-hook-form-mui) for the create/edit page forms

## All features
- 🎁 **Very nice front-end UI interface**:Thanks to the appearance of Material UI
- 🔑 **JWT** (JSON Web Token) authentication.
- 🔒 **Secure** password hashing by default.
- 🐼 **Login Authorization**
- 🐎 **Role-Based Access Control**:Powerful role-based asset action control
- 🐥 **Multi-language support**
- 🎓 **Dark mode support**
- 🎉 **Built-in Module**
  - 💿 **User Management**
  - 🎇 **Role Management**
  - 🎃 **Position Management**
  - 🔦 **Department Management**
  - 📲 **Resource Management**
  - 🔈 **Policy**
  - 🏠 **Enum Management**
  - 🌠 **Parameter setting**
  - 🧭 **Database-driven menus** (seeded tree, permission-filtered, managed at `/menu`)
  - 📢 **Announcements & notification center** (in-app, email, webhook; SSE stream)
  - 📥 **Import / export** (xlsx/csv with preview, template and foreign-key resolution)
  - 🗑️ **Recycle bin**, 🕘 **Activity timeline** (audit changes, comments, mentions, attachments)
  - 📊 **Dashboards** (declarative widgets), 🔎 **Global search** + command palette
  - ⏱️ **Task queue** with retries/leases/cancellation, 🖥️ **Server & cache monitoring**
  - 🎁 **Dynamic module**

<hr>

### Login
![Login](resources/login.png)

### Policy
![Policy List](resources/policy-list.png)
![Policy Grid](resources/policy-grid.png)
![Policy Save](resources/policy-save.png)

### User
1. List
![User List](resources/user-list.png)
2. Create
![User Create](resources/user-create.png)

### Role
1. List
![Role List](resources/role-list.png)
2. Create
![Role Create](resources/role-create.png)

### Resource
1. List
![Resource List](resources/resource-list.png)

2. Create
![Resource Create](resources/resource-create.png)


### Department
1. List
![Department List](resources/department-list.png)

2. Create
![Department Create](resources/department-create.png)

### Enum
1. List
![Enum List](resources/enum-list.png)

2. Edit
![Enum Edit](resources/enum-edit.png)

#### Sidebar mini mode
![Sidebar](resources/sidebar-mini.png)

#### Chinese Simplified switch
![Chinese Simplified switch](resources/zh-cn-switch.png)

#### Dark mode
![Dark mode](resources/dark-mode.png)

### Dynamic module support

Compared with other features, this is a dessert-level feature 😃 👍

**Generate the front end through SQLModel model configuration**

>Zero code on the front end

Just define some special fields to describe the data in your backend model, and the frontend will be automatically generated.

This method is more suitable when you have a large number of data tables to maintain and there is not much complex business logic.

```python

from typing import Optional, List
from datetime import datetime
from sqlmodel import SQLModel, Relationship, BIGINT
from app.common.model import BaseMixin
from app.common.model.field import Field
from app.common.model.helper import partial_model
from app.common.value_types import ValueType
from app.enums import IntNameEnum
from app.modules.department.models import Department, DepartmentPublic
from app.modules.position.models import Position, PositionPublic
from .detail.models import ToyDetail, ToyDetailCreate, ToyDetailPublic
from app.modules.role.models import Role, RolePublicWithoutActions


class ToyRoleLink(SQLModel, table=True):
    __tablename__ = "toy_role_link"
    id: int = Field(
        sa_type=BIGINT,
        primary_key=True,
        index=True,
        nullable=False,
    )
    toy_id: Optional[int] = Field(
        default=None, sa_type=BIGINT, foreign_key="toy.id"
    )
    role_id: Optional[int] = Field(
        default=None, sa_type=BIGINT, foreign_key="role.id"
    )


class Select1Enum(IntNameEnum):
    option1 = 1, "option1"
    option2 = 2, "option2"
    option3 = 3, "option3"


class ToyBase(SQLModel):
    text1: str = Field(value_type=ValueType.text,
                       title="text1", description="description")
    text2: str = Field(default=None, value_type=ValueType.text, title="text2")
    textarea1: Optional[str] = Field(
        default=None, value_type=ValueType.textarea, title="textarea1")
    switch1: Optional[bool] = Field(
        default=True, value_type=ValueType.switch, title="switch1", description="description")
    checkbox1: Optional[bool] = Field(
        default=True, value_type=ValueType.checkbox, title="checkbox1", description="description")
    select1: Select1Enum | None = Field(
        enum=Select1Enum, default=Select1Enum.option1, value_type=ValueType.select, title="select1", description="select1_description")
    department_id: Optional[int] = Field(
        default=None,
        title="department",
        value_type=ValueType.referenceNode,
        sa_type=BIGINT,
        reference="department",
        hide_in_list=True,
        foreign_key="department.id",
        description="department_description"
    )
    position_id: int = Field(
        foreign_key="position.id",
        title="position",
        value_type=ValueType.reference,
        sa_type=BIGINT,
        reference="position",
        hide_in_list=True,
        priority=10
    )


class Toy(ToyBase, BaseMixin, table=True):
    department: Optional[Department] = Relationship(
        sa_relationship_kwargs={"lazy": "noload"},
    )
    position: Optional[Position] = Relationship(
        sa_relationship_kwargs={"lazy": "noload"},
    )
    details: List[ToyDetail] = Relationship(
        sa_relationship_kwargs={
            "uselist": True,
            "cascade": "all, delete-orphan",
            "lazy": "noload"
        })
    roles: List["Role"] = Relationship(
        sa_relationship_kwargs={"lazy": "noload"},
        link_model=ToyRoleLink
    )


class ToyPublic(ToyBase):
    id: Optional[int]
    department: Optional[DepartmentPublic] = Field(
        title="department",
        value_type=ValueType.referenceNode,
        reference="department",
        search_key="department_id"
    )
    position: Optional[PositionPublic] = Field(
        title="position",
        value_type=ValueType.reference,
        reference="position",
        search_key="position_id",
        priority=10
    )
    created_at: Optional[datetime] = None
    details: List[ToyDetailPublic] = None
    roles: List[RolePublicWithoutActions] = Field(
        title="roles",
        value_type=ValueType.referenceArray,
        reference="role",
        priority=9
    )


class ToyCreate(ToyBase):
    roles: Optional[List[int]] = Field(
        default=None,
        title="roles",
        value_type=ValueType.referenceArray,
        reference="role",
        priority=9
    )
    details: List[ToyDetailCreate] = Field(
        title="details", value_type=ValueType.listTable, description="detail description")


@partial_model
class ToyUpdate(ToyBase):
    roles: Optional[List[int]] = Field(
        default=None,
        title="roles",
        value_type=ValueType.referenceArray,
        reference="role",
        priority=9
    )
    details: List[ToyDetailCreate] = None


```
The front end automatically generates lists and forms from the UI schema contract
served by `GET /api/schema/{module}`, derived from these fields

![Toy List](resources/toy-list.png)
![Toy Create](resources/toy-create.png)

A feature can also be shipped as a package: one directory under
`backend/app/modules/` plus an optional `frontend/src/modules/<name>/`, picked up
without editing any shared file. See [docs/modules.md](docs/modules.md).

Supported `value_type`s (the single registry is `shared/value-types.json`):
`text`, `textarea`, `password`, `number`, `switch`, `checkbox`, `checkboxGroup`,
`select`, `multiSelect`, `date`, `datetime`, `time`, `daterange`, `reference`,
`referenceArray`, `referenceNode`, `cascader`, `listTable`, `upload`, `richtext`,
`slider`, `rate`, `color` and `json`. Plain annotations infer a sensible type
(`str`→text, `bool`→switch, numbers→number, dates→date/datetime/time,
enums→select, dict/list scalars→json, nested model lists→listTable), so most
fields need no explicit `value_type`. JSON values get shape-aware editors
(key/value rows for flat dictionaries, a table for record lists, comma input
for scalar lists, and a lazy CodeMirror editor for deeper nesting).

Two field options worth knowing: `visible_when={"field": "kind", "equals": "x"}`
(or `in` / `notEmpty`) conditionally shows a field in generated forms, and
`matches="password"` adds a cross-field confirmation check in the form.

Generated create/edit forms open in a right-side drawer by default; set
`FORM_LAYOUT = "dialog"` in `frontend/src/constants.ts` to switch every
generated form back to a centered dialog. Record panels (e.g. the activity
timeline) live inside the edit form either way.

Runtime **custom fields** (`/custom_field` page) extend any module without a
deployment: definitions carry their own type system — the eight scalar types
plus `upload`, `richtext`, `cascader`, `slider`, `rate`, `color`, `time`,
`daterange` and the relational `reference` / `referenceArray` (whose config
names the target module, e.g. `{"reference": "department"}`). Active
definitions are merged into the module's UI schema as `custom_data.<key>`
fields, so they render with the shared controls and list columns; values are
validated on write (including that referenced rows exist). Definitions marked
`filterable` / `sortable` can also be filtered and sorted from module lists
(per-role visibility re-checked server-side; missing values sort last). Per-role
read/write visibility is enforced by the backend. See
[docs/custom-fields/NOTES.md](docs/custom-fields/NOTES.md).

### Support for relationships

#### 1. One To One

Create/Edit Mode

```python

department_id: Optional[int] = Field(
    default=None,
    title="department",
    value_type=ValueType.referenceNode,
    sa_type=BIGINT,
    reference="department",
    hide_in_list=True,
    foreign_key="department.id",
    description="department_description"
)
position_id: int = Field(
    foreign_key="position.id",
    title="position",
    value_type=ValueType.reference,
    sa_type=BIGINT,
    reference="position",
    hide_in_list=True,
    priority=10
)

```
Add value_type and reference attributes to the normal SQLModel foreign key configuration

Different value_type will present different form rendering items

**reference**:autocomplete.
**referenceNode**:tree select.

Also in list mode you only need to configure

```python
department: Optional[DepartmentPublic] = Field(
    title="department",
    value_type=ValueType.referenceNode,
    reference="department",
    search_key="department_id"
)
position: Optional[PositionPublic] = Field(
    title="position",
    value_type=ValueType.reference,
    reference="position",
    search_key="position_id",
    priority=10
)
```


#### 2. One To Many

```python

class ToyCreate(ToyBase):
    details: List[ToyDetailCreate] = Field(title="details", value_type=ValueType.listTable, description="detail description")
```
Compared with the normal **SQLModel** relationship configuration
You just should to add value_type as listTable
The front end will automatically generate one-to-many table data maintenance

![One To Many](resources/one-to-many.png)


#### 3. Many To Many

```python
class ToyRoleLink(SQLModel, table=True):
    __tablename__ = "toy_role_link"
    id: int = Field(
        sa_type=BIGINT,
        primary_key=True,
        index=True,
        nullable=False,
    )
    toy_id: Optional[int] = Field(
        default=None, sa_type=BIGINT, foreign_key="toy.id"
    )
    role_id: Optional[int] = Field(
        default=None, sa_type=BIGINT, foreign_key="role.id"
    )

class Toy(ToyBase, BaseMixin, table=True):
    roles: List["Role"] = Relationship(
        sa_relationship_kwargs={"lazy": "noload"},
        link_model=ToyRoleLink
    )

class ToyCreate(ToyBase):
    roles: Optional[List[int]] = Field(
        default=None,
        title="roles",
        value_type=ValueType.referenceArray,
        reference="role",
        priority=9
    )

```

Compared with the normal **SQLModel** relationship configuration
You just should to add value_type as referenceArray

The front end will automatically generate a multi-select autocomplate control

![Many To Many](resources/many-to-many.png)


## How To Use It

You can **just fork or clone** this repository and use it as is.

### One command (Docker)

Requires Docker with the Compose plugin. Nothing else needs to be installed.

```bash
cp .env.example .env   # fill in TOKEN_SECRET_KEY and INITIAL_ADMIN_PASSWORD
docker compose up --build
```

Then open <http://localhost:8080> and log in as `admin` with the
`INITIAL_ADMIN_PASSWORD` you set. The `api` container runs `alembic upgrade head`
and the idempotent seed on every start, so the first run creates the schema and
the administrator, and later runs change nothing.

`docker compose down -v` deletes the database volume; `docker compose up` after
that reproduces the same state from scratch.

MariaDB is the default backend. For PostgreSQL, point `DATABASE_URL` at
`postgresql+asyncpg://<user>:<password>@postgres:5432/<db>` in `.env` (both lines
are in `.env.example`) and start the stack with the profile:

```bash
docker compose --profile postgres up --build
```

The web container is nginx: it serves the built SPA and proxies `/api` and
`/static` to the API, so the browser only talks to one origin and no CORS or API
URL configuration is needed.

### Manual setup

Requires Python 3.12+, Node 18+, MariaDB/MySQL or PostgreSQL 14+ and Redis.

#### 1. Backend

```bash
cd backend
cp .env.example .env   # then fill in TOKEN_SECRET_KEY, DATABASE_URL, Redis, ...
uv sync && uv run dev  # or: uv venv && uv pip install -r requirements.txt && uv run uvicorn main:app --reload --reload-dir app --timeout-graceful-shutdown 5 --port 8000
```

`DATABASE_URL` accepts `mysql+aiomysql://...` (default) or
`postgresql+asyncpg://...`. `asyncpg` ships in `backend/requirements-postgres.txt`
and is part of the dev dependency group, so `uv sync` covers both; a pip-based
install needs `pip install -r requirements.txt -r requirements-postgres.txt` for
PostgreSQL.

#### 2. Frontend

```bash
cd frontend
cp .env.example .env   # adjust VITE_API_URL if the backend runs elsewhere
npm install && npm run dev
```

#### 3. Database schema and seed data

```bash
cd backend
uv run alembic upgrade head                                  # create/patch the schema
INITIAL_ADMIN_PASSWORD='change-me-please' uv run python -m app.cli seed
```

`seed` is idempotent: it creates the base enums, parameters, the `admin` role with
every declared permission, the `admin` account, the default dashboard and the
database-driven sidebar menu tree, and never overwrites existing
rows. Log in as `admin` with `INITIAL_ADMIN_PASSWORD`.

## Backend Development

Backend docs: [backend/README.md](./backend/README.md).

## Frontend Development

Frontend docs: [frontend/README.md](./frontend/README.md).

## Why did you use BlackPanther as the name of the project?
<p align="center">
<img src="resources/Black Panther.png" alt="BlackPanther is a Full stack web application scaffold,Using FastAPI,BetterCRUD,Refine and more." width="200" height="auto">
</p>
Black Panther is the name of a stray cat I feed. It is very cute and obedient. We have a good relationship. My daughter gave it the name, which I think is good. I hope it can live a good life.

## Off Topic
I really want to thank this project. In the loneliest moments of my life, it has always motivated me to move forward and complete these features with a high pursuit as my goal.

## Author

👤 **bigrivi**
* GitHub: [bigrivi](https://github.com/bigrivi)

## 🤝 Contributing

Contributions are what make the open source community such an amazing place to learn, inspire, and create. Any contributions you make are **greatly appreciated**.

If you have a suggestion that would make this better, please fork the repo and create a pull request. You can also simply open an issue with the tag "enhancement".
Don't forget to give the project a star! Thanks again!

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## License

[MIT](LICENSE)