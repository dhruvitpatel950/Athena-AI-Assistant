# SQLModel: learning notes

How to work with a database in Python through SQLModel, and the parts of SQLAlchemy that you need with it.

**Checked on 2026-12-26** against the official docs and the versions in Athena: `sqlmodel` 0.0.52, `sqlalchemy` 2.1.10, `alembic` 1.20.1, and PostgreSQL 18. All Python examples were run. They build on each other, so run them from top to bottom.

**How to use this note:** start with [section 1](#1-what-do-i-need) to find the right part. Then read only that section. Read the [Pydantic notes](pydantic.md) first if models are new to you.

## Contents

1. [What do I need?](#1-what-do-i-need)
2. [How the parts fit together](#2-how-the-parts-fit-together)
3. [Key words](#3-key-words)
4. [Your first table](#4-your-first-table)
5. [Fields and column types](#5-fields-and-column-types)
6. [Sessions: talk to the database](#6-sessions-talk-to-the-database)
7. [Read rows](#7-read-rows)
8. [Change and delete rows](#8-change-and-delete-rows)
9. [Joins, totals, and groups](#9-joins-totals-and-groups)
10. [Relationships: linked tables](#10-relationships-linked-tables)
11. [Load linked rows well](#11-load-linked-rows-well)
12. [Delete linked rows](#12-delete-linked-rows)
13. [Many-to-many](#13-many-to-many)
14. [Transactions and locks](#14-transactions-and-locks)
15. [Async](#15-async)
16. [SQLModel with FastAPI](#16-sqlmodel-with-fastapi)
17. [Migrations with Alembic](#17-migrations-with-alembic)
18. [Errors](#18-errors)
19. [Speed and safety](#19-speed-and-safety)
20. [Common mistakes](#20-common-mistakes)
21. [SQLModel or plain SQLAlchemy?](#21-sqlmodel-or-plain-sqlalchemy)
22. [How Athena uses SQLModel](#22-how-athena-uses-sqlmodel)
23. [Official links](#23-official-links)

---

## 1. What do I need?

| I want to... | Use | Section |
|---|---|---|
| Describe a table | `class X(SQLModel, table=True)` | [4](#4-your-first-table) |
| Save a row | `session.add(x)`, then `session.commit()` | [6](#6-sessions-talk-to-the-database) |
| Get one row by ID | `session.get(X, id)` | [7](#7-read-rows) |
| Search rows | `session.exec(select(X).where(...))` | [7](#7-read-rows) |
| Change one row | Change the object, then commit | [8](#8-change-and-delete-rows) |
| Change many rows at once | `update(X).where(...).values(...)` | [8](#8-change-and-delete-rows) |
| Count or add up | `func.count()`, `func.sum()` | [9](#9-joins-totals-and-groups) |
| Go from a chat to its messages | `Relationship` | [10](#10-relationships-linked-tables) |
| Use it in async FastAPI | `AsyncSession` | [15](#15-async) |
| Change a table that already has data | Alembic migration | [17](#17-migrations-with-alembic) |

## 2. How the parts fit together

```text
Your code
   |
SQLModel      one class for the table and the Python object
   |      \
Pydantic   SQLAlchemy ORM     objects <-> rows
           SQLAlchemy Core    builds the SQL
              |
           psycopg            the driver: sends the SQL
              |
           PostgreSQL
```

- An **ORM** (object-relational mapper) lets you work with Python objects. It writes the SQL for you.
- **SQLModel is a thin layer.** Sessions, relationships, and transactions are SQLAlchemy. So the SQLAlchemy docs are also your docs.
- You still need to understand SQL. The ORM saves typing, but it does not choose a good query for you.

## 3. Key words

| Word | Simple meaning |
|---|---|
| **Engine** | Knows how to connect to the database. One for the whole program |
| **Session** | A short piece of work with the database. It remembers the objects you use |
| **Transaction** | A group of changes. All are saved, or none |
| **Commit** | Save the transaction |
| **Rollback** | Cancel the transaction |
| **Flush** | Send the changes to the database, but do not save them yet |
| **Refresh** | Read the object again from the database |
| **Primary key** | The column that identifies a row, usually `id` |
| **Foreign key** | A column that points to a row in another table |
| **Index** | Makes a search on a column faster, but writes a little slower |
| **Migration** | A script that changes the tables of an existing database |
| **Detached** | An object whose session is closed |

## 4. Your first table

```bash
pip install sqlmodel
```

These examples use SQLite in memory, so you need no server. Only a few details differ in PostgreSQL.

```python
from sqlmodel import Field, Session, SQLModel, create_engine, select


class Book(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(index=True)
    pages: int = 0


engine = create_engine("sqlite://")
SQLModel.metadata.create_all(engine)

with Session(engine) as session:
    book = Book(title="Dune", pages=612)
    print(book.id)  # -> None
    session.add(book)
    session.commit()
    print(book.id)  # -> 1
```

- **`table=True`** makes it a database table. Without it, the class is only a Pydantic-style model.
- **`id` can be `None`** because the database creates the ID later.
- The table name is the class name in lower case: `book`. Set another name with `__tablename__ = "books"`.
- `create_all` creates only tables that do not exist. **It never changes an existing table.** Use it for experiments and tests, and use [migrations](#17-migrations-with-alembic) for real data.

### Table classes do not check the data

This is the most important surprise in SQLModel:

```python
wrong = Book(title="Dune", pages="many")  # no error!
print(wrong.pages)  # -> many

from pydantic import ValidationError

try:
    Book.model_validate({"title": "Dune", "pages": "many"})
except ValidationError as error:
    print(error.errors()[0]["type"])  # -> int_parsing
```

A class with `table=True` skips the check when you create it directly. So check outside data first, with a normal model or with `model_validate`.

## 5. Fields and column types

SQLModel chooses the column type from the Python type:

| Python | PostgreSQL column |
|---|---|
| `int` | `INTEGER`, up to about 2.1 billion |
| `str` | `VARCHAR`. With `max_length=80`: `VARCHAR(80)` |
| `float` | `DOUBLE PRECISION` |
| `bool` | `BOOLEAN` |
| `Decimal` | `NUMERIC`. Use it for money |
| `datetime` | `TIMESTAMP WITH TIME ZONE`, see below |
| `date`, `time`, `timedelta` | `DATE`, `TIME`, `INTERVAL` |
| `bytes` | `BYTEA` |
| `UUID` | `UUID` |
| `Enum` class | `VARCHAR`. It saves the **name** of the member, not its value |

`str | None` allows empty (`NULL`) values. Plain `str` does not.

**Options in `Field`:**

| Option | Meaning |
|---|---|
| `primary_key=True` | Identifies the row |
| `foreign_key="user.id"` | Points to another table. Use the **table** name, not the class name |
| `index=True` | Faster search |
| `unique=True` | No two rows with the same value |
| `nullable=False` | Never empty in the database, even if the Python type allows `None` |
| `default`, `default_factory` | Python fills the value |
| `ondelete="CASCADE"` | What the database does when the other row is deleted |
| `sa_type=Text` | Another column type from SQLAlchemy |
| `sa_column_kwargs={...}` | Extra column options, such as `server_default` |
| `sa_column=Column(...)` | Write the whole column yourself. The last choice |

For JSON data, use `sa_type=JSON`. In PostgreSQL, `JSONB` from `sqlalchemy.dialects.postgresql` is usually better, because it can be indexed. If you change a value *inside* the dict, SQLAlchemy does not notice. Assign a new dict.

For rules over several columns, use `__table_args__`:

```python
from sqlmodel import UniqueConstraint


class Vote(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("user_name", "book_id"),)

    id: int | None = Field(default=None, primary_key=True)
    user_name: str
    book_id: int = Field(foreign_key="book.id")
```

### Dates need a time zone

Since version 0.0.45, a `datetime` field saves UTC time and returns UTC time. **A value without a time zone is an error** when it reaches the database.

```python
from datetime import UTC, datetime


class Event(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


SQLModel.metadata.create_all(engine)
with Session(engine) as session:
    event = Event()
    session.add(event)
    session.commit()
    print(event.created_at.tzinfo)  # -> UTC
```

- Good: `datetime.now(UTC)`. Bad: `datetime.now()` and `datetime.utcnow()`.
- `sa_type=DateTime(timezone=True)` is in many old examples. You no longer need it, and it turns off SQLModel's UTC handling.

### Who fills the default: Python or the database?

`default_factory` runs in Python. `server_default` runs in the database, so it also works for rows that another program adds. Athena uses `server_default` for times.

## 6. Sessions: talk to the database

**Create one engine for the program, and one short session for each piece of work.**

```python
with Session(engine) as session:
    session.add(Book(title="Emma", pages=474))
    session.add_all([Book(title="Ulysses", pages=730), Book(title="It", pages=1138)])
    session.commit()
```

| Method | What it does |
|---|---|
| `add(x)`, `add_all([...])` | Remember new objects. Nothing is sent yet |
| `flush()` | Send the changes and get the IDs. Still not saved |
| `commit()` | Flush, then save |
| `rollback()` | Cancel everything since the last commit |
| `refresh(x)` | Read the object again |
| `delete(x)` | Mark for deletion |
| `get(X, id)` | One row by primary key, or `None` |
| `exec(statement)` | Run a query |

- **If you do not commit, nothing is saved.** The `with` block closes the session, and the changes are lost without an error.
- A session flushes automatically before a query, so the query sees your new rows.
- After a commit, the session forgets the values of the objects. When you read one, it loads the row again. This is called **expire on commit**, and it matters for [async](#15-async).
- Do not share a session between requests, threads, or tasks.

`SQLModel` adds `exec()`. SQLAlchemy has `execute()`, which returns rows with one object inside, so you need an extra `.scalars()`. In SQLModel, use `exec()`.

## 7. Read rows

```python
with Session(engine) as session:
    print(session.get(Book, 1).title)  # -> Dune

    long_books = session.exec(
        select(Book).where(Book.pages > 500).order_by(Book.pages.desc()).limit(2)
    ).all()
    print([b.title for b in long_books])  # -> ['It', 'Ulysses']

    print(session.exec(select(Book.title).where(Book.id == 2)).one())  # -> Emma
```

**Choose how to take the result:**

| Method | No row | One row | More rows |
|---|---|---|---|
| `.all()` | `[]` | List | List |
| `.first()` | `None` | The row | The first row |
| `.one()` | **Error** | The row | **Error** |
| `.one_or_none()` | `None` | The row | **Error** |

`.first()` does not add `LIMIT 1`. The database can still find all rows, so add `.limit(1)`.

**Conditions:**

| Meaning | Code |
|---|---|
| And | `.where(a, b)` or `(a) & (b)` |
| Or | `or_(a, b)` or `(a) \| (b)` |
| Not | `not_(a)` |
| Is empty | `Book.title.is_(None)` |
| In a list | `Book.id.in_([1, 2])` |
| Contains text | `Book.title.icontains("du", autoescape=True)` |
| Between | `Book.pages.between(1, 100)` |

- Use `&` and `|` with brackets. The words `and` and `or` do not work here.
- `if book is None` is for Python. In a query, `Book.title is None` is always false. Use `.is_(None)`.
- `autoescape=True` stops `%` and `_` in the search text from acting as wildcards.

**Pages:** `.offset(20).limit(10)` is simple, but slow for high page numbers. For long lists, continue from the last ID: `.where(Book.id > last_id).limit(10)`. Always add `order_by`, because the database gives no fixed order without it.

To see the SQL, print the statement, or use `create_engine(..., echo=True)`.

## 8. Change and delete rows

### One object

```python
with Session(engine) as session:
    book = session.get(Book, 1)
    book.pages = 700  # the session sees the change
    session.commit()

    session.delete(session.get(Book, 4))
    session.commit()
```

To apply an update from a request, use `sqlmodel_update` with only the fields that were sent:

```python
class BookUpdate(SQLModel):
    title: str | None = None
    pages: int | None = None


with Session(engine) as session:
    book = session.get(Book, 1)
    book.sqlmodel_update(BookUpdate(pages=612).model_dump(exclude_unset=True))
    session.commit()
    print(book.title, book.pages)  # -> Dune 612
```

### Many rows, or a safe change

```python
from sqlmodel import delete, update

with Session(engine) as session:
    changed = session.exec(update(Book).where(Book.pages < 500).values(pages=Book.pages + 1))
    print(changed.rowcount)  # -> 1
    session.exec(delete(Book).where(Book.title == "Unknown"))
    session.commit()
```

| | Change the object | `update()` statement |
|---|---|---|
| SQL | Read, then write | One write |
| Good for | One row, with some logic | Many rows, counters, or rows that others change too |
| Two users at the same time | One change can be lost | `pages = pages + 1` is safe |

**`update()` or `delete()` without `where` changes every row.**

## 9. Joins, totals, and groups

```python
from sqlmodel import func

with Session(engine) as session:
    session.add_all([Vote(user_name="a", book_id=1), Vote(user_name="b", book_id=1)])
    session.commit()

    print(session.exec(select(func.count()).select_from(Book)).one())  # -> 3

    votes = func.count(Vote.id).label("votes")
    rows = session.exec(
        select(Book.title, votes)
        .join(Vote, isouter=True)
        .group_by(Book.id, Book.title)
        .order_by(votes.desc(), Book.title)
    ).all()
    print([tuple(row) for row in rows])  # -> [('Dune', 2), ('Emma', 0), ('Ulysses', 0)]
```

- `.join(Vote)` finds the foreign key by itself. If there are several, write the condition: `.join(Vote, Vote.book_id == Book.id)`.
- A normal join drops books with no votes. `isouter=True` keeps them.
- `where` filters rows before grouping. `having` filters groups after it.
- `func.anything(...)` calls the SQL function with that name.
- `func.sum` over no rows gives `None`, not `0`. Use `func.coalesce(func.sum(x), 0)`.
- For dicts, use `session.exec(...).mappings().all()`. This works when you select several columns.

## 10. Relationships: linked tables

A foreign key is a column in the database. A `Relationship` exists only in Python. It lets you go from one object to the linked ones.

```python
from sqlmodel import Relationship


class Chat(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    messages: list["Message"] = Relationship(back_populates="chat")


class Message(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    chat_id: int = Field(foreign_key="chat.id", index=True)
    content: str
    chat: Chat = Relationship(back_populates="messages")


SQLModel.metadata.create_all(engine)

with Session(engine) as session:
    chat = Chat(title="Hello", messages=[Message(content="Hi"), Message(content="Bye")])
    session.add(chat)
    session.commit()
    print([m.content for m in chat.messages])  # -> ['Hi', 'Bye']
    print(chat.messages[0].chat_id)  # -> 1
```

- You did not write `chat_id`. SQLAlchemy filled it in.
- **`back_populates`** connects both sides. Use the *attribute name* on the other class. You need it only if both sides have a relationship.
- `"Message"` is in quotes because the class does not exist yet at that line.
- **PostgreSQL does not create an index for a foreign key.** Add `index=True` yourself.
- The order of a list is not fixed. Set it with `Relationship(sa_relationship_kwargs={"order_by": "Message.id"})`.
- A relationship is not a Pydantic field. `chat.model_dump()` does not include the messages.

## 11. Load linked rows well

By default, linked rows load when you first read them. This is **lazy loading**. In a loop, it sends one query for each object. This is the **N+1 problem**: 1 query for 100 chats, then 100 more for their messages.

Tell the query what you need:

```python
from sqlalchemy.orm import joinedload, selectinload

with Session(engine) as session:
    chats = session.exec(select(Chat).options(selectinload(Chat.messages))).all()

print(len(chats[0].messages))  # -> 2
```

This sends 2 queries in total. The messages are already loaded, so you can read them after the session is closed.

| Option | How | Best for |
|---|---|---|
| `selectinload` | A second query with all IDs | Lists. **Use this one first** |
| `joinedload` | One query with a join | A single linked object, such as `Message.chat` |
| `raiseload` | An error if something loads lazily | Finding N+1 problems |

With `joinedload` on a list, call `.unique()` on the result before `.all()`.

## 12. Delete linked rows

What happens to the messages when you delete a chat? Choose it in two places:

| Setting | Where it works |
|---|---|
| `Field(foreign_key=..., ondelete="CASCADE")` | In the database. Works for every program and for `delete()` statements |
| `Relationship(cascade_delete=True)` | In Python, for `session.delete(chat)` |

| `ondelete` | Meaning |
|---|---|
| Not set | The database refuses to delete a chat that has messages |
| `"CASCADE"` | Delete the messages too |
| `"SET NULL"` | Keep the messages, but clear their `chat_id`. The column must allow `None` |
| `"RESTRICT"` | Refuse to delete |

**With neither setting,** `session.delete(chat)` tries to set `chat_id` to `NULL` in all messages. If the column does not allow that, you get an error.

A good choice is `ondelete="CASCADE"` on the field with `passive_deletes="all"` in the relationship. Then the database does the work, and Python does not load the messages first. Do not add `cascade_delete=True` to this pair, because SQLAlchemy refuses the combination.

SQLite ignores foreign key rules until you run `PRAGMA foreign_keys=ON` for each connection.

## 13. Many-to-many

A book can have many tags, and a tag can have many books. This needs a third table with the two IDs:

```python
class PaperTag(SQLModel, table=True):
    paper_id: int | None = Field(default=None, foreign_key="paper.id", primary_key=True)
    tag_id: int | None = Field(default=None, foreign_key="tag.id", primary_key=True)


class Paper(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    tags: list["Tag"] = Relationship(back_populates="papers", link_model=PaperTag)


class Tag(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    papers: list[Paper] = Relationship(back_populates="tags", link_model=PaperTag)


SQLModel.metadata.create_all(engine)

with Session(engine) as session:
    ai = Tag(name="ai")
    session.add_all([Paper(title="Attention", tags=[ai]), Paper(title="BERT", tags=[ai])])
    session.commit()
    print(sorted(paper.title for paper in ai.papers))  # -> ['Attention', 'BERT']
```

If the link has its own data, such as a date, treat the link table as a normal table with two relationships.

## 14. Transactions and locks

Everything between two commits is one transaction. If an error happens before the commit, nothing is saved:

```python
try:
    with Session(engine) as session:
        session.add(Book(title="Lost"))
        session.flush()
        raise RuntimeError("power cut")
except RuntimeError:
    pass

with Session(engine) as session:
    print(session.exec(select(Book).where(Book.title == "Lost")).first())  # -> None
```

- **Put changes that belong together in one transaction.** Example: a question and its empty answer.
- **Keep transactions short.** Do not wait for an AI model while a transaction is open. It holds a connection and can block others.
- If two requests change the same row, lock it: `select(Chat).where(...).with_for_update()`. The second one waits. An `update()` on the row also locks it until the commit.

## 15. Async

FastAPI with `async def` needs an async session. Otherwise one slow query stops all other requests.

```bash
pip install "sqlalchemy[asyncio]" "psycopg[binary]"
```

```python
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

DATABASE_URL = "postgresql+psycopg://user:password@localhost/mydb"
```

```python
import asyncio

async_engine = create_async_engine(DATABASE_URL)


async def main():
    async with async_engine.begin() as connection:
        await connection.run_sync(SQLModel.metadata.create_all)

    async with AsyncSession(async_engine, expire_on_commit=False) as session:
        chat = Chat(title="Async", messages=[Message(content="Hi")])
        session.add(chat)  # no await: nothing is sent yet
        await session.commit()
        print(chat.title)  # -> Async

        found = await session.exec(select(Chat).options(selectinload(Chat.messages)))
        print(len(found.first().messages))  # -> 1

    await async_engine.dispose()


asyncio.run(main())
```

**Two rules for async:**

1. **Set `expire_on_commit=False`.** Otherwise, reading `chat.title` after a commit tries to load the row again, and async code cannot do that without `await`.
2. **Load linked rows in the query**, with `selectinload`. Lazy loading does not work.

If you break a rule, you get this error: `MissingGreenlet: greenlet_spawn has not been called`. It almost always means that something tried to load by itself.

**Use `await` with:** `exec`, `get`, `commit`, `flush`, `refresh`, `rollback`, `delete`. **No `await` with:** `add`, `add_all`.

One `AsyncSession` can do only one thing at a time. Do not use the same session in `asyncio.gather`.

The SQLModel tutorial does not cover async. Read the [SQLAlchemy asyncio page](https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html).

## 16. SQLModel with FastAPI

### Use several classes for one table

```python
class UserBase(SQLModel):
    name: str = Field(min_length=1, max_length=80)


class User(UserBase, table=True):  # the table
    id: int | None = Field(default=None, primary_key=True)
    password_hash: str


class UserCreate(UserBase):  # what the client sends
    password: str


class UserPublic(UserBase):  # what the client gets
    id: int
```

```python
from fastapi import FastAPI

app = FastAPI()


def hash_password(password: str) -> str:
    return "..."  # use a real password library here


@app.post("/users")
def create_user(data: UserCreate) -> UserPublic:
    user = User.model_validate(data, update={"password_hash": hash_password(data.password)})
    with Session(engine) as session:
        session.add(user)
        session.commit()
        session.refresh(user)
    return user
```

- **Do not use the table class as the input.** The client could set `id`, and the data is not checked.
- **Do not use it as the output.** `password_hash` would reach the client.
- If you return related rows, use an output class that has them, such as `messages: list[MessagePublic]`, and load them with `selectinload`.

### Where does the session live?

| Way | How | Good for |
|---|---|---|
| Dependency | `Depends(get_session)`: one session for each request | Most CRUD apps. The way in the tutorial |
| In the service | The service opens and closes it | Long streams, and code without FastAPI. **Athena does this** |

An AI answer can stream for a minute. With the dependency, the session stays open during that time.

## 17. Migrations with Alembic

`create_all` cannot change a table that exists. Alembic writes and runs change scripts.

```bash
alembic revision --autogenerate -m "add documents"   # write a script
alembic upgrade head                                 # run all new scripts
alembic downgrade -1                                 # undo the last one
alembic check                                        # do the classes match the database?
alembic current                                      # which version is the database on?
```

**In `env.py`, two things matter for SQLModel:**

```text
from app.adapters import database                 # import the classes, or Alembic sees no tables
target_metadata = SQLModel.metadata
```

**Always read the script before you run it.** Autogenerate is a first draft:

| Alembic finds | Alembic does not find |
|---|---|
| New and removed tables and columns | A **renamed** table or column. It writes "drop" and "add", and **the data is lost** |
| Changed `nullable` and column types | Changes to the data itself |
| New and removed indexes, foreign keys, and unique rules | Some rules with no name |

**Good to know:**

- **Add `import sqlmodel` to `script.py.mako`**, the template for new scripts. Scripts for `str` and `datetime` columns contain SQLModel types, so without this line they stop with a `NameError`. Athena's template has it.
- A new required column on a table with rows needs a `server_default`.
- Never change a script that already ran on real data. Write a new one.
- Make a backup before you migrate important data.

## 18. Errors

| Error | Usual reason |
|---|---|
| `IntegrityError` | A duplicate, a missing foreign key, or an empty required value |
| `OperationalError` | The database is not running, or the login or address is wrong |
| `NoResultFound` | `.one()` found nothing |
| `MultipleResultsFound` | `.one()` found more than one row |
| `DetachedInstanceError` | You read an unloaded value after the session closed |
| `MissingGreenlet` | Lazy loading in async code. See [section 15](#15-async) |
| `PendingRollbackError` | An earlier error. Call `rollback()` before you use the session again |
| `Table 'x' is already defined` | The same class was imported twice under different paths |

All of them inherit from `SQLAlchemyError`, in `sqlalchemy.exc`.

```python
from sqlalchemy.exc import IntegrityError

with Session(engine) as session:
    session.add(Vote(user_name="a", book_id=1))  # this vote exists
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        print("already voted")  # -> already voted
```

This is better than "check first, then insert", because two requests can check at the same moment.

## 19. Speed and safety

**Safety:**

- Normal queries are safe from SQL injection, because values are sent separately from the SQL.
- With raw SQL, use parameters: `text("... WHERE id = :id").bindparams(id=5)`. **Never** put user input in an f-string.
- SQL errors can show the data in your logs. `create_engine(..., hide_parameters=True)` hides it.
- `echo=True` also prints your data. Do not use it with private data.
- Check the owner in every query, not only the ID. Otherwise a user can guess the ID of another user's row.

**Speed:**

- Add an index to columns in `where`, `join`, and `order_by`, but not to every column.
- Select only the columns you need when rows contain long text: `select(Book.id, Book.title)`.
- Let the database count and add. Do not load all rows into Python.
- To see how PostgreSQL runs a query, put `EXPLAIN ANALYZE` before the SQL.

**Connections:** the engine keeps a pool of open connections and uses them again. The default is 5, plus 10 extra when it is busy. With `NullPool`, each use opens a new one.

## 20. Common mistakes

| Mistake | Result | Do this |
|---|---|---|
| No `commit()` | Nothing is saved, and there is no error | Commit |
| No `table=True` | No table is created | Add it |
| `Book(**request_data)` | Wrong data is accepted | `Book.model_validate(...)` or an input class |
| Returning the table class from the API | Private columns can leak | An output class |
| `foreign_key="Chat.id"` | Error: the table is not found | The table name: `"chat.id"` |
| `datetime.now()` | Error when it is saved | `datetime.now(UTC)` |
| `Book.title is None` in `where` | Finds nothing | `.is_(None)` |
| Reading linked rows in a loop | Many slow queries | `selectinload` |
| One global session | Strange errors with several requests | One session for each piece of work |
| `create_all` on real data | Changes are missing | Alembic |
| `float` for money | Rounding errors | `Decimal` |

## 21. SQLModel or plain SQLAlchemy?

The same table in SQLAlchemy ORM:

```python
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class PlainBook(Base):
    __tablename__ = "plain_book"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(index=True)
```

And in SQLAlchemy Core, which has tables and rows but no objects:

```python
from sqlalchemy import Column, Integer, MetaData, String, Table

books = Table(
    "core_book",
    MetaData(),
    Column("id", Integer, primary_key=True),
    Column("title", String, nullable=False),
)
print(select(books.c.title).where(books.c.id == 1))
# -> SELECT core_book.title 
# -> FROM core_book 
# -> WHERE core_book.id = :id_1
```

| | SQLModel | SQLAlchemy ORM | SQLAlchemy Core |
|---|---|---|---|
| Works with | Objects | Objects | Rows |
| Shares fields with API models | **Yes** | No | No |
| Checks data | In non-table classes, and with `model_validate` | No | No |
| Docs and examples | Good for basics, few for async | Very complete | Very complete |
| Version | 0.0.x, so an update can break things | Stable | Stable |

**You can mix them.** SQLModel classes work with every SQLAlchemy function.

**Lock the version** (`sqlmodel==0.0.52`), and read the release notes before an update. For example, version 0.0.45 changed how dates are saved.

## 22. How Athena uses SQLModel

| Part | Where |
|---|---|
| The tables, the engine, and `session()` | [`adapters/database.py`](../../backend/app/adapters/database.py) |
| Save, read, and delete chats | [`services/conversations.py`](../../backend/app/services/conversations.py) |
| Totals for each day | [`services/costs.py`](../../backend/app/services/costs.py) |
| Migrations | [`migrations/`](../../backend/migrations) |

**Choices, and the reasons:**

| Choice | Reason |
|---|---|
| API models stay separate from table classes | A private column cannot reach the browser by accident |
| `BigInteger` for IDs and `Text` for text | The first migration already used them, so the database did not change |
| `server_default=func.now()` for times | One clock, the one in the database, sets all times |
| `expire_on_commit=False` in one place, `session()` | Nobody can forget it |
| `selectinload` for the messages of a chat | Lazy loading does not work in async code |
| `update()` for saving an answer | A retry can delete the answer at the same time. An update of a missing row does nothing, and an object would give an error |
| `ondelete="CASCADE"` for messages | The database deletes them with the chat |
| `hide_parameters=True` | Private messages stay out of the error logs |

## 23. Official links

| Topic | Link |
|---|---|
| SQLModel tutorial | <https://sqlmodel.tiangolo.com/tutorial/> |
| Several classes for one table | <https://sqlmodel.tiangolo.com/tutorial/fastapi/multiple-models/> |
| Relationships | <https://sqlmodel.tiangolo.com/tutorial/relationship-attributes/> |
| Deleting linked rows | <https://sqlmodel.tiangolo.com/tutorial/relationship-attributes/cascade-delete-relationships/> |
| Dates and time zones | <https://sqlmodel.tiangolo.com/advanced/datetime/> |
| SQLModel release notes | <https://sqlmodel.tiangolo.com/release-notes/> |
| SQLAlchemy tutorial | <https://docs.sqlalchemy.org/en/21/tutorial/index.html> |
| Queries | <https://docs.sqlalchemy.org/en/21/orm/queryguide/index.html> |
| Loading linked rows | <https://docs.sqlalchemy.org/en/21/orm/queryguide/relationships.html> |
| Sessions | <https://docs.sqlalchemy.org/en/21/orm/session_basics.html> |
| Async | <https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html> |
| Error messages | <https://docs.sqlalchemy.org/en/21/errors.html> |
| What is new in SQLAlchemy 2.1 | <https://docs.sqlalchemy.org/en/21/changelog/migration_21.html> |
| Alembic: what autogenerate finds | <https://alembic.sqlalchemy.org/en/latest/autogenerate.html> |
