# Pydantic: learning notes

What Pydantic does, which parts matter, and when to use each part.

**Checked on 2026-12-26** against the official docs and the versions in Athena: `pydantic` 2.14.4 and `pydantic-settings` 2.16.4. All Python examples were run. They build on each other, so run them from top to bottom.

**How to use this note:** start with [section 1](#1-which-part-do-i-need) to find the right part. Then read only that section.

## Contents

1. [Which part do I need?](#1-which-part-do-i-need)
2. [Key words](#2-key-words)
3. [Your first model](#3-your-first-model)
4. [Required, optional, and default values](#4-required-optional-and-default-values)
5. [Types and limits](#5-types-and-limits)
6. [Automatic conversion and strict mode](#6-automatic-conversion-and-strict-mode)
7. [Your own checks: validators](#7-your-own-checks-validators)
8. [Model settings: ConfigDict](#8-model-settings-configdict)
9. [Read data in, write data out](#9-read-data-in-write-data-out)
10. [Nested models, lists, and choices](#10-nested-models-lists-and-choices)
11. [Check a value without a model: TypeAdapter](#11-check-a-value-without-a-model-typeadapter)
12. [Errors](#12-errors)
13. [Pydantic in FastAPI](#13-pydantic-in-fastapi)
14. [Read .env with pydantic-settings](#14-read-env-with-pydantic-settings)
15. [JSON Schema for AI models](#15-json-schema-for-ai-models)
16. [Keep it fast](#16-keep-it-fast)
17. [Common mistakes](#17-common-mistakes)
18. [Old names: do not use](#18-old-names-do-not-use)
19. [How Athena uses Pydantic](#19-how-athena-uses-pydantic)
20. [Official links](#20-official-links)

---

## 1. Which part do I need?

Pydantic checks that data has the right shape and types. Use it where data **enters** your program: API requests, `.env` files, JSON from another service, and AI answers.

| I want to... | Use | Section |
|---|---|---|
| Describe the shape of some data | `BaseModel` | [3](#3-your-first-model) |
| Limit length, size, or format | `Field`, `StringConstraints` | [5](#5-types-and-limits) |
| Reject `"5"` when I want `5` | Strict mode | [6](#6-automatic-conversion-and-strict-mode) |
| Add my own rule | `field_validator`, `model_validator` | [7](#7-your-own-checks-validators) |
| Reject unknown fields | `ConfigDict(extra="forbid")` | [8](#8-model-settings-configdict) |
| Turn a model into a dict or JSON | `model_dump`, `model_dump_json` | [9](#9-read-data-in-write-data-out) |
| Accept one of several shapes | Discriminated union | [10](#10-nested-models-lists-and-choices) |
| Check a plain list or number | `TypeAdapter` | [11](#11-check-a-value-without-a-model-typeadapter) |
| Read settings and keys from `.env` | `pydantic-settings` | [14](#14-read-env-with-pydantic-settings) |
| Tell an AI model which JSON to return | `model_json_schema` | [15](#15-json-schema-for-ai-models) |

**When you do not need it:** for data that your own code creates, a normal `@dataclass` is enough.

## 2. Key words

| Word | Simple meaning |
|---|---|
| **Model** | A class that describes data. It inherits from `BaseModel` |
| **Field** | One named value in a model |
| **Validate** | Check the data, and convert it if this is safe |
| **Serialize** or **dump** | Turn a model back into a dict or JSON |
| **Constraint** | A limit, for example "at most 80 characters" |
| **Validator** | A function with your own rule |
| **Alias** | Another name for a field in the outside data |
| **Lax mode** | The default. `"5"` becomes `5` |
| **Strict mode** | No conversion between types. `"5"` is an error for an `int` |
| **JSON Schema** | A standard description of JSON data. Other tools and AI models can read it |

## 3. Your first model

```python
from pydantic import BaseModel


class Book(BaseModel):
    title: str
    pages: int


book = Book(title="Dune", pages="612")
print(book.pages + 1)  # -> 613
print(book)  # -> title='Dune' pages=612
```

The text `"612"` became the number `612`. If the data is wrong, you get a `ValidationError` and no object:

```python
from pydantic import ValidationError

try:
    Book(title="Dune", pages="many")
except ValidationError as error:
    print(error.error_count(), error.errors()[0]["type"])  # -> 1 int_parsing
```

**Main idea:** after a model is created from outside data, the rest of your code can trust its types.

## 4. Required, optional, and default values

A `None` type and a default value are two different things:

| Code | Must be sent? | Can be `None`? |
|---|---|---|
| `name: str` | Yes | No |
| `name: str = "x"` | No | No |
| `name: str \| None` | **Yes** | Yes |
| `name: str \| None = None` | No | Yes |

Use `default_factory` when the value must be new for each object, such as an ID or the current time:

```python
from datetime import UTC, datetime

from pydantic import Field


class Note(BaseModel):
    text: str
    tags: list[str] = []  # safe: each object gets its own copy
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


first, second = Note(text="a"), Note(text="b")
first.tags.append("new")
print(second.tags)  # -> []
```

**Pydantic does not check default values.** `pages: int = "many"` gives no error. Turn on `validate_default` if you need that check.

### Was the field sent, or is it the default?

This matters for an update: "not sent" means keep the old value, but `null` means clear it.

```python
class NoteUpdate(BaseModel):
    text: str | None = None
    color: str | None = None


change = NoteUpdate(color=None)
print(change.model_fields_set)  # -> {'color'}
print(change.model_dump(exclude_unset=True))  # -> {'color': None}
```

New in 2.14: the `MISSING` value says "not sent" directly. Fields with this value are left out of the output.

```python
from pydantic import MISSING


class Options(BaseModel):
    timeout: int | None | MISSING = MISSING


print(Options().model_dump(), Options(timeout=None).model_dump())  # -> {} {'timeout': None}
```

## 5. Types and limits

| Type | Accepts |
|---|---|
| `str`, `int`, `float`, `bool` | The basic values |
| `Decimal` | Exact numbers. Use it for money, never `float` |
| `date`, `datetime`, `timedelta` | Dates and times, also from ISO text |
| `AwareDatetime` | Only a `datetime` with a time zone |
| `Literal["user", "assistant"]` | Only these exact values |
| `Enum` classes | Only the values of the enum |
| `list[int]`, `dict[str, int]`, `set[str]` | Collections. Each value inside is checked too |
| `UUID`, `Path` | IDs and file paths |
| `HttpUrl` | Web addresses |
| `EmailStr` | Email addresses. Needs `pip install "pydantic[email]"` |
| `SecretStr` | Text that stays hidden when you print it |
| `Any` | Everything, with no check |

**Limits** go in `Field` or `Annotated`:

| Limit | Works on | Meaning |
|---|---|---|
| `gt`, `ge`, `lt`, `le` | Numbers, dates | Greater than, greater or equal, less than, less or equal |
| `multiple_of` | Numbers | Must divide exactly |
| `min_length`, `max_length` | Text, lists | Shortest and longest |
| `pattern` | Text | A regular expression |
| `max_digits`, `decimal_places` | `Decimal` | Number of digits |

Give a type a name when you use it more than once:

```python
from typing import Annotated, Literal

from pydantic import StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class Chat(BaseModel):
    title: Title
    role: Literal["user", "assistant"] = "user"
    score: Annotated[int, Field(ge=1, le=5)] = 3


print(Chat(title="  Hello  ").title)  # -> Hello
```

`strip_whitespace` runs first. So a title with only spaces becomes empty, and then `min_length=1` rejects it.

`pattern` uses the Rust regex engine. It is safe from very slow patterns, but it does not support look-ahead, look-behind, or back-references.

### Secrets

```python
from pydantic import SecretStr

key = SecretStr("sk-123")
print(key)  # -> **********
print(key.get_secret_value())  # -> sk-123
```

This stops a key from appearing in logs by accident. It does not encrypt the key.

## 6. Automatic conversion and strict mode

By default, Pydantic converts a value when this is safe:

| Input | Field type | Result |
|---|---|---|
| `"5"` | `int` | `5` |
| `5.0` | `int` | `5` |
| `5.5` | `int` | Error |
| `"yes"`, `"on"`, `1` | `bool` | `True` |
| `"2026-12-26"` | `date` | A date |
| `5` | `str` | **Error.** Numbers do not become text |

Turn conversion off with `strict`. You can do this for one field, one model, or one call:

```python
class Exact(BaseModel):
    count: int = Field(strict=True)


for value in (5, "5"):
    try:
        print(Exact(count=value).count)
    except ValidationError as error:
        print(error.errors()[0]["type"])
# -> 5
# -> int_type
```

**Strict mode treats JSON differently.** JSON has no date type, so strict mode still accepts a date written as text when the input is JSON.

**When to use strict:** for exact data between programs. Do not use it for `.env` files, because every value there is text.

## 7. Your own checks: validators

Try a type or a limit first. Write a validator only when they are not enough.

### Check one field

```python
from pydantic import field_validator


class Account(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def not_admin(cls, value: str) -> str:
        if value.lower() == "admin":
            raise ValueError("This name is reserved.")
        return value


try:
    Account(name="Admin")
except ValidationError as error:
    print(error.errors()[0]["msg"])  # -> Value error, This name is reserved.
```

- **Always return the value.** If you forget, the field becomes `None`.
- Raise `ValueError`. Pydantic turns it into a `ValidationError`.

### Check fields together

```python
from typing import Self

from pydantic import model_validator


class Period(BaseModel):
    start: int
    end: int

    @model_validator(mode="after")
    def in_order(self) -> Self:
        if self.end < self.start:
            raise ValueError("The end is before the start.")
        return self


print(Period(start=1, end=2))  # -> start=1 end=2
```

### When does it run?

| Mode | Runs | Use it to |
|---|---|---|
| `after` (default) | After the type check. The value has the right type | Check a rule. **Use this one first** |
| `before` | Before the type check. The value can be anything | Repair or change the raw input |
| `plain` | Instead of the type check | Replace the check completely |
| `wrap` | Around the type check | Catch an error, or do work on both sides. The slowest |

You can put a validator in a type, and then use it in many models:

```python
from pydantic import AfterValidator, BeforeValidator

Tag = Annotated[str, AfterValidator(str.lower)]
Tags = Annotated[list[Tag], BeforeValidator(lambda v: v.split(",") if isinstance(v, str) else v)]


class Post(BaseModel):
    tags: Tags


print(Post(tags="AI,Python").tags)  # -> ['ai', 'python']
```

**Do not call a database or an API in a validator.** Validators are not async, so they would block the server. Do that check in the service.

## 8. Model settings: ConfigDict

```python
from pydantic import ConfigDict


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str


try:
    Command(name="run", nmae="typo")
except ValidationError as error:
    print(error.errors()[0]["type"])  # -> extra_forbidden
```

| Setting | What it does | Default |
|---|---|---|
| `extra` | Unknown fields: `ignore`, `forbid`, or `allow` | `ignore` |
| `frozen` | You cannot change fields after creation | `False` |
| `strict` | No type conversion | `False` |
| `from_attributes` | Read from an object, not only from a dict. Needed for database rows | `False` |
| `validate_assignment` | Check again when you change a field | `False` |
| `validate_default` | Check default values too | `False` |
| `str_strip_whitespace` | Remove spaces at both ends of all text | `False` |
| `alias_generator` | Create aliases automatically, for example camelCase | None |
| `validate_by_name` | Accept the field name as well as the alias | `False` |
| `arbitrary_types_allowed` | Allow classes that Pydantic does not know | `False` |

**Two defaults that surprise people:**

- Unknown fields are ignored without an error. So a spelling mistake in an optional field is silent.
- `book.pages = "text"` is not checked after creation, unless you set `validate_assignment=True`.

## 9. Read data in, write data out

### In

| Method | Input |
|---|---|
| `Book(title=..., pages=...)` | Values in your code |
| `Book.model_validate(data)` | A dict, or an object with `from_attributes=True` |
| `Book.model_validate_json(text)` | JSON text or bytes. Faster than `json.loads` first |
| `Book.model_construct(...)` | **No checks.** Only for data that you already checked |

### Out

```python
class Sale(BaseModel):
    day: datetime
    note: str | None = None


sale = Sale(day="2026-12-26T10:00:00Z")
print(type(sale.model_dump()["day"]).__name__)  # -> datetime
print(sale.model_dump(mode="json", exclude_none=True))  # -> {'day': '2026-12-26T10:00:00Z'}
print(sale.model_dump_json())  # -> {"day":"2026-12-26T10:00:00Z","note":null}
```

| Option | Meaning |
|---|---|
| `mode="json"` | Return only values that JSON supports |
| `include`, `exclude` | Choose fields |
| `exclude_unset` | Leave out fields that nobody sent. Use it for updates |
| `exclude_none` | Leave out `None` |
| `exclude_defaults` | Leave out values that are equal to the default |
| `by_alias` | Use the alias names |

To copy a model with changes, use `sale.model_copy(update={"note": "x"})`. **The update is not checked.**

### Never show a field

```python
class Person(BaseModel):
    name: str
    password: str = Field(exclude=True, repr=False)


person = Person(name="A", password="secret")
print(person, person.model_dump())  # -> name='A' {'name': 'A'}
```

It is safer to have a separate model for output that does not contain the private field at all.

### Add a calculated field, or change the output

```python
from pydantic import computed_field, field_serializer


class Cost(BaseModel):
    tokens: int
    price: float

    @computed_field
    @property
    def total(self) -> float:
        return self.tokens * self.price

    @field_serializer("price")
    def two_decimals(self, value: float) -> str:
        return f"{value:.2f}"


print(Cost(tokens=2, price=1.5).model_dump())  # -> {'tokens': 2, 'price': '1.50', 'total': 3.0}
```

### Different names outside

```python
from pydantic.alias_generators import to_camel


class Reply(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    created_by: str


print(Reply(createdBy="A").model_dump(by_alias=True))  # -> {'createdBy': 'A'}
print(Reply(created_by="A").model_dump())  # -> {'created_by': 'A'}
```

For one field, use `Field(alias="createdBy")`. Use `validation_alias` only for input and `serialization_alias` only for output.

## 10. Nested models, lists, and choices

A model can contain other models. Pydantic checks all levels:

```python
class Shelf(BaseModel):
    books: list[Book]


shelf = Shelf.model_validate({"books": [{"title": "Dune", "pages": 612}]})
print(shelf.books[0].title)  # -> Dune
```

### One of several shapes

Put a `Literal` field in each model, and name it as the `discriminator`. Pydantic then knows which model to use:

```python
class TextPart(BaseModel):
    type: Literal["text"]
    text: str


class ImagePart(BaseModel):
    type: Literal["image"]
    url: str


class Prompt(BaseModel):
    part: Annotated[TextPart | ImagePart, Field(discriminator="type")]


prompt = Prompt.model_validate({"part": {"type": "image", "url": "cat.png"}})
print(type(prompt.part).__name__)  # -> ImagePart
```

Without a discriminator, Pydantic tries every model and picks the best match. That is slower, and the errors are harder to read.

### A model for a plain list

```python
from pydantic import RootModel


class Names(RootModel[list[str]]):
    pass


print(Names(["a", "b"]).model_dump())  # -> ['a', 'b']
```

### A model with a changeable type

```python
class Page[T](BaseModel):
    items: list[T]
    total: int


print(Page[int](items=["1", "2"], total=2).items)  # -> [1, 2]
```

## 11. Check a value without a model: TypeAdapter

```python
from pydantic import TypeAdapter

numbers = TypeAdapter(list[int])
print(numbers.validate_python(["1", 2]))  # -> [1, 2]
print(numbers.validate_json("[3, 4]"))  # -> [3, 4]
```

It works for every type that Pydantic supports: lists, unions, dataclasses, and `TypedDict`. Create it once at the top of the file, because creating it is slow.

To check the arguments of a function, use `@validate_call`:

```python
from pydantic import validate_call


@validate_call
def repeat(text: str, times: Annotated[int, Field(le=3)]) -> str:
    return text * times


print(repeat("ab", "2"))  # -> abab
```

## 12. Errors

`ValidationError` contains all problems, not only the first one:

```python
try:
    Shelf.model_validate({"books": [{"title": 1, "pages": "x"}]})
except ValidationError as error:
    for problem in error.errors():
        print(problem["loc"], problem["type"])
# -> ('books', 0, 'title') string_type
# -> ('books', 0, 'pages') int_parsing
```

| Part | Meaning |
|---|---|
| `loc` | Where the problem is, as a path |
| `type` | A fixed code. Use it in your code |
| `msg` | Text for people. It can change between versions |
| `input` | The wrong value. **It can contain private data** |

To keep private data out of logs, use `error.errors(include_input=False)`, or set `hide_input_in_errors=True` in the model config. The second one hides the input only in the printed error text.

`ValidationError` is a kind of `ValueError`, so `except ValueError` also catches it.

## 13. Pydantic in FastAPI

FastAPI uses Pydantic for you. See also the [FastAPI notes](fastapi.md).

```python
from fastapi import FastAPI

app = FastAPI()


class BookOut(BaseModel):
    title: str


@app.post("/books")
async def add_book(book: Book) -> BookOut:  # input model -> output model
    return book
```

| You write | FastAPI does |
|---|---|
| `book: Book` as a parameter | Reads the JSON body and checks it. Wrong data returns status `422` |
| `-> BookOut` as the return type | Checks the answer and removes all fields that are not in `BookOut` |
| Both | Creates the API docs at `/docs` |

**Have separate models for input and output.** The return type is your protection: here `pages` never reaches the user.

If your *own* answer does not match the output model, the user gets status `500`, because the mistake is in the server.

## 14. Read .env with pydantic-settings

```bash
pip install pydantic-settings
```

```python
import os

from pydantic_settings import BaseSettings, SettingsConfigDict

os.environ["APP_PORT"] = "9000"


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="APP_", extra="ignore")

    port: int = 8000
    api_key: SecretStr = SecretStr("")


print(AppSettings().port)  # -> 9000
```

**Which value wins?** The first one that exists:

1. A value in the code: `AppSettings(port=1)`
2. An environment variable
3. The `.env` file
4. A file in `secrets_dir`, such as a Docker secret
5. The default value

**Good to know:**

- Upper and lower case do not matter: `APP_PORT` fills `port`.
- **`BaseSettings` rejects unknown names in `.env` by default.** This is different from `BaseModel`. Athena uses `extra="ignore"`, because Docker Compose reads the same file.
- Write lists and dicts as JSON: `APP_HOSTS=["a","b"]`.
- For nested models, set `env_nested_delimiter="__"`, and then write `APP_DB__HOST=...`.
- `env_file=".env"` depends on the folder where you start the program. A full path is safer.
- Default values are checked here. This is also different from `BaseModel`.

## 15. JSON Schema for AI models

```python
class Answer(BaseModel):
    """A short answer with its confidence."""

    text: str = Field(description="At most two sentences")
    confidence: Literal["low", "high"]


print(Answer.model_json_schema()["required"])  # -> ['text', 'confidence']
```

AI models read the field names, the docstring, and each `description`. So good names give better answers.

The OpenAI SDK accepts the model directly:

```text
response = client.responses.parse(model=..., input=..., text_format=Answer)
response.output_parsed   # an Answer object, or None
```

See [Structured Outputs in the OpenAI notes](openai-sdk.md#9-structured-outputs-get-reliable-json).

**The schema checks the shape, not the truth.** The AI model can still put a wrong fact in the right field.

## 16. Keep it fast

Pydantic's core is written in Rust and is fast enough for most programs. If you need more speed:

- Use `model_validate_json(text)`, not `model_validate(json.loads(text))`.
- Create a `TypeAdapter` once, not in each call.
- Add a `discriminator` to unions.
- Avoid `wrap` validators.
- Do not check the same data again between your own functions.

## 17. Common mistakes

| Mistake | Result | Do this |
|---|---|---|
| `name: str \| None` with no default | The field is still required | Add `= None` |
| A validator with no `return` | The field becomes `None` | Return the value |
| `float` for money | Small rounding errors | `Decimal` |
| A spelling mistake in input | Ignored without an error | `extra="forbid"` |
| Changing a field later | Not checked | `validate_assignment=True` |
| `model_copy(update=...)` with outside data | Not checked | `model_validate` |
| Returning a database object with no output model | Private fields can leak | A separate output model |
| Logging a `ValidationError` | Private input appears in the logs | `errors(include_input=False)` |
| A field with a name like `model_dump` | Conflict with Pydantic's own method | Another name, or an alias |

## 18. Old names: do not use

Many examples on the web use Pydantic 1. Its last update was in October 2026, and it has no more support.

| Version 1 | Version 2 |
|---|---|
| `.dict()` | `.model_dump()` |
| `.json()` | `.model_dump_json()` |
| `.parse_obj()` | `.model_validate()` |
| `.parse_raw()` | `.model_validate_json()` |
| `.from_orm()` | `.model_validate()` with `from_attributes=True` |
| `.copy()` | `.model_copy()` |
| `.construct()` | `.model_construct()` |
| `.schema()` | `.model_json_schema()` |
| `@validator` | `@field_validator` |
| `@root_validator` | `@model_validator` |
| `class Config:` | `model_config = ConfigDict(...)` |
| `orm_mode` | `from_attributes` |
| `regex=` | `pattern=` |
| `min_items`, `max_items` | `min_length`, `max_length` |
| `from pydantic import BaseSettings` | `from pydantic_settings import BaseSettings` |

## 19. How Athena uses Pydantic

| Part | Where |
|---|---|
| `BaseSettings`, `SecretStr` for keys and passwords | [`core/config.py`](../../backend/app/core/config.py) |
| `StringConstraints` for a question: no empty text, at most 50,000 characters, no `\x00` | [`api/chat.py`](../../backend/app/api/chat.py) |
| `model_validator`: a request needs a question or a conversation | [`api/chat.py`](../../backend/app/api/chat.py) |
| Output models that hide private columns, `Literal` for roles | [`api/conversations.py`](../../backend/app/api/conversations.py) |
| Nested output models for the Costs page | [`api/costs.py`](../../backend/app/api/costs.py) |
| Table classes that are also Pydantic models | [`adapters/database.py`](../../backend/app/adapters/database.py), see the [SQLModel notes](sqlmodel.md) |

Data inside Athena, such as `Turn` and `TokenUsage`, uses a normal `@dataclass`. Athena creates it, so it needs no check.

## 20. Official links

| Topic | Link |
|---|---|
| Models | <https://pydantic.dev/docs/validation/latest/concepts/models/> |
| Fields | <https://pydantic.dev/docs/validation/latest/concepts/fields/> |
| Types | <https://pydantic.dev/docs/validation/latest/concepts/types/> |
| Validators | <https://pydantic.dev/docs/validation/latest/concepts/validators/> |
| Output | <https://pydantic.dev/docs/validation/latest/concepts/serialization/> |
| All config settings | <https://pydantic.dev/docs/validation/latest/api/pydantic/config/> |
| Conversion table | <https://pydantic.dev/docs/validation/latest/concepts/conversion_table/> |
| Error codes | <https://pydantic.dev/docs/validation/latest/errors/validation_errors/> |
| Settings and `.env` | <https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/> |
| Speed | <https://pydantic.dev/docs/validation/latest/concepts/performance/> |
| Move from version 1 | <https://pydantic.dev/docs/validation/latest/get-started/migration/> |
| What is new in 2.14 | <https://pydantic.dev/articles/pydantic-v2-14-release> |
| All changes | <https://pydantic.dev/docs/validation/latest/get-started/changelog/> |
