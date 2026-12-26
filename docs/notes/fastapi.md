# FastAPI: learning notes

How to build an API with FastAPI, which parts matter, and when to use each part.

**Checked on 2026-12-26** against the official docs and the versions in Athena: `fastapi` 0.168.4, `starlette` 1.11.2, and `uvicorn` 0.58.0. All Python examples were run. They build on each other, so run them from top to bottom.

**How to use this note:** start with [section 1](#1-which-part-do-i-need) to find the right part. Then read only that section. FastAPI uses Pydantic everywhere, so read the [Pydantic notes](pydantic.md) first.

## Contents

1. [Which part do I need?](#1-which-part-do-i-need)
2. [Key words](#2-key-words)
3. [Your first API](#3-your-first-api)
4. [Data from the request](#4-data-from-the-request)
5. [The answer](#5-the-answer)
6. [Errors](#6-errors)
7. [async def or def?](#7-async-def-or-def)
8. [Dependencies](#8-dependencies)
9. [Start and stop](#9-start-and-stop)
10. [Several files: routers](#10-several-files-routers)
11. [Streaming](#11-streaming)
12. [WebSockets](#12-websockets)
13. [Upload files](#13-upload-files)
14. [Work after the answer](#14-work-after-the-answer)
15. [Middleware and CORS](#15-middleware-and-cors)
16. [Login and security](#16-login-and-security)
17. [Serve the web page](#17-serve-the-web-page)
18. [Tests](#18-tests)
19. [Run it for real](#19-run-it-for-real)
20. [Common mistakes](#20-common-mistakes)
21. [Old code: do not copy](#21-old-code-do-not-copy)
22. [How Athena uses FastAPI](#22-how-athena-uses-fastapi)
23. [Official links](#23-official-links)

---

## 1. Which part do I need?

| I want to... | Use | Section |
|---|---|---|
| Read data from the URL | Path and query parameters | [4](#4-data-from-the-request) |
| Read JSON | A Pydantic model as a parameter | [4](#4-data-from-the-request) |
| Hide private fields in the answer | A return type | [5](#5-the-answer) |
| Return "not found" | `HTTPException(404)` | [6](#6-errors) |
| Use the same code in many endpoints | `Depends` | [8](#8-dependencies) |
| Open something once for the whole app | `Depends(..., scope="lifespan")` | [9](#9-start-and-stop) |
| Split the code into files | `APIRouter` | [10](#10-several-files-routers) |
| Show an AI answer word by word | `EventSourceResponse` | [11](#11-streaming) |
| Talk in both directions, live | WebSocket | [12](#12-websockets) |
| Receive a PDF | `UploadFile` | [13](#13-upload-files) |
| Send an email after the answer | `BackgroundTasks` | [14](#14-work-after-the-answer) |
| Let another website call my API | `CORSMiddleware` | [15](#15-middleware-and-cors) |
| Serve a React app | `app.frontend` | [17](#17-serve-the-web-page) |

## 2. Key words

| Word | Simple meaning |
|---|---|
| **Endpoint** | One address and method that your API answers, for example `GET /books`. FastAPI calls it a *path operation* |
| **Method** | What the request wants: `GET` read, `POST` create, `PUT` replace, `PATCH` change, `DELETE` remove |
| **Status code** | A number for the result: `2xx` worked, `4xx` the client made a mistake, `5xx` the server failed |
| **Path parameter** | A part of the address: `/books/5` |
| **Query parameter** | After the `?`: `/books?limit=10` |
| **Body** | Data inside the request, usually JSON |
| **Header** | Extra information with a request or an answer |
| **Dependency** | A function that FastAPI runs for you before the endpoint |
| **Middleware** | Code that runs around every request |
| **Lifespan** | The time from the start of the app to its end |
| **ASGI** | The standard between Python web apps and servers |
| **Uvicorn** | The server program that runs a FastAPI app |
| **Starlette** | The web toolkit under FastAPI |
| **OpenAPI** | A standard description of an API. FastAPI writes it for you |

## 3. Your first API

```bash
pip install "fastapi[standard]"
```

`[standard]` adds the server, file uploads, and the test client. Athena installs only plain `fastapi` and chooses the other packages itself.

```python
from fastapi import FastAPI

app = FastAPI(title="Library")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
```

Save it as `main.py` and start it:

```bash
fastapi dev main.py              # restarts when you change the code
uvicorn main:app --reload        # the same, without fastapi[standard]
```

**Open <http://localhost:8000/docs>.** You can try every endpoint there. FastAPI makes this page from your types.

The examples in this note use the test client. It calls the app without a server:

```python
from fastapi.testclient import TestClient

client = TestClient(app)
print(client.get("/health").json())  # -> {'status': 'ok'}
```

## 4. Data from the request

FastAPI looks at each parameter and decides where to read it:

| You write | FastAPI reads |
|---|---|
| The name is in the path: `/books/{book_id}` | The path |
| A simple type: `limit: int = 10` | The query |
| A Pydantic model: `book: BookIn` | The JSON body |
| `Annotated[..., Header()]`, `Cookie()`, `Form()`, `File()` | That place |

```python
from typing import Annotated

from fastapi import Header, Query
from pydantic import BaseModel, Field


class BookIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    pages: int = Field(gt=0)


@app.get("/books/{book_id}")
async def read_book(
    book_id: int,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    user_agent: Annotated[str | None, Header()] = None,
):
    return {"id": book_id, "limit": limit}


@app.post("/books", status_code=201)
async def add_book(book: BookIn):
    return book


print(client.get("/books/5?limit=20").json())  # -> {'id': 5, 'limit': 20}
print(client.get("/books/5?limit=500").status_code)  # -> 422
print(client.post("/books", json={"title": "Dune", "pages": 612}).status_code)  # -> 201
```

- **Wrong data gets status `422`, and your function does not run.**
- No default value means that the parameter is required.
- Write rules inside `Annotated[...]` and the default value after `=`.
- The header `User-Agent` becomes `user_agent`. FastAPI changes `_` to `-` for you.
- JSON requests must have the header `Content-Type: application/json`.

**Many query parameters?** Put them in a model:

```python
class Page(BaseModel):
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)


@app.get("/authors")
async def list_authors(page: Annotated[Page, Query()]):
    return page


print(client.get("/authors?offset=40").json())  # -> {'limit': 20, 'offset': 40}
```

Without `Query()`, FastAPI expects this model as a JSON body.

### The order of paths matters

FastAPI uses the first path that matches. Put `/users/me` **before** `/users/{user_id}`. Otherwise `me` is read as a user ID.

## 5. The answer

**The return type is your filter.** FastAPI checks the answer and removes all fields that are not in the type:

```python
class UserOut(BaseModel):
    name: str


@app.get("/me")
async def me() -> UserOut:
    return {"name": "A", "password_hash": "secret"}


print(client.get("/me").json())  # -> {'name': 'A'}
```

Without `-> UserOut`, the password hash goes to the client.

If your editor complains that the types are different, use `@app.get("/me", response_model=UserOut)`.

**Status codes to know:**

| Code | Meaning | When |
|---|---|---|
| `200` | OK | The default |
| `201` | Created | After you save something new |
| `202` | Accepted | The work starts now and finishes later |
| `204` | No content | After a delete. Return nothing |
| `400` | Bad request | The request makes no sense |
| `401` | Not logged in | The key or the login is missing or wrong |
| `403` | Not allowed | The user is known, but may not do this |
| `404` | Not found | The thing does not exist |
| `409` | Conflict | For example, the name is already used |
| `413` | Too large | The body is over the limit |
| `422` | Wrong data | FastAPI sends this for you |
| `429` | Too many requests | A rate limit |
| `500` | Server error | A bug in your code |
| `503` | Not available | For example, the database is not running |

**Other kinds of answers:** `HTMLResponse`, `PlainTextResponse`, `RedirectResponse`, and `FileResponse` are in `fastapi.responses`. If you return a response object directly, FastAPI does not check or filter it.

## 6. Errors

```python
from fastapi import HTTPException


@app.get("/movies/{movie_id}")
async def read_movie(movie_id: int):
    raise HTTPException(404, "This movie does not exist.")


answer = client.get("/movies/1")
print(answer.status_code, answer.json())  # -> 404 {'detail': 'This movie does not exist.'}
```

**Use `raise`, not `return`.** With `return`, the client gets status `200`.

### One handler for one kind of error

Do not repeat the same `try` in every endpoint:

```python
from fastapi import Request
from fastapi.responses import JSONResponse


class OutOfStock(Exception):
    pass


store = FastAPI()


@store.exception_handler(OutOfStock)
async def out_of_stock(request: Request, error: OutOfStock) -> JSONResponse:
    return JSONResponse({"detail": "Out of stock."}, 409)


@store.post("/orders")
async def order():
    raise OutOfStock


print(TestClient(store).post("/orders").status_code)  # -> 409
```

**Add handlers and middleware before the app starts.** Later, you get an error. That is why this example has its own app.

This keeps the web code out of your services. A service raises its own error, and the API layer chooses the status code.

### What a 422 looks like

```python
print(client.post("/books", json={"title": "Dune", "pages": 0}).json()["detail"][0]["loc"])
# -> ['body', 'pages']
```

`loc` shows where the problem is. The answer also contains the wrong `input`, so be careful if you log these answers.

**Any other error gives status `500`** with the text "Internal Server Error". The client does not see the details. They are in the server log. Do not use `FastAPI(debug=True)` in production, because it shows them.

## 7. async def or def?

This is the most important choice for speed.

| Your code | Write |
|---|---|
| Uses `await`: async database, async HTTP client, async AI client | `async def` |
| Uses a normal, blocking library | `def` |
| Only does fast work in memory | Either one |
| You are not sure | `def` |

**Why:** all `async def` functions share one thread. While one of them waits with `await`, the others can work. But if one *blocks*, the whole server stops for everyone.

FastAPI runs `def` functions in separate threads, so they can block safely. By default, at most 40 of them run at the same time.

**The worst mistake** is a blocking call inside `async def`:

| Blocks everyone | Use instead |
|---|---|
| `time.sleep(5)` | `await asyncio.sleep(5)` |
| `requests.get(...)` | `await client.get(...)` with an async HTTP client |
| A normal `Session` in SQLModel | `AsyncSession` |
| Reading a large PDF | `await run_in_threadpool(read_pdf, path)` |

```python
from fastapi.concurrency import run_in_threadpool


def slow_work(number: int) -> int:
    return number * 2  # imagine a slow library here


@app.get("/double")
async def double(number: int) -> int:
    return await run_in_threadpool(slow_work, number)


print(client.get("/double?number=4").json())  # -> 8
```

Threads help when code *waits*. For heavy calculation in Python, use a separate process or a worker.

## 8. Dependencies

A dependency is a function that FastAPI runs before your endpoint. It gives the result to the endpoint. Use it for a login check, a database session, or shared parameters.

```python
from fastapi import Depends


async def get_language(accept_language: Annotated[str, Header()] = "en") -> str:
    return accept_language[:2]


Language = Annotated[str, Depends(get_language)]  # give it a name, then use it everywhere


@app.get("/hello")
async def hello(language: Language) -> str:
    return "नमस्ते" if language == "hi" else "Hello"


print(client.get("/hello").json())  # -> Hello
print(client.get("/hello", headers={"Accept-Language": "hi-IN"}).json())  # -> नमस्ते
```

- Write `Depends(get_language)`, not `Depends(get_language())`.
- A dependency can read the path, query, and headers, just like an endpoint.
- A dependency can use other dependencies.
- If two parts of one request need the same dependency, it runs only once.
- A dependency can `raise HTTPException`. Then the endpoint does not run.

### Clean up after use

Put `yield` in the middle. The part after it runs at the end:

```python
def get_session():
    print("open")
    try:
        yield "session"
    finally:
        print("close")


@app.get("/work")
def work(session: Annotated[str, Depends(get_session)]) -> str:
    print("work")
    return session


client.get("/work")
# -> open
# -> work
# -> close
```

If you catch an error in such a dependency, `raise` it again. Otherwise the error is lost, and you cannot find the bug.

### When does the cleanup run?

| `Depends(..., scope=...)` | Cleanup runs |
|---|---|
| `"request"` (default) | After the answer is sent. With streaming, this is after the **whole** stream |
| `"function"` | After your function returns, before the answer is sent |
| `"lifespan"` | When the app stops. See [section 9](#9-start-and-stop) |

### Run a check without using its result

| Where | Code |
|---|---|
| One endpoint | `@app.get("/x", dependencies=[Depends(check)])` |
| One router | `APIRouter(dependencies=[Depends(check)])` |
| The whole app | `FastAPI(dependencies=[Depends(check)])` |

`Depends(..., max_concurrency=5)` limits how many requests use the dependency at the same time. Extra requests wait. This protects a small connection pool.

## 9. Start and stop

Some things should open once and stay open: an HTTP client, a connection pool, or a loaded model.

```python
async def get_shared():
    print("start")
    yield {"requests": 0}
    print("stop")


Shared = Annotated[dict, Depends(get_shared, scope="lifespan")]
shop = FastAPI()


@shop.get("/count")
async def count(shared: Shared) -> int:
    shared["requests"] += 1
    return shared["requests"]


with TestClient(shop) as shop_client:
    print(shop_client.get("/count").json(), shop_client.get("/count").json())
# -> start
# -> 1 2
# -> stop
```

- This is new in version 0.166. The older way is `FastAPI(lifespan=...)` with a context manager. It still works.
- **Use `with TestClient(...)` in tests.** Without `with`, the start and stop code does not run.
- A lifespan dependency can use only other lifespan dependencies.
- With several worker processes, each process has its own copy. So do not keep real data there.

## 10. Several files: routers

```python
from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/tags", tags=["tags"])


@router.get("")
async def list_tags() -> list[str]:
    return ["ai", "python"]


app.include_router(router)
print(client.get("/api/v1/tags").json())  # -> ['ai', 'python']
```

A structure that stays simple:

```text
app/
  main.py        creates the app and includes the routers
  api/           endpoints: read the request, call a service, choose the status code
  services/      the real work. No FastAPI imports here
  adapters/      database, AI provider, and other outside systems
```

**Why keep FastAPI out of the services?** Then a test, a script, or an MCP server can use the same service.

`prefix="/api/v1"` lets you add a `v2` later without breaking old clients.

## 11. Streaming

### Server-Sent Events (SSE)

SSE sends small messages from the server to the browser over one normal HTTP answer. **It is the usual choice for AI chat.**

```python
from collections.abc import AsyncIterator

from fastapi.sse import EventSourceResponse, ServerSentEvent


@app.post("/chat", response_class=EventSourceResponse)
async def chat() -> AsyncIterator[ServerSentEvent]:
    for word in ("Hello", " world"):
        yield ServerSentEvent(event="token", data={"text": word})
    yield ServerSentEvent(event="done", data={})


print(client.post("/chat").text.splitlines()[:2])  # -> ['event: token', 'data: {"text": "Hello"}']
```

**Rules for streams:**

- **After the first message, you cannot change the status code.** It is already `200`. So send problems as an event, for example `event="error"`.
- Check everything you can *before* the first `yield`.
- If the user closes the page, FastAPI cancels your function. Use `finally` to save the work.
- FastAPI sends a small "still here" comment every 15 seconds when nothing happens, so a proxy does not close the connection.
- Do not keep a database session open during a long stream.

**In the browser:** `EventSource` supports only `GET`. For `POST`, read the answer with `fetch`, as Athena does.

### Other streams

| Kind | How |
|---|---|
| One JSON object on each line | `yield` objects, with the return type `AsyncIterator[Item]` and no `response_class` |
| Bytes, for example audio | `response_class=StreamingResponse`, then `yield` bytes |
| A file on disk | `return FileResponse(path)` |

## 12. WebSockets

A WebSocket is an open line in both directions. Use it for live voice, games, or shared editing. For an AI text answer, SSE is simpler.

```python
from fastapi import WebSocket, WebSocketDisconnect


@app.websocket("/ws")
async def echo(socket: WebSocket) -> None:
    await socket.accept()
    try:
        while True:
            await socket.send_text(f"You said: {await socket.receive_text()}")
    except WebSocketDisconnect:
        pass  # the client left


with client.websocket_connect("/ws") as socket:
    socket.send_text("hi")
    print(socket.receive_text())  # -> You said: hi
```

- **CORS does not protect a WebSocket.** Check the `Origin` header yourself before `accept()`.
- With Uvicorn, you also need the `websockets` package. `fastapi[standard]` contains it.

## 13. Upload files

```bash
pip install python-multipart
```

```python
from fastapi import UploadFile


@app.post("/documents", max_body_size=1024 * 1024)
async def upload(file: UploadFile) -> dict:
    start = await file.read(5)
    if start != b"%PDF-":
        raise HTTPException(415, "Send a PDF file.")
    return {"name": file.filename, "size": file.size}


def send(content: bytes):
    return client.post("/documents", files={"file": ("a.pdf", content)})


print(send(b"%PDF-1.7 text").json())  # -> {'name': 'a.pdf', 'size': 13}
print(send(b"hello").status_code)  # -> 415
print(send(b"%PDF-" + b"x" * 2_000_000).status_code)  # -> 413
```

- **Always set `max_body_size`.** The default is no limit, so one huge upload can fill the disk. You can set it for the app, a router, or one endpoint.
- **Do not trust `file.filename` or `file.content_type`.** The client writes them. Never use the file name in a path on your disk. Make your own name, such as a UUID.
- Large files go to a temporary file on disk, not into memory. But `await file.read()` with no number loads the whole file into memory. Read it in parts.
- `file: bytes` always loads everything into memory. Use `UploadFile`.
- You cannot mix a JSON body and a file in one request. Send the other values as `Form()` fields.

## 14. Work after the answer

```python
from fastapi import BackgroundTasks


@app.post("/signup", status_code=202)
async def signup(tasks: BackgroundTasks) -> str:
    tasks.add_task(print, "send the email")
    return "ok"


print(client.post("/signup").json())
# -> send the email
# -> ok
```

The client gets the answer first, and then the task runs. (The test client waits for the task, so here the email comes first.)

| | Background task | Queue, such as Celery |
|---|---|---|
| Setup | None | A queue server and a worker |
| If the app restarts | **The work is lost** | The work continues |
| Tries again after an error | No | Yes |
| Good for | Short, unimportant work | Long or important work |

Give a task an ID, not a database object or session. The task should open its own session.

## 15. Middleware and CORS

Middleware runs around **every** request:

```python
import time

timed = FastAPI()


@timed.middleware("http")
async def add_time(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Seconds"] = f"{time.perf_counter() - start:.3f}"
    return response


print("x-seconds" in TestClient(timed).get("/openapi.json").headers)  # -> True
```

| Ready to use | What it does |
|---|---|
| `CORSMiddleware` | Allows other websites to call your API from a browser |
| `TrustedHostMiddleware` | Accepts only your own host names |
| `GZipMiddleware` | Makes large answers smaller |

- The middleware that you add **last** runs **first**.
- With `call_next`, the time does not include a stream. It stops when the stream starts.
- If you need the result in the endpoint, or only some endpoints need the check, use a dependency.

### CORS

A browser stops website A from reading answers from website B, unless B allows it. CORS is how B allows it.

```text
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://my-site.example"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
```

- An origin is the scheme, host, and port. `http://localhost:5173` and `http://localhost:8000` are different.
- **You do not need CORS** when the page and the API have the same origin. In development, a Vite proxy also avoids it.
- **CORS is not a login.** It does not stop `curl` or other servers. Some simple requests still reach your API, and the browser only hides the answer.

## 16. Login and security

FastAPI has helpers that read the login data. You write the check:

```python
import secrets

from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

TOKEN = "test-token"  # in a real app, read it from the settings


def check_token(login: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]) -> None:
    if not secrets.compare_digest(login.credentials.encode(), TOKEN.encode()):
        raise HTTPException(401, "Wrong token.", {"WWW-Authenticate": "Bearer"})


@app.get("/private", dependencies=[Depends(check_token)])
async def private() -> str:
    return "secret"


print(client.get("/private").status_code)  # -> 401
print(client.get("/private", headers={"Authorization": "Bearer test-token"}).json())  # -> secret
```

| Helper | Reads |
|---|---|
| `HTTPBearer` | `Authorization: Bearer <token>` |
| `APIKeyHeader`, `APIKeyCookie` | A key in a header or a cookie |
| `HTTPBasic` | The name and password window of the browser |
| `OAuth2PasswordBearer` | A token, with a login form on the `/docs` page |

**Security rules:**

- Compare secrets with `secrets.compare_digest`, not `==`.
- Save password hashes, never passwords. The official tutorial uses `pwdlib` with Argon2.
- **Check the owner of each row,** not only the login. Otherwise user A can open `/chats/5` of user B.
- Answer `404`, not `403`, if a user must not know that the row exists.
- With login cookies, protect against requests from other websites. Check the `Origin` header.
- A local app also needs protection. Any website in your browser can send requests to `localhost`.
- `/docs` and `/openapi.json` are public by default. To turn them off, use `FastAPI(openapi_url=None)`.

## 17. Serve the web page

```text
app.frontend("/", directory="dist")
```

This serves a built React app. It is new in version 0.138.

- Your API paths always win over files.
- An unknown address such as `/dashboard` returns `index.html`, so a refresh works in a React app.
- A missing file such as `/app.js` still returns `404`.

`app.mount("/static", StaticFiles(directory="static"))` serves plain files, with no special handling for web apps.

## 18. Tests

```python
def fake_language() -> str:
    return "hi"


app.dependency_overrides[get_language] = fake_language  # replace a dependency
print(client.get("/hello").json())  # -> नमस्ते
app.dependency_overrides.clear()
```

- Tests are normal `def` functions, also for `async def` endpoints.
- The test client raises errors from your code, so you see the real problem. To see the `500` answer instead, use `TestClient(app, raise_server_exceptions=False)`.
- Never call a paid API in a test. Replace it with a fake one.
- The test client needs the `httpx2` package. `fastapi[standard]` contains it.

## 19. Run it for real

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

| Option | Meaning |
|---|---|
| `--host 127.0.0.1` | Only this computer can connect. The default |
| `--host 0.0.0.0` | Everyone who can reach the computer. Needed inside Docker |
| `--reload` | Restart after a code change. Only for development |
| `--workers 4` | Four processes. Each has its own memory |
| `--proxy-headers` | Read the real client address from a proxy. On by default, but only for a proxy on the same computer |

- **Do not publish the app without HTTPS.** Put a proxy such as Caddy or Nginx in front of it.
- For SSE behind Nginx, turn off buffering. Otherwise the text arrives all at once. FastAPI sends the header `X-Accel-Buffering: no` for you.
- In Docker, start with one process. Add more only when one is not enough.
- Lock the version: `fastapi==0.168.4`. FastAPI is still at 0.x, so an update from 0.168 to 0.169 can break things.

## 20. Common mistakes

| Mistake | Result | Do this |
|---|---|---|
| A blocking call in `async def` | The server stops for everyone | `def`, or `run_in_threadpool` |
| No return type | Private fields can leak | `-> UserOut` |
| `return HTTPException(...)` | Status `200` | `raise` |
| `/users/{id}` before `/users/me` | `/users/me` gives `422` | The fixed path first |
| A database table class as input | The client can set private columns | A separate input model |
| `Depends(get_db())` | An error at the start | `Depends(get_db)` |
| Data in a global variable | Lost at a restart, and different in each worker | A database |
| `allow_origins=["*"]` to fix a CORS error | Every website can call your API | List the exact origins |
| Important work in `BackgroundTasks` | Lost at a restart | Save the job in the database first |
| No `max_body_size` | A huge request can fill the memory or disk | Set a limit |
| An error in the middle of a stream | The text just stops | Send an error event |

## 21. Old code: do not copy

| Old | Now |
|---|---|
| `q: str = Query(...)` | `q: Annotated[str, Query()]` |
| `db = Depends(get_db)` | `db: Annotated[Session, Depends(get_db)]` |
| `@app.on_event("startup")` | A lifespan dependency |
| `from sse_starlette import ...` | `from fastapi.sse import EventSourceResponse` |
| `ORJSONResponse`, `UJSONResponse` | A return type. Pydantic makes the JSON quickly |
| `regex=` | `pattern=` |
| `python-jose`, `passlib` | `PyJWT`, `pwdlib` |
| `httpx` for tests | `httpx2` |

## 22. How Athena uses FastAPI

| Part | Where |
|---|---|
| The app, its routers, and the database error handler (`503`) | [`main.py`](../../backend/app/main.py) |
| The AI answer as SSE, with errors as events | [`api/chat.py`](../../backend/app/api/chat.py) |
| PDF upload with a size limit | [`api/documents.py`](../../backend/app/api/documents.py) |
| Return types and `404` | [`api/conversations.py`](../../backend/app/api/conversations.py) |
| The check for other websites, and the web page with its safety headers | [`core/security.py`](../../backend/app/core/security.py) |
| Test client on a separate test database | [`tests/conftest.py`](../../backend/tests/conftest.py) |

**Choices, and the reasons:**

| Choice | Reason |
|---|---|
| Services do not import FastAPI | The MCP server can use them later |
| Services open their own database session | No session stays open while the AI model writes |
| One origin check for the whole app | Other websites must not send requests with the login of the user |
| `TrustedHostMiddleware` for `localhost` | Stops a trick where another website points its name to your computer (DNS rebinding) |
| No CORS | The page and the API have the same origin |

**Ideas for later, not decisions:**

- Only the PDF upload has a size limit. The other endpoints have none.
- `app.frontend` could replace a part of Athena's `WebApp` class. The class also adds safety headers, so this is not a simple swap.

## 23. Official links

| Topic | Link |
|---|---|
| Tutorial | <https://fastapi.tiangolo.com/tutorial/> |
| `async` explained | <https://fastapi.tiangolo.com/async/> |
| Return types | <https://fastapi.tiangolo.com/tutorial/response-model/> |
| Dependencies | <https://fastapi.tiangolo.com/tutorial/dependencies/> |
| Dependencies with `yield` | <https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/> |
| Start and stop | <https://fastapi.tiangolo.com/advanced/lifespan/> |
| Several files | <https://fastapi.tiangolo.com/tutorial/bigger-applications/> |
| Server-Sent Events | <https://fastapi.tiangolo.com/tutorial/server-sent-events/> |
| Upload files | <https://fastapi.tiangolo.com/tutorial/request-files/> |
| Size limits | <https://fastapi.tiangolo.com/advanced/request-body-limits/> |
| CORS | <https://fastapi.tiangolo.com/tutorial/cors/> |
| Security | <https://fastapi.tiangolo.com/tutorial/security/> |
| Serve a frontend | <https://fastapi.tiangolo.com/tutorial/frontend/> |
| Tests | <https://fastapi.tiangolo.com/tutorial/testing/> |
| Docker | <https://fastapi.tiangolo.com/deployment/docker/> |
| Release notes | <https://fastapi.tiangolo.com/release-notes/> |
| Uvicorn settings | <https://uvicorn.dev/settings/> |
