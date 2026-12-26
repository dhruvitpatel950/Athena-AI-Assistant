<p align="center">
  <img src="frontend/public/icon.svg" alt="Athena logo: an owl" width="96">
</p>

# Athena

Athena is a self-hosted personal AI assistant. The goal is one assistant for your documents, research, learning, coding, and daily tasks, running on your own machine.

**Status: early development.** You can create an account, chat with Athena in the browser, ask about your PDFs and get answers with page numbers, open your saved chats, and see what it costs.

## Start Athena

You need [Docker](https://docs.docker.com/engine/install/) with Docker Compose, and a [Together AI API key](https://api.together.ai/settings/projects/~current/api-keys). Together AI charges your account for each message.

```bash
git clone https://github.com/dhruvitpatel950/Athena-AI-Assistant.git
cd Athena-AI-Assistant
cp .env.example .env
```

Open `.env` and fill in these values:

- `TOGETHER_API_KEY`: your Together AI key.
- `POSTGRES_PASSWORD`: a password for Athena's own database. Create one with `openssl rand -hex 24`.
- `RUSTFS_SECRET_KEY`: a password for Athena's file storage. Create another one in the same way.
- `QDRANT_API_KEY`: a password for Athena's search index. Create another one in the same way.
- `OPENAI_API_KEY`: your [OpenAI key](https://platform.openai.com/api-keys). You need it only for PDFs.

Then start Athena:

```bash
docker compose up -d --build --wait
```

Open **http://localhost:8000**, choose **Create an account**, and ask a question. After you change `.env`, run the start command again.

**To use OpenAI for chat:** set `CHAT_MODEL=gpt-6-luna` and `OPENAI_API_KEY` in `.env`.

**Update from a version without search:** add `QDRANT_API_KEY` to `.env` before you start Athena. The Library then asks you to choose **Try again** for each PDF, because this sends its text to OpenAI.

To stop Athena:

```bash
docker compose down
```

Do not add `-v` to this command. It deletes all saved chats, costs, and PDFs.

## Your account

Athena is the personal assistant of the person who is logged in, and calls them by their username. You can log in with your username or your email. Athena does not send any email. Each account has its own chats, PDFs, and costs. All accounts use the API keys in `.env`, so the owner of the keys pays for everyone.

**Update from a version without a login:** create your own account first. The first account gets everything that is already saved.

**Forgot your password?** Remove it with this command, with your own username in place of `Asha`. Then create an account with the same username immediately. Your data stays.

```bash
docker compose exec postgres psql -U athena -c "UPDATE users SET password_hash = NULL WHERE display_name = 'Asha'"
```

## Save PDFs

Open **Library** in the sidebar and choose **Upload PDF**. A file can have up to 100 MB. If you upload the same file again, Athena keeps only one copy.

Athena then reads the PDF on your machine, lists its chapters, and sends its text to OpenAI to make it searchable. A book of 500 pages costs about half a cent. Scanned pages and PDFs with a password do not work yet.

## Ask about your PDFs

When a PDF is ready, ask about it in the chat, for example "What does my statistics book say about sampling bias?" Athena searches your PDFs and shows the document and pages under the answer. A page number is the position in the PDF, so it can differ from the printed number.

- Name the book, or write "my books", so that Athena knows it must search.
- Athena checks that each source is a passage that it really found. It cannot check that the passage supports the sentence, so open the page for important facts.
- Athena sees a few passages, not the full book. It cannot summarize a chapter or a book yet.

## See the cost

Open **Costs** in the sidebar, or go to **http://localhost:8000/dashboard**. It shows two amounts, in total and for each day:

- **You paid:** the cost with the provider's caching prices.
- **Full price:** the cost if caching did not exist.

Athena calculates both from the tokens that the AI provider reports for each request. The prices are in `backend/app/services/costs.py`. Update them when a provider changes its prices, and add a price before you use a new model.

## Privacy

Your messages, your username, and the PDF passages that Athena finds for a question go to the provider of your chat model. The names of your PDFs and their chapters can go too. Your email address stays on your machine.

- **Together AI:** new accounts do not store messages. Check **Prompt storage** in your organization's privacy settings.
- **OpenAI:** Athena asks OpenAI not to save the responses, but OpenAI can keep logs to detect abuse.

Athena saves your chats in its database on your machine. They are not encrypted. When you delete a chat, Athena deletes its messages but keeps its costs.

Your PDF files also stay on your machine, and they are not encrypted. But **the full text of each PDF goes to OpenAI**, which turns it into numbers for the search. Do not upload a PDF if OpenAI must not receive its text.

> [!WARNING]
> Do not open port 8000 to a network or the internet. Athena uses HTTP, has no limit for wrong passwords, and anyone who can open it can create an account. Docker makes it available only on your own machine.

## Develop

You need Python 3.11 or newer, and Node.js 22.18 or newer. Create `.env` as shown above. Stop the Docker version first, because both use port 8000.

**Storage services:** start them with ports that only your machine can reach. The tests need them too, but they use their own database, file folder (bucket), and search collection.

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --wait postgres rustfs qdrant
```

**Terminal 1: backend**

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
```

**Terminal 2: frontend**

```bash
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173**. The page updates when you change the code.

**Run the tests:**

```bash
(cd backend && .venv/bin/pytest)
(cd frontend && npm test)
```

**Measure the search and the answers:** see [the results and the commands](docs/KNOWLEDGE_SYSTEM.md#9-evaluation). They send three free books to OpenAI, and passages from them to Together AI.

## Roadmap to the first release

- [x] **Phase 0:** backend, web page, and Docker
- [x] **Phase 1:** chat with an AI model
- [x] **Phase 2:** saved conversations and PDF upload
- [x] **Phase 3:** reading PDFs, and search in your documents
- [x] **Phase 4:** one MCP server for Athena's tools
- [x] **Phase 5:** answers from your books, with page numbers
- [ ] **Phase 6:** reliability and backups

## Technology

| Part | Now | Planned |
|---|---|---|
| Web page | React, TypeScript, Tailwind CSS | |
| Backend | Python, FastAPI, MCP Python SDK | |
| AI model | GLM-5.3 Flash from Together AI, or OpenAI. OpenAI embeddings | |
| Storage | PostgreSQL, RustFS, Qdrant | |
| Runtime | Docker Compose | |

## Project folders

| Folder | Contents |
|---|---|
| `backend/` | The API and its tests |
| `frontend/` | The web page |
| `docs/` | The design documents |

## Design documents

- [Master blueprint](docs/ATHENA_MASTER_BLUEPRINT.md): the goal, architecture, and build plan
- [Knowledge system](docs/KNOWLEDGE_SYSTEM.md): how Athena reads documents and answers questions
- [Development log](docs/ATHENA_DEVELOPMENT_LOG.md): what was built, why, and what failed
- [OpenAI notes](docs/notes/openai-sdk.md): what the OpenAI API offers, for learning
- [FastAPI notes](docs/notes/fastapi.md): how to build an API, for learning
- [Pydantic notes](docs/notes/pydantic.md): how to check data, for learning
- [SQLModel notes](docs/notes/sqlmodel.md): how to use the database from Python, for learning
- [Chunking notes](docs/notes/chunking.md): how to split documents for search, for learning
- [Embeddings notes](docs/notes/embeddings.md): how to compare texts by meaning, for learning
- [Qdrant notes](docs/notes/qdrant.md): how to save and search vectors, for learning
- [MCP notes](docs/notes/mcp.md): how to give tools to an AI model, for learning
