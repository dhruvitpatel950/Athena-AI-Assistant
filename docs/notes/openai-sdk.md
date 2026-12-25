# OpenAI API and Python SDK: learning notes

What OpenAI offers, which fields matter, and when to use each part.

**Checked on 2026-12-25** against the official docs and Python SDK `openai` 3.76.1, the version in Athena. Prices, models, and features change often. Before you build something, open the linked official page.

**How to use this note:** start with [section 1](#1-which-api-do-i-need) to find the right API. Then read only that section.

## Contents

1. [Which API do I need?](#1-which-api-do-i-need)
2. [Key words](#2-key-words)
3. [Set up the SDK](#3-set-up-the-sdk)
4. [Models and prices](#4-models-and-prices)
5. [Responses API: the main API](#5-responses-api-the-main-api)
6. [Streaming](#6-streaming)
7. [Conversation memory](#7-conversation-memory)
8. [Reasoning](#8-reasoning)
9. [Structured Outputs: get reliable JSON](#9-structured-outputs-get-reliable-json)
10. [Tools](#10-tools)
11. [Images, PDFs, audio, and video as input](#11-images-pdfs-audio-and-video-as-input)
12. [Embeddings and search](#12-embeddings-and-search)
13. [Create images](#13-create-images)
14. [Voice and audio](#14-voice-and-audio)
15. [Decisions and moderation](#15-decisions-and-moderation)
16. [Agents](#16-agents)
17. [Save money](#17-save-money)
18. [Long jobs: background, batch, and webhooks](#18-long-jobs-background-batch-and-webhooks)
19. [Errors, retries, and rate limits](#19-errors-retries-and-rate-limits)
20. [Privacy and safety](#20-privacy-and-safety)
21. [Endpoint and SDK list](#21-endpoint-and-sdk-list)
22. [Retired: do not use](#22-retired-do-not-use)
23. [What this means for Athena](#23-what-this-means-for-athena)
24. [Official links](#24-official-links)

---

## 1. Which API do I need?

| I want to... | Use | Section |
|---|---|---|
| Chat, write, summarize, or answer questions | Responses API | [5](#5-responses-api-the-main-api) |
| Show the answer word by word | Responses with `stream=True` | [6](#6-streaming) |
| Get JSON that matches my schema | Structured Outputs | [9](#9-structured-outputs-get-reliable-json) |
| Let the model call my Python code | Function calling | [10](#10-tools) |
| Connect the model to an MCP server | `mcp` tool | [10](#10-tools) |
| Search the web with sources | `web_search` tool | [10](#10-tools) |
| Read a PDF or an image | `input_file` or `input_image` | [11](#11-images-pdfs-audio-and-video-as-input) |
| Search my own documents (RAG) | Embeddings with my database, or OpenAI vector stores | [12](#12-embeddings-and-search) |
| Create or edit an image | Images API | [13](#13-create-images) |
| Turn a recording into text | `gpt-transcribe` | [14](#14-voice-and-audio) |
| Talk with the assistant live | GPT-Live or Realtime API | [14](#14-voice-and-audio) |
| Get a fast yes/no, choice, or score | Decisions API | [15](#15-decisions-and-moderation) |
| Check for harmful content | Moderation API (free) | [15](#15-decisions-and-moderation) |
| Build an agent with many steps | Agents SDK or Agents API | [16](#16-agents) |
| Run many requests at half price | Batch API | [18](#18-long-jobs-background-batch-and-webhooks) |

## 2. Key words

| Word | Simple meaning |
|---|---|
| **Token** | A small piece of text. You pay for each token |
| **Input tokens** | Everything you send: rules, history, files, and tool definitions |
| **Output tokens** | Everything the model writes, including hidden reasoning tokens |
| **Reasoning tokens** | Hidden "thinking" tokens. You do not see them, but you pay for them as output |
| **Cached tokens** | Input that OpenAI processed recently. It costs much less |
| **Context window** | The most tokens that fit in one request: input + reasoning + output |
| **Tool call** | The model asks to run something, for example a search or your function |
| **Item** | One entry in the input or output: a message, a tool call, or reasoning |
| **Snapshot** | A fixed version of a model that does not change |
| **Streaming** | The answer arrives in small pieces |

## 3. Set up the SDK

```bash
pip install openai
```

Keep the key in the `OPENAI_API_KEY` environment variable. Never put it in code or in the browser.

```python
from openai import OpenAI

client = OpenAI()  # reads OPENAI_API_KEY

response = client.responses.create(model="gpt-6-luna", input="Say hello.")
print(response.output_text)
```

Use `AsyncOpenAI` in async code such as FastAPI. The methods are the same, with `await`.

**Useful client options:**

| Option | What it does | Default |
|---|---|---|
| `api_key` | Your key | `OPENAI_API_KEY` |
| `organization`, `project` | Which organization or project the request belongs to | From the key |
| `base_url` | Another server address, for example a test server | OpenAI |
| `timeout` | How long to wait | 10 minutes |
| `max_retries` | Automatic retries | 2 |
| `admin_api_key` | Key for organization management only | `OPENAI_ADMIN_KEY` |
| `webhook_secret` | Checks that a webhook came from OpenAI | `OPENAI_WEBHOOK_SECRET` |
| `default_headers`, `http_client` | Custom headers or connection settings | None |

**Useful habits:**

- Change options for one call: `client.with_options(timeout=30, max_retries=0).responses.create(...)`.
- Read response headers: `client.responses.with_raw_response.create(...)`.
- Log `response._request_id`. OpenAI support asks for it.
- Lists load page by page. A `for` loop over `client.files.list()` gets all pages.
- Close the client when you finish: `with OpenAI() as client:`.

## 4. Models and prices

### The four main models

Prices are in USD per 1 million tokens, with standard processing.

| Model | Best for | Input | Cached input | Output |
|---|---|---:|---:|---:|
| `gpt-6-luna` | Small, frequent tasks. The cheapest | $0.10 | $0.01 | $0.50 |
| `gpt-6.1-terra` | Charts, screenshots, computer use, clear writing | $1.00 | $0.05 | $5.00 |
| `gpt-6.2-sol` | Everyday work, coding, agents. OpenAI's suggested start for most API work | $2.00 | $0.10 | $10.00 |
| `gpt-6.3-astra` | The hardest work. The only one that reads audio and video | $8.00 | $0.40 | $40.00 |

All four have:

- a context window of 1,050,000 tokens, with at most 922,000 input tokens and 128,000 output tokens
- text and image input, and text output
- streaming, Structured Outputs, function calling, and the built-in tools

**Price rules to remember:**

- **Long input costs more.** Above 272,000 input tokens, the *whole* request costs 2 times more for input and 1.5 times more for output.
- **Writing to the cache costs more than normal input:** 1.25 times for 30 minutes, or 2.5 times for 12 hours. See [section 17](#17-save-money).
- **Some tools have their own fee.** See [section 10](#10-tools).

**Example:** 2,000 input tokens and 500 output tokens, with no cache:

| Model | Cost of one answer | Cost of 1,000 answers |
|---|---:|---:|
| `gpt-6-luna` | $0.00045 | $0.45 |
| `gpt-6.2-sol` | $0.009 | $9.00 |
| `gpt-6.3-astra` | $0.036 | $36.00 |

### Other models

| Job | Model | Price |
|---|---|---|
| Embeddings | `text-embedding-3-small` | $0.02 per 1M tokens |
| Embeddings, higher quality | `text-embedding-3-large` | $0.13 per 1M tokens |
| Images | `gpt-image-2.6-flare` (fast), `gpt-image-2.6-sunburst` (detailed) | $5 text input, $8 image input, $30 image output per 1M tokens |
| Recording to text | `gpt-transcribe` | $0.0045 per minute |
| Live speech to text | `gpt-live-transcribe` | $0.017 per minute |
| Live translation | `gpt-realtime-translate` | $0.034 per minute |
| Live voice conversation | `gpt-live-1.2` | $0.05 per minute, plus the backend model |
| Voice agent | `gpt-realtime-2.1`, `gpt-realtime-2.1-mini` | Per audio token |
| Moderation | `omni-moderation-latest` | Free |

OpenAI also has:

- open-weight models that you can run yourself: `gpt-oss-120b` and `gpt-oss-20b`
- special models for cybersecurity, life sciences, law, and healthcare. Some need approval

To see the models that your key can use, run `client.models.list()`. Check `shutdown_date` on a model before you depend on it.

## 5. Responses API: the main API

`POST /v1/responses`, or `client.responses.create(...)`.

OpenAI recommends it for all new projects. The older Chat Completions API still works, but it has fewer tools. For example, `gpt-6.1-terra` can call tools only through Responses.

```python
response = client.responses.create(
    model="gpt-6-luna",
    instructions="You are a calm assistant. Keep answers short.",
    input=[
        {"role": "user", "content": "What is RAG?"},
        {"role": "assistant", "content": "It is search plus an answer from a model."},
        {"role": "user", "content": "Give me one example."},
    ],
    reasoning={"effort": "low"},
    max_output_tokens=2000,
    store=False,
)
print(response.output_text)
print(response.usage)
```

### Roles

| Role | Who writes it | Priority |
|---|---|---|
| `developer` | You, the app builder. Rules and business logic | Higher |
| `user` | The person who uses the app | Lower |
| `assistant` | The model's earlier answers | None |

`instructions` also holds your rules, but only for one request. A `developer` message stays in the history.

### Request fields

**The fields you use most:**

| Field | What it does |
|---|---|
| `model` | Which model answers |
| `input` | A string, or a list of messages, files, images, and tool results |
| `instructions` | Rules for this request only |
| `stream` | `True` sends the answer in pieces. `stream_options` holds a small extra setting |
| `max_output_tokens` | Limit for the answer *and* the hidden reasoning. If it is too low, the answer stops early |
| `reasoning` | How much the model thinks. See [section 8](#8-reasoning) |
| `text` | `format` for JSON output, `verbosity` for `low`, `medium`, or `high` detail |
| `tools` | Tools that the model may use |
| `tool_choice` | `auto`, `none`, `required`, or one named tool |
| `store` | Keep the response at OpenAI. **The default is `True`** |

**Conversation:**

| Field | What it does |
|---|---|
| `previous_response_id` | Continue from an earlier stored response |
| `conversation` | Attach to a saved conversation. You cannot use both |
| `context_management` | Shorten long history automatically (compaction) |
| `truncation` | `disabled` (default) gives an error when the input is too long. `auto` drops the oldest items |

**Tools and output:**

| Field | What it does |
|---|---|
| `parallel_tool_calls` | Allow several tool calls at once |
| `max_tool_calls` | Limit for *built-in* tool calls. You must limit your own functions yourself |
| `include` | Ask for extra data, for example `file_search_call.results` or `web_search_call.action.sources` |
| `top_logprobs` | Show how likely each token was, from 0 to 20 options |
| `temperature`, `top_p` | Randomness. Change only one. Some reasoning models reject both |
| `image` | Compression settings for images in the context |

**Cost and speed:**

| Field | What it does |
|---|---|
| `service_tier` | `auto`, `default`, `flex`, `fast`, or `ultrafast`. See [section 17](#17-save-money) |
| `prompt_cache_key` | Groups similar requests, so the cache works better |
| `prompt_cache_options` | Cache `mode`, `ttl`, and `prewarm` |
| `background`, `background_options` | Run without waiting. See [section 18](#18-long-jobs-background-batch-and-webhooks) |

**Safety and records:**

| Field | What it does |
|---|---|
| `metadata` | Up to 16 labels of your own |
| `safety_identifier` | A hashed ID for each end user. Never send a real name or email |
| `moderation` | Check the input and output in the same request |
| `access_programs`, `storage_routing` | For approved cybersecurity access and special enterprise storage |

**Old fields:** `user` (use `safety_identifier` and `prompt_cache_key`), `prompt_cache_retention` (use `prompt_cache_options`), and `prompt` (saved prompts are retired).

### What comes back

| Field | Meaning |
|---|---|
| `output_text` | All answer text in one string. An SDK helper |
| `output` | The full list of items: reasoning, tool calls, and messages |
| `status` | `completed`, `incomplete`, `failed`, `in_progress`, `queued`, or `cancelled` |
| `incomplete_details` | Why it stopped, for example `max_output_tokens` |
| `error` | What failed |
| `usage` | Token counts for the cost |
| `id` | Use it to continue or to load the response later |
| `service_tier` | The tier that was *really* used. It can differ from your request |

> **Common mistake:** do not read `output[0].content[0].text`. The first item can be reasoning or a tool call. Use `output_text`.

**Token counts:**

```python
usage = response.usage
usage.input_tokens                               # all input, including cached
usage.input_tokens_details.cached_tokens         # read from the cache
usage.input_tokens_details.cache_write_tokens    # written to the cache
usage.output_tokens                              # all output, including reasoning
usage.output_tokens_details.reasoning_tokens     # the hidden part
```

### Related methods

| Method | What it does |
|---|---|
| `responses.retrieve(id)` | Load a stored response |
| `responses.delete(id)` | Delete it |
| `responses.cancel(id)` | Stop a background response |
| `responses.parse(...)` | Get a Pydantic object. See [section 9](#9-structured-outputs-get-reliable-json) |
| `responses.stream(...)` | Streaming with extra helpers |
| `responses.compact(...)` | Shorten a long history |
| `responses.input_tokens.count(...)` | Count the input tokens before you send |
| `responses.input_items.list(id)` | List what was sent |
| `responses.connect()` | WebSocket connection for long work with many tool calls |

## 6. Streaming

```python
stream = client.responses.create(model="gpt-6-luna", input="Tell me a story.", stream=True)
for event in stream:
    if event.type == "response.output_text.delta":
        print(event.delta, end="", flush=True)
    elif event.type == "response.completed":
        print(event.response.usage)
    elif event.type in ("response.incomplete", "response.failed", "error"):
        print("The answer did not finish.")
```

**Events to know:**

| Event | Meaning |
|---|---|
| `response.created` | Started |
| `response.output_text.delta` | The next piece of text |
| `response.output_text.done` | One text part ended. The response can still fail |
| `response.refusal.delta` | The model is refusing. This is a piece of the refusal text |
| `response.completed` | Success. The usage is here |
| `response.incomplete` | Stopped early |
| `response.failed`, `error` | Failed |
| `response.output_item.added` / `.done` | A new item, such as a tool call, started or ended |
| `response.function_call_arguments.delta` / `.done` | Arguments for your function |
| `response.reasoning_summary_text.delta` | A piece of the reasoning summary |

Built-in tools have their own events, for example `response.web_search_call.searching`, `response.file_search_call.completed`, and `response.mcp_call.failed`.

> **Common mistake:** the loop can end with no error although the answer is not finished. An answer is complete only after `response.completed`.

## 7. Conversation memory

The model remembers nothing between requests. Someone must keep the history:

| Way | Who keeps the history | Good | Bad |
|---|---|---|---|
| **Send the history yourself** | You | Full control. Works with `store=False` | More code |
| **`previous_response_id`** | OpenAI, 30 days by default | Very little code | You depend on OpenAI's copy |
| **Conversations API** | OpenAI, until you delete it | Works across devices | Private text stays at OpenAI |

You pay for the full history as input each time, with all three ways. `previous_response_id` does not make it free.

**When the history gets long:**

- Send only the last messages. Athena does this.
- Use compaction. OpenAI replaces old history with a short, encrypted item:

```python
response = client.responses.create(
    model="gpt-6.2-sol",
    input=history,
    context_management=[{"type": "compaction", "compact_threshold": 200_000}],
    store=False,
)
```

**With tools or reasoning:** if you keep the history yourself, send back every item from `response.output`, not only the text.

## 8. Reasoning

```python
response = client.responses.create(
    model="gpt-6.2-sol",
    reasoning={"effort": "medium", "summary": "auto"},
    input="Plan a database migration without downtime.",
)
```

| Effort | Use it for |
|---|---|
| `none` | Speed. No thinking |
| `low` | Chat, simple tools, and drafts |
| `medium` | The default. Planning, coding, and research |
| `high` | Hard debugging and deep planning |
| `xhigh`, `max` | Very hard work. Slow and expensive |

- `minimal` exists only for some older models.
- `gpt-6-luna` and `gpt-6.1-terra` accept `none`. `gpt-6.2-sol` and `gpt-6.3-astra` do not.
- More effort means more hidden output tokens, so it costs more.

**Other reasoning options:**

| Option | Meaning |
|---|---|
| `summary` | A short summary of the thinking. The real reasoning stays hidden |
| `context` | `current_turn` or `all_turns`: how much earlier reasoning the model sees |
| `mode: "pro"` | More work for hard tasks, on some models. Not on `gpt-6.3-astra` |
| Persistent reasoning (beta) | `gpt-6.3-astra` works on one goal for up to 24 hours. It can use many tokens |

## 9. Structured Outputs: get reliable JSON

Use this when code reads the answer, not a person.

```python
from pydantic import BaseModel

class Invoice(BaseModel):
    company: str
    total: float
    currency: str

response = client.responses.parse(
    model="gpt-6-luna",
    input="Invoice from Acme. Total: 120.50 EUR.",
    text_format=Invoice,
)
invoice = response.output_parsed  # an Invoice object, or None
```

**Schema rules:**

- The top level must be an object, not a list or a union.
- Every object needs `additionalProperties: false`. The SDK adds this for Pydantic models.
- Every field must be required. For an optional value, allow `null`.
- At most 10 levels deep, 5,000 properties, and 1,000 enum values.

**Still check for:** a refusal, an incomplete answer, and wrong values. The schema guarantees the *shape*, not the *truth*.

**JSON mode** (`json_object`) is older. It gives valid JSON but does not follow your schema. Prefer Structured Outputs.

## 10. Tools

### All tools at a glance

| Tool `type` | What it does | Who runs it | Extra cost |
|---|---|---|---|
| `function` | Calls your code with JSON arguments | You | None |
| `custom` | Calls your code with free text | You | None |
| `mcp` | Uses tools from an MCP server | The MCP server | None |
| `web_search` | Searches the web, with sources | OpenAI | $10 per 1,000 calls, plus tokens |
| `file_search` | Searches files in OpenAI vector stores | OpenAI | $2.50 per 1,000 calls, plus storage |
| `code_interpreter` | Runs Python in a sandbox | OpenAI | From $0.03 per 20-minute session |
| `shell` | Runs terminal commands | OpenAI or you | Same as above when OpenAI runs it |
| `image_generation` | Creates or edits images in a chat | OpenAI | Image tokens |
| `computer` | Controls a browser or desktop with screenshots | You | None |
| `apply_patch` | Suggests file changes as diffs | You | None |
| `video_read` | Looks at parts of a video. Only `gpt-6.3-astra` | OpenAI or you | None |
| `tool_search` | Loads tools only when needed. Helps with many tools | OpenAI or you | None |
| `namespace` | Groups related functions | None | None |
| `programmatic_tool_calling` | The model writes JavaScript that calls many tools | OpenAI | None |
| `clock` | Lets the model check the time in persistent reasoning | OpenAI | None |

"None" means no separate tool fee. You still pay for all tokens.

**Skills** are not a separate tool. A skill is a folder with a `SKILL.md` file that you attach to the `shell` tool.

### Function calling

The model never runs your code. It only asks. Your app decides and runs it.

1. Send the question and the tool definitions.
2. The model returns a `function_call` with a name and arguments.
3. Your code checks the arguments and runs the function.
4. Send the result back with the same `call_id`.
5. The model writes the answer, or asks for another call.

```python
import json

tools = [{
    "type": "function",
    "name": "get_weather",
    "description": "Get the current weather for a city.",
    "parameters": {
        "type": "object",
        "properties": {"city": {"type": "string"}},
        "required": ["city"],
        "additionalProperties": False,
    },
    "strict": True,
}]
messages = [{"role": "user", "content": "What is the weather in Surat?"}]

for _ in range(5):  # always set a limit
    response = client.responses.create(model="gpt-6-luna", input=messages, tools=tools)
    messages += response.output  # keep every item, also reasoning
    calls = [item for item in response.output if item.type == "function_call"]
    if not calls:
        break
    for call in calls:
        result = get_weather(**json.loads(call.arguments))
        messages.append({
            "type": "function_call_output",
            "call_id": call.call_id,
            "output": json.dumps(result),
        })
print(response.output_text)
```

**Good habits:**

- Write a clear name and description. The model chooses a tool from them.
- Use `strict: True`, so the arguments match your schema.
- Treat arguments as untrusted input. Check permissions in your code, not in the prompt.
- Set a limit for calls and for time.
- Ask the user before an action that changes or sends something.

Extra options: `async: true` lets the model continue while your slow tool runs. `defer_loading: true` hides a tool until `tool_search` finds it.

### MCP server

```python
response = client.responses.create(
    model="gpt-6.2-sol",
    input="How do I stream a response?",
    tools=[{
        "type": "mcp",
        "server_label": "openai_docs",
        "server_url": "https://developers.openai.com/mcp",
        "allowed_tools": ["search_openai_docs"],
        "require_approval": "never",
    }],
)
```

- OpenAI's servers call the MCP server. So a server on `localhost` does not work with `server_url`. Use Secure MCP Tunnel (`tunnel_id`), or connect to the server from your own app and offer its tools as functions.
- By default, OpenAI asks for your approval before it sends data to the server. Use `never` only for servers that you trust.
- `allowed_tools` saves tokens and reduces risk.
- The ready-made connectors (`connector_gmail`, `connector_googledrive`, and others) are deprecated for models released after September 1, 2026.

### Web search

```python
response = client.responses.create(
    model="gpt-6.2-sol",
    input="What changed in the latest PostgreSQL release?",
    tools=[{
        "type": "web_search",
        "search_context_size": "low",
        "filters": {"allowed_domains": ["postgresql.org"]},
    }],
)
```

- Options: `search_context_size`, `filters.allowed_domains`, `user_location`, `external_web_access`, `search_content_types`, and `image_settings`.
- The links are in the `annotations` of the text. If you show web results to users, you **must** show clickable sources.

### Code Interpreter and shell

- The container is deleted after 20 minutes without use. Download your files before that.
- Sizes: `1g`, `4g`, `16g`, and `64g`. The price per 20 minutes is $0.03, $0.12, $0.48, and $1.92.
- Hosted containers have no internet access by default.
- If you run `shell` on your own computer, use a sandbox. The model can run any command.

## 11. Images, PDFs, audio, and video as input

```python
uploaded = client.files.create(file=open("report.pdf", "rb"), purpose="user_data")

response = client.responses.create(
    model="gpt-6.1-terra",
    input=[{
        "role": "user",
        "content": [
            {"type": "input_file", "file_id": uploaded.id},
            {"type": "input_image", "image_url": "https://example.com/chart.png", "detail": "auto"},
            {"type": "input_text", "text": "Does the chart match the report?"},
        ],
    }],
)
```

| Input | How to send it | Limits |
|---|---|---|
| **Image** | URL, base64, or file ID | PNG, JPEG, WEBP, or still GIF. Up to 1,500 images and 512 MB per request |
| **PDF** | URL, base64, or file ID | 50 MB for all files in one request. The model gets the text *and* an image of each page |
| **Word, PowerPoint, text, code** | Same | Text only. Pictures inside are ignored. Convert to PDF to keep them |
| **Excel, CSV** | Same | Only about the first 1,000 rows of each sheet |
| **Audio** | Base64 or file ID | Only `gpt-6.3-astra` |
| **Video** | `video_read` tool | Only `gpt-6.3-astra` |

A PDF can use many tokens, because each page is also an image. Set `detail` to `low` to pay less.

**Files API:** one file can be up to 512 MB. Files stay until you delete them, except batch files, which expire after 30 days. Set `expires_after` to delete a file automatically. Purposes: `user_data` for model input, `batch`, `vision`, and older ones (`assistants`, `fine-tune`, `evals`). Use the Uploads API to send a large file in parts.

## 12. Embeddings and search

An embedding is a list of numbers that holds the meaning of a text. Texts with a similar meaning have similar numbers.

```python
result = client.embeddings.create(
    model="text-embedding-3-small",
    input=["First chunk of text", "Second chunk of text"],
)
vectors = [item.embedding for item in result.data]
```

| | `text-embedding-3-small` | `text-embedding-3-large` |
|---|---|---|
| Numbers per vector | 1,536 | 3,072 |
| Price per 1M tokens | $0.02 | $0.13 |
| Quality score (MTEB) | 62.3% | 64.6% |

- **Limits:** 8,192 tokens for each text, and 300,000 tokens for one request.
- **`dimensions`** makes the vector shorter. It saves space and loses a little quality.
- Compare vectors with cosine similarity.
- Use the same model for documents and questions. If you change the model, embed everything again.
- The full text goes to OpenAI.

### Or let OpenAI do the search

With **vector stores**, OpenAI makes the chunks and embeddings, and runs the search.

```python
store = client.vector_stores.create(name="Books")
client.vector_stores.files.upload_and_poll(vector_store_id=store.id, file=open("book.pdf", "rb"))
found = client.vector_stores.search(vector_store_id=store.id, query="What is a mutex?")
```

| | Your own RAG (Athena) | OpenAI vector stores |
|---|---|---|
| Work | More | Very little |
| Control over chunks and pages | Full | Small: chunk size and overlap only |
| Where files live | Your computer | OpenAI |
| Cost | Embedding tokens | $0.10 per GB per day after 1 GB, plus $2.50 per 1,000 `file_search` calls |

The default chunk size is 800 tokens with an overlap of 400. You can add up to 16 `attributes` to a file and filter by them.

## 13. Create images

```python
import base64

image = client.images.generate(
    model="gpt-image-2.6-flare",
    prompt="A small owl made of folded blue paper, plain white background",
    size="1024x1024",
    quality="medium",
)
with open("owl.png", "wb") as file:
    file.write(base64.b64decode(image.data[0].b64_json))
```

- `images.generate` makes a new image. `images.edit` changes up to 16 input images. An optional `mask` marks the area to change.
- **Main options:** `size`, `quality` (`low` to `max`), `output_format` (`png`, `webp`, `jpeg`, `gif`, `svg`), `background`, `n` (1 to 10), `complexity`, and `partial_images` for streaming.
- For image edits inside a chat, use the `image_generation` tool.
- OpenAI may ask you to verify your organization first.

## 14. Voice and audio

| Need | Use |
|---|---|
| Natural live conversation. It can listen while it speaks | **GPT-Live**: `gpt-live-1.2`. A second model does the hard work |
| Voice agent with direct control of audio and tools | **Realtime API**: `gpt-realtime-2.1` |
| Recording to text | `client.audio.transcriptions.create` with `gpt-transcribe` |
| Live captions | Realtime transcription: `gpt-live-transcribe` |
| Live translation | `gpt-realtime-translate` |
| Questions about a recording, including tone and sounds | `gpt-6.3-astra` in Responses |
| Text to speech | Realtime API. The simple speech endpoint loses all its models on January 6, 2027 |

```python
with open("meeting.mp3", "rb") as audio:
    transcript = client.audio.transcriptions.create(
        model="gpt-transcribe",
        file=audio,
        languages=["en", "hi"],
        keywords=["Athena", "Qdrant"],
    )
print(transcript.text)
```

- A recording can be up to 25 MB.
- **Connections:** WebRTC for browsers, WebSocket for servers, and SIP for phone calls.
- In the browser, use a short-lived client secret from your server. Never send your real API key to the browser.
- Tell users that the voice is AI.

## 15. Decisions and moderation

### Decisions API

It gives fast, typed answers. OpenAI says it is about 10 times faster than Responses. It works only with `gpt-6-luna`.

```python
result = client.decisions.create(
    model="gpt-6-luna",
    input="Please delete all my files from last year.",
    questions=[
        {"name": "risky", "type": "predicate", "instructions": "The user asks to delete data."},
        {
            "name": "area",
            "type": "choice",
            "instructions": "Which part of the app should handle this?",
            "choices": [{"value": "files"}, {"value": "chat"}, {"value": "billing"}],
        },
    ],
)
```

| Question type | Answer |
|---|---|
| `predicate` | How likely it is that something is true, from 0 to 1 |
| `choice` | One of your options |
| `score` | A score on your levels, for example low to high |

One request can hold up to 400 questions. Good for routing, sorting, and checks.

### Moderation API

Free. It checks text and images for harmful content.

```python
check = client.moderations.create(model="omni-moderation-latest", input="Some text")
print(check.results[0].flagged)
```

## 16. Agents

An agent is a model that works in a loop: think, use a tool, look at the result, and repeat.

| | Responses API | Agents SDK | Agents API (beta) |
|---|---|---|---|
| What it is | Direct model calls | A separate Python package | OpenAI runs the agent for you |
| Who runs the loop | You | The SDK, in your app | OpenAI |
| Where the history is | Your choice | Your choice | OpenAI |
| Best for | Full control | Custom agents with handoffs and guardrails | Long tasks in a managed sandbox |
| Your work | High | Medium | Low |

**Agents SDK example** (`pip install openai-agents`):

```python
from agents import Agent, Runner, function_tool

@function_tool
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b

agent = Agent(name="Math helper", instructions="Use the tool for sums.", tools=[add])
result = Runner.run_sync(agent, "What is 12 + 30?")
print(result.final_output)
```

It also has **handoffs** (one agent passes work to another), **guardrails** (checks), human approval, sessions, and **tracing** (a record of each step). Tracing is on by default and sends data to OpenAI.

**Agents API words:** *agent* (model, rules, and tools), *environment* (the sandbox), *session* (one piece of work), and *events* (what happens). It also has automations, memory stores, and vaults for secrets. It does not support Zero Data Retention.

**Multi-agent in Responses (beta):** one model starts helper agents that work at the same time. Faster for work that you can split, but it uses more tokens.

**ChatKit** gives you a ready-made chat interface.

## 17. Save money

Try these in order:

1. **Use a smaller model.** `gpt-6-luna` costs 20 times less than `gpt-6.2-sol`.
2. **Lower the reasoning effort.** It reduces hidden output tokens.
3. **Send less.** Shorter history, fewer tools, and only the useful document parts.
4. **Use the prompt cache.** See below.
5. **Wait longer.** Batch and background windows cost less.
6. **Set a limit** in the OpenAI dashboard for the organization, the project, or one key.

### Prompt cache

If two requests start with exactly the same text, OpenAI reuses the first part. It is on by default.

- The start must be **exactly** the same and at least 1,024 tokens long (for GPT-5.6 and later).
- Put fixed text first: rules, tools, and documents. Put changing text last: the date and the new question.
- A changed model, tool list, or reasoning effort can break the match.
- A cached token costs 90% to 95% less.
- From GPT-6.2, OpenAI never caches top-level `instructions`. For long rules, use a `developer` message at the start of `input`.
- Check `usage.input_tokens_details.cached_tokens` to see if it works.

### Processing tiers

| Choice | Price | Speed |
|---|---|---|
| `service_tier="default"` | Normal | Normal |
| `service_tier="fast"` | 2 times for the current models | Faster |
| `service_tier="ultrafast"` | More, on some models | Fastest. Needs access |
| `service_tier="flex"` | Half | Slow and sometimes not available. OpenAI is ending it |
| Background, 2 hours | 30% less | Within about 2 hours |
| Background, 8 hours | 40% less | Within about 8 hours |
| Batch API | 50% less | Within 24 hours |

`auto` is the default, and it follows your project setting. Set `default` to be sure that you pay normal prices.

## 18. Long jobs: background, batch, and webhooks

### Background: one long job

```python
job = client.responses.create(
    model="gpt-6.2-sol",
    input="Review this long document...",
    background=True,
    background_options={"completion_window": "8h"},
    service_tier="default",
)
job = client.responses.retrieve(job.id)  # later: check job.status
```

OpenAI keeps the data for a short time, even with `store=False`.

### Batch: many separate jobs

1. Write a `.jsonl` file with one request on each line. Give each one a unique `custom_id`.
2. Upload it with `purpose="batch"`.
3. Start it with `client.batches.create(input_file_id=..., endpoint="/v1/responses", completion_window="24h")`.
4. Check the status, then download `output_file_id`. Also read `error_file_id`.

The results can come in a different order, so match them by `custom_id`. One file can use only one model.

It works for responses, chat completions, embeddings, moderation, and images. A good fit is embedding a large library.

### Webhooks: OpenAI calls you

OpenAI sends an HTTP request to your server when something ends, for example `response.completed` or `batch.completed`.

- Your server needs a public address.
- Always check the signature: `client.webhooks.unwrap(body, headers)`.
- Answer quickly with a `2xx` status, and do the work later.
- The same event can arrive twice. Use the `webhook-id` header to find duplicates.

## 19. Errors, retries, and rate limits

| Status | SDK error | Usual cause | Retry? |
|---|---|---|---|
| 400 | `BadRequestError` | Wrong field or too much input | No. Fix the request |
| 401 | `AuthenticationError` | Wrong key | No |
| 403 | `PermissionDeniedError` | No access | No |
| 404 | `NotFoundError` | Wrong ID, or no access to the model | No |
| 409 | `ConflictError` | Two changes at the same time | Yes |
| 422 | `UnprocessableEntityError` | The format is right, but OpenAI cannot process the data | The docs say to try again. The SDK does not do it for you |
| 429 | `RateLimitError` | Too fast, **or** no credit, **or** spend limit reached | Only if you were too fast |
| 500 and above | `InternalServerError` | A problem at OpenAI | Yes, after a wait |
| None | `APITimeoutError`, `APIConnectionError` | Network problem | Yes, but OpenAI may have done the work already |

All of them are types of `openai.APIError`.

- The SDK retries 408, 409, 429, 500 and above, and connection errors 2 times. It does **not** retry a stream that already started.
- For a 429 error, read `error.code`. With `credit_balance_exhausted` or a `..._spend_limit_exceeded` code, waiting a few seconds does not help.
- An incomplete answer still costs money, even if you see no text. The hidden reasoning tokens are billed.

**Rate limits** count requests per minute (RPM) and tokens per minute (TPM). They belong to the organization and project, not to one key. The headers `x-ratelimit-remaining-requests` and `x-ratelimit-remaining-tokens` show what is left.

| Tier | You reach it with | Monthly limit |
|---|---|---|
| Free | Allowed country | $100 |
| Build | $5 of credit | $500 |
| Launch | $100 of credit | $5,000 |
| Grow | $500 of credit | $200,000 |

A tier does not give you every model. For example, `gpt-6-luna` is not available in the Free tier.

## 20. Privacy and safety

- OpenAI does **not** train on API data, unless you choose to share it.
- By default, OpenAI keeps abuse-monitoring logs for up to 30 days. They can contain your text. `store=False` does not stop this.
- Large customers can ask for Zero Data Retention.

| Data | How long OpenAI keeps it as saved data |
|---|---|
| Responses with `store=True` | At least 30 days |
| Responses with `store=False` | Not saved, except for a short time in background mode |
| Conversations, files, vector stores, and agent sessions | Until you delete them |
| Embeddings | Not saved |

**Safety rules for an app:**

- Keep the API key on the server.
- Text in documents, web pages, and tool results can contain hidden commands (**prompt injection**). Treat it as data, not as orders.
- Ask a person before an important action.
- Limit input size, output tokens, and tool calls.

**Content provenance:** `client.content_provenance_checks.create(file=...)` checks if an image, audio file, or PDF has OpenAI's hidden marks. "Not detected" does not prove that a person made it.

## 21. Endpoint and SDK list

All paths start with `https://api.openai.com/v1`.

### Current

| Endpoint | SDK | Main methods |
|---|---|---|
| `/responses` | `client.responses` | `create`, `parse`, `stream`, `retrieve`, `cancel`, `delete`, `compact`, `connect` |
| `/responses/input_tokens` | `client.responses.input_tokens` | `count` |
| `/conversations` | `client.conversations` | `create`, `retrieve`, `update`, `delete`, and `items` |
| `/chat/completions` | `client.chat.completions` | `create`, `parse`, `stream`, `list`, `retrieve`, `update`, `delete` |
| `/decisions` | `client.decisions` | `create` |
| `/embeddings` | `client.embeddings` | `create` |
| `/moderations` | `client.moderations` | `create` |
| `/models` | `client.models` | `list`, `retrieve`, `delete` (your fine-tuned models) |
| `/files` | `client.files` | `create`, `list`, `retrieve`, `content`, `delete` |
| `/uploads` | `client.uploads` | `create`, `complete`, `cancel`, `upload_file_chunked`, and `parts` |
| `/vector_stores` | `client.vector_stores` | `create`, `search`, `list`, `update`, `delete`, `files`, and `file_batches` |
| `/images` | `client.images` | `generate`, `edit` |
| `/audio/transcriptions` | `client.audio.transcriptions` | `create` |
| `/audio/voices` | `client.audio.voices` | `create`, `delete`. Custom voices, with recorded consent |
| `/realtime` | `client.realtime` | `connect`, `client_secrets`, `calls` |
| `/live` | `client.live` | `create`, `connect`, and `sessions` |
| `/batches` | `client.batches` | `create`, `retrieve`, `list`, `cancel` |
| `/containers` | `client.containers` | `create`, `retrieve`, `list`, `delete`, and `files` |
| `/skills` | `client.skills` | `create`, `retrieve`, `list`, `update`, `delete`, and `versions` |
| `/content_provenance_checks` | `client.content_provenance_checks` | `create` |
| `/agents` (beta) | `client.beta.agents` | `create`, `sessions`, `environments`, `automations`, `vaults`, `memory_stores` |
| `/chatkit` (beta) | `client.beta.chatkit` | `sessions`, `threads` |
| `/safety` | `client.safety` | `cases`, `alerts` |
| Webhooks | `client.webhooks` | `unwrap`, `verify_signature`, and endpoint management |

### Admin

`/organization/...`, or `client.admin.organization`. It needs a separate **Admin API key**, which cannot call models.

- **People and access:** `users`, `invites`, `groups`, `roles`, `projects`, and `admin_api_keys`
- **Money:** `usage`, `usage.costs`, `spend_limit`, and `spend_alerts`
- **Security:** `audit_logs`, `certificates`, `data_retention`, and `external_keys`

`usage.costs` shows the real bill. You can group it by project, API key, and line item.

### Chat Completions: main differences from Responses

You will see it in many older tutorials.

| Chat Completions | Responses |
|---|---|
| `messages` | `input` |
| `choices[0].message.content` | `output_text` |
| `response_format` | `text.format` |
| `reasoning_effort` | `reasoning.effort` |
| `max_completion_tokens` | `max_output_tokens` |
| `n` can give several answers | One answer |
| Few built-in tools | All built-in tools |

It also has `stop`, `seed`, `logit_bias`, `frequency_penalty`, `presence_penalty`, and audio output, which Responses does not have. Not every model accepts each one.

## 22. Retired: do not use

The SDK still contains code for some of these. Old tutorials and AI assistants still suggest them.

| Retired | Since | Use now |
|---|---|---|
| Assistants API (`beta.assistants`, `beta.threads`) | August 26, 2026 | Responses |
| Videos API and Sora | September 24, 2026 | No replacement |
| Evals API and dashboard | November 30, 2026 | Promptfoo |
| Saved prompts (`prompt` field) | November 30, 2026 | Prompts in your code |
| Agent Builder | November 30, 2026 | Agents SDK |
| Fine-tuning by yourself | December 15, 2026 | Better prompts, examples, and RAG |
| DALL-E 2 and 3 | May 12, 2026 | `gpt-image-2.6-flare` |
| `gpt-3.5-turbo`, `gpt-4`, `gpt-5`, `o1`, `o3`, `o4-mini` | 2026 | GPT-6 models |

**Ending soon:**

| Ends | What | Use instead |
|---|---|---|
| January 6, 2027 | `tts-1`, `tts-1-hd`, `gpt-4o-mini-tts` | Realtime API |
| January 14, 2027 | `gpt-4o`, `gpt-4o-mini`, `gpt-4.1`, `gpt-4.1-mini` | `gpt-6-luna` |
| February 10, 2027 | `gpt-image-2` | `gpt-image-2.6-flare` or `gpt-image-2.6-sunburst` |
| February 26, 2027 | `whisper-1`, `gpt-4o-transcribe`, `/audio/translations` | `gpt-transcribe`, `gpt-realtime-translate` |

## 23. What this means for Athena

This table shows ideas, not decisions. The [blueprint](../ATHENA_MASTER_BLUEPRINT.md) holds the plan.

Chat now uses `zai-org/GLM-5.3-Flash` from Together AI, which supports the same Responses API and the same SDK. Together AI ignores `store` and `service_tier`. With `CHAT_MODEL=gpt-6-luna`, chat uses OpenAI again.

| OpenAI feature | Athena |
|---|---|
| Responses with streaming | **Used now** |
| `store=False` | **Used now.** Chats live in Athena's PostgreSQL |
| `service_tier="default"` | **Used now**, so the price is always the normal one |
| `reasoning.effort="low"` | **Used now**, for fast chat |
| Usage and cached tokens | **Used now**, on the Costs page |
| Embeddings | **Chosen for Phase 3:** `text-embedding-3-small`. The full text of every document goes to OpenAI |
| Batch API | Possible for embedding many books at half price |
| Function calling | Possible for Athena's own MCP tools. OpenAI cannot reach a server on your computer directly |
| Structured Outputs, Decisions | Possible for routing and for checking answers |
| Vector stores, Conversations | Not needed. Athena keeps its own data in Qdrant and PostgreSQL |
| Moderation | Not needed for one owner |
| Voice | Later |

**If you change the model to `gpt-6.2-sol`:** it does not cache top-level `instructions`, which Athena uses. Athena's rules are short, so this costs very little today. If they grow, move them to a `developer` message.

## 24. Official links

| Topic | Link |
|---|---|
| All guides | <https://developers.openai.com/api/docs/llms.txt> |
| All endpoints and fields | <https://developers.openai.com/api/reference/llms.txt> |
| Models | <https://developers.openai.com/api/docs/models> |
| Prices | <https://developers.openai.com/api/docs/pricing> |
| What is new | <https://developers.openai.com/api/docs/changelog> |
| What ends soon | <https://developers.openai.com/api/docs/deprecations> |
| Tools | <https://developers.openai.com/api/docs/guides/tools> |
| Prompt cache | <https://developers.openai.com/api/docs/guides/prompt-caching> |
| Errors | <https://developers.openai.com/api/docs/guides/error-codes> |
| Your data | <https://developers.openai.com/api/docs/guides/your-data> |
| Agents | <https://developers.openai.com/api/docs/guides/agents> |
| Python SDK | <https://github.com/openai/openai-python> |

Add `.md` to the address of a guide to get plain text.
