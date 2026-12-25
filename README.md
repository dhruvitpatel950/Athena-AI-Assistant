<p align="center">
  <img src="docs/brand/athena-logo.png" alt="Athena: Your Personal AI Operating System" width="480">
</p>

# Athena

Athena is a self-hosted personal AI assistant. The goal is one assistant for your documents, research, learning, coding, and daily tasks, running on your own machine.

**Status: early development.** You can chat with Athena in the browser, open your saved chats, and see what it costs. It cannot read documents yet.

## Start Athena

You need [Docker](https://docs.docker.com/engine/install/) with Docker Compose, and a [Together AI API key](https://api.together.ai/settings/projects/~current/api-keys). Together AI charges your account for each message.

```bash
git clone https://github.com/dhruvitpatel950/Athena-AI-Assistant.git
cd Athena-AI-Assistant
cp .env.example .env
```

Open `.env` and fill in two values:

- `TOGETHER_API_KEY`: your Together AI key.
- `POSTGRES_PASSWORD`: a password for Athena's own database. Create one with `openssl rand -hex 24`.

Then start Athena:

```bash
docker compose up -d --build --wait
```

Open **http://localhost:8000** and ask a question. After you change `.env`, run the start command again.

**To use OpenAI for chat:** set `CHAT_MODEL=gpt-6-luna` and `OPENAI_API_KEY` in `.env`.

To stop Athena:

```bash
docker compose down
```

Do not add `-v` to this command. It deletes the database, with all saved chats and costs.

## See the cost

Open **Costs** in the sidebar, or go to **http://localhost:8000/dashboard**. It shows two amounts, in total and for each day:

- **You paid:** the cost with the provider's caching prices.
- **Full price:** the cost if caching did not exist.

Athena calculates both from the tokens that the AI provider reports for each answer. The prices are in `backend/app/services/costs.py`. Update them when a provider changes its prices, and add a price before you use a new model.

## Privacy

Your messages go to the provider of your chat model:

- **Together AI:** new accounts do not store messages. Check **Prompt storage** in your organization's privacy settings.
- **OpenAI:** Athena asks OpenAI not to save the responses, but OpenAI can keep logs to detect abuse.

Athena saves your chats in its database on your machine. They are not encrypted. When you delete a chat, Athena deletes its messages but keeps its costs.

> [!WARNING]
> Athena has no login. Docker makes it available only on your own machine. Do not open port 8000 to a network or the internet.

## Develop

You need Python 3.11 or newer, and Node.js 22.18 or newer. Create `.env` as shown above. Stop the Docker version first, because both use port 8000.

**Database:** start it with a port that only your machine can reach. The tests need it too, but they use their own empty database.

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --wait postgres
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

## Roadmap to the first release

- [x] **Phase 0:** backend, web page, and Docker
- [x] **Phase 1:** chat with an AI model
- [ ] **Phase 2:** saved conversations (done) and PDF upload
- [ ] **Phase 3:** search in your documents
- [ ] **Phase 4:** one MCP server for Athena's tools
- [ ] **Phase 5:** answers from your books, with page numbers
- [ ] **Phase 6:** reliability and backups

## Technology

| Part | Now | Planned |
|---|---|---|
| Web page | React, TypeScript, Tailwind CSS | |
| Backend | Python, FastAPI | MCP Python SDK |
| AI model | GLM-5.3 Flash from Together AI, or OpenAI | OpenAI embeddings |
| Storage | PostgreSQL | Qdrant, RustFS |
| Runtime | Docker Compose | |

## Project folders

| Folder | Contents |
|---|---|
| `backend/` | The API and its tests |
| `frontend/` | The web page |
| `docs/` | The design documents |

## Design documents

- [Master blueprint](docs/ATHENA_MASTER_BLUEPRINT.md): the goal, architecture, and build plan
- [Knowledge system](docs/KNOWLEDGE_SYSTEM.md): how Athena will read documents and answer questions
- [Development log](docs/ATHENA_DEVELOPMENT_LOG.md): what was built, why, and what failed
- [OpenAI notes](docs/notes/openai-sdk.md): what the OpenAI API offers, for learning
