<p align="center">
  <img src="docs/brand/athena-logo.png" alt="Athena: Your Personal AI Operating System" width="480">
</p>

# Athena

Athena is a self-hosted personal AI assistant. The goal is one assistant for your documents, research, learning, coding, and daily tasks, running on your own machine.

**Status: early development.** Athena has a web page and a health check. It cannot chat or read documents yet.

## Start Athena

You need [Docker](https://docs.docker.com/engine/install/) with Docker Compose.

```bash
git clone https://github.com/dhruvitpatel950/Athena-AI-Assistant.git
cd Athena-AI-Assistant
docker compose up -d --build
```

Open **http://localhost:8000**. The page shows "Athena is ready."

To stop Athena:

```bash
docker compose down
```

> [!WARNING]
> Athena has no login. Docker makes it available only on your own machine. Do not open port 8000 to a network or the internet.

## Develop

You need Python 3.11 or newer, and Node.js 22.12 or newer. Stop the Docker version first, because both use port 8000.

**Terminal 1: backend**

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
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
cd backend
.venv/bin/pytest
```

## Roadmap to the first release

- [x] **Phase 0:** backend, web page, and Docker
- [ ] **Phase 1:** chat with an AI model
- [ ] **Phase 2:** saved conversations and PDF upload
- [ ] **Phase 3:** search in your documents
- [ ] **Phase 4:** one MCP server for Athena's tools
- [ ] **Phase 5:** answers from your books, with page numbers
- [ ] **Phase 6:** reliability and backups

## Technology

| Part | Now | Planned |
|---|---|---|
| Web page | React, TypeScript, Tailwind CSS | |
| Backend | Python, FastAPI | MCP Python SDK |
| Storage | | PostgreSQL, Qdrant, RustFS |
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
