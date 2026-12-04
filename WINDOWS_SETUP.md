# Horyzonty on Windows

Use PowerShell or the PyCharm terminal, in the extracted `horyzonty-travel-planner` directory. Python 3.12 is recommended (supported range: 3.11–3.13).

## 1. Run the demo

```powershell
py -m pip install uv
py -m uv sync --locked
py -m uv run python api.py
```

Open **http://127.0.0.1:8000**. Keep the terminal open; Ctrl+C stops the server. No database or Ollama is needed for demo mode. If `py` is not found, install Python and enable the Windows launcher.

## 2. Configure local AI

Stop the server, then:

```powershell
Copy-Item .env.example .env
notepad .env
```

Change `APP_MODE=demo` to `APP_MODE=ai`. Set `NEO4J_PW` to your own Neo4j password. Leave `NEO4J_URI=bolt://localhost:7687` for a local database, or enter your actual URI.

Install and start Ollama, then run:

```powershell
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

Start a dedicated Neo4j 5 database in Neo4j Desktop. Alternatively, with Docker Desktop running and your password configured:

```powershell
docker compose up -d neo4j
```

Once Neo4j is ready:

```powershell
py -m uv run python seed_database.py
py -m uv run python ingest_to_rag.py
py -m uv run python api.py
```

Your uploaded Lisbon, Porto and Algarve extracts are in `data\raw` in the downloadable ZIP. A fresh Git clone includes only the original example text; copy your own documents there before ingestion. The Chroma database is rebuilt locally; do not copy binary index files between platforms.

## Troubleshooting

| Problem | Action |
| --- | --- |
| Neo4j connection refused | Start the database and verify the URI in `.env` |
| Neo4j authentication error | Set your actual password in `.env`; do not edit Python files |
| Constraint conflict | Use a fresh project database, or review duplicates in the old graph; seeding deliberately does not clear it |
| Model unavailable | Start Ollama and run both `ollama pull` commands |
| Embedding dimension mismatch | Point `CHROMA_PATH` to a new directory and re-ingest with the selected embedding model |
| Port 8000 occupied | Set `PORT=8001` and update `ALLOWED_ORIGINS` to `http://127.0.0.1:8001,http://localhost:8001`, then restart |
| Timeout | Check Ollama model loading, RAM and the model size; a request is limited to five minutes after orchestration begins |
| No flight/hotel data | Run the seed script; unsupported destinations need curated data or explicitly enabled generated estimates |
| No weather | Add an OpenWeatherMap key; dates outside the forecast window intentionally return no forecast |
| Chroma installation error | Use Python 3.12 and `uv sync --locked`; install Microsoft C++ Build Tools only if pip specifically reports a native build requirement |

The server binds to your own computer by default. The project does not configure AMD acceleration; Ollama hardware support depends on its installation and platform.

## Publish

Install Git and GitHub CLI, then run:

```powershell
gh auth login
py publish_github.py
```

This creates a private repository by default. `.env`, downloaded models, local vector stores and your supplied article extracts are excluded from Git.
