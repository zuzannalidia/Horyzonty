# Horyzonty

**A local travel-planning workspace built around your time, budget and curiosity.**

Horyzonty combines a streaming chat interface with an Ollama / LangGraph planning pipeline, a Neo4j travel graph and Chroma document retrieval. Start with the built-in demo, then connect local services for AI planning.

## Start in two commands

Install Python **3.11–3.13** and [uv](https://docs.astral.sh/uv/getting-started/installation/), then run these commands inside the repository:

```sh
uv sync --locked
uv run python api.py
```

Open **http://127.0.0.1:8000**. The app defaults to `APP_MODE=demo`; no database, models or API keys are needed. Demo plans are fixed templates using the destination, duration and budget fields. Free-text prompts do not change the demo itinerary.

On Windows, if `uv` is not on PATH:

```powershell
py -m pip install uv
py -m uv sync --locked
py -m uv run python api.py
```

For plain pip, create/activate a virtual environment and use `python -m pip install -r requirements.txt`, then `python api.py`. Dependencies are pinned from `uv.lock`; **Python 3.12** is the recommended starting point. See [Windows setup](WINDOWS_SETUP.md).

## What you can do

- Set a destination, dates, budget in PLN and trip length; chat about or refine a plan in AI mode.
- Follow streamed answers and source labels; export your notebook as Markdown.
- Retrieve local travel notes and optionally fetch missing city guides from Wikivoyage/Wikipedia.
- Look up graph attractions using constrained, validated filters.
- Connect Amadeus for flight searches and OpenWeatherMap for near-term forecasts.
- Run a clear, deterministic demo without downloading a model.

The original LangGraph intent routes and planning agents remain in `orchestrator.py`. The new interface is served by FastAPI, so no separate frontend server is required.

## Enable AI planning

1. Copy `.env.example` to `.env`. Set `APP_MODE=ai` and your Neo4j connection/password. Credentials are read from this file or the environment; never put them in Python files.
2. Start a **dedicated Neo4j 5 database** using Neo4j Desktop or the optional Compose service below. This release adds uniqueness constraints; an existing graph with duplicates may need manual cleanup first. Seeding does **not** delete existing data or migrate legacy nodes.
3. Install/start [Ollama](https://ollama.com/) and pull the models:

   ```sh
   ollama pull llama3.2:3b
   ollama pull nomic-embed-text
   ```

4. Seed the illustrative travel graph and ingest your notes:

   ```sh
   uv run python seed_database.py
   uv run python ingest_to_rag.py
   ```

5. Restart `uv run python api.py` and open the same URL.

`OLLAMA_CHAT_MODEL`, `OLLAMA_EMBED_MODEL` and `OLLAMA_BASE_URL` are configurable. The embedding model must match the one used to build the vector store. To change it, use a **new `CHROMA_PATH`** and ingest again; keep the old store as a backup.

### Optional Neo4j container

Set `NEO4J_PW` in `.env` first; use a strong password of at least eight characters.

```sh
docker compose up -d neo4j
uv run python seed_database.py
```

Ports are bound to loopback. `docker compose stop` preserves the named volume. Docker and live Neo4j were not available during this project's local verification; the Compose file is an optional setup path.

### Documents

Put licensed UTF-8 `.txt` files in `data/raw/`, named after their destination (for example `Lisbon.txt`). The script stores city/source metadata, creates stable chunk IDs, upserts changed documents and removes outdated chunks **for that source only**. If embedding fails, old chunks remain; rerun to finish. Removing a source file does not automatically delete it from Chroma.

The supplied ZIP deliverable includes your original Lisbon, Porto and Algarve text files locally. They are ignored by Git because the uploads did not include complete attribution/version details. The Git repository includes an original ingestion example. Confirm the origin and license before choosing to publish the supplied articles. No platform-specific vector database binaries are included: rebuild them locally.

## Data and planning limits

| Data | Meaning |
| --- | --- |
| Demo UI / seeded graph | Illustrative examples; prices and opening details are not verified |
| Optional generated graph enrichment | Unverified LLM estimates; disabled unless `ALLOW_GENERATED_DATA=true` |
| Amadeus default endpoint | **Test environment** results, not guaranteed bookable inventory |
| Production Amadeus endpoint | Provider quotes; still confirm availability and price with the carrier |
| Weather | Only returned provider dates within the near-term forecast window; unavailable data stays unavailable |
| Local/RAG documents | Source text may be incomplete or out of date; retrieval does not verify claims |

Cost calculations assume **one adult, one-way flight and `days − 1` hotel nights**. Return travel, transfers, baggage, meals and attraction fees require additional planning. No payment or reservation is made. The project is a local prototype, not a production booking system.

The graph does not contain every destination. With enrichment disabled, unsupported cities may return no inventory. The included flight fixture uses WAW as origin. Session history is held in memory per connection; reconnecting or restarting creates a new session. Export notes to keep them.

## Development and checks

```sh
uv sync --locked
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

Tests exercise parsers, budgets, WebSocket validation/recovery, session isolation, stream events, flight upserts, safe setup, the compiled LangGraph with mocked providers, and a real Chroma store with offline test embeddings. They do not measure itinerary quality or verify live providers.

GitHub Actions runs the checks on Ubuntu and Windows with Python 3.11, 3.12 and 3.13. This matrix is configured; it will first run after publishing. See [validation notes](docs/VALIDATION.md).

### Main files

| File | Purpose |
| --- | --- |
| `api.py`, `schemas.py` | FastAPI / WebSocket API, bounded requests, streamed responses |
| `static/` | Responsive browser interface; no frontend build step |
| `config.py` | Environment configuration and shared driver factory |
| `orchestrator.py`, `tools.py` | Original planning workflow, retrieval and integrations |
| `graph_queries.py` | Fixed parameterized graph search; model output is data only |
| `budget.py`, `request_parsing.py` | Deterministic calculations and English/Polish parsing |
| `seed_database.py` | Non-destructive fixture setup |
| `ingest_to_rag.py` | Repeatable local document ingestion |
| `tests/`, `.github/workflows/` | Regression tests and CI |

## Get the code

Repository: [zuzannalidia/Horyzonty](https://github.com/zuzannalidia/Horyzonty)

```sh
git clone https://github.com/zuzannalidia/Horyzonty.git
cd Horyzonty
uv sync --locked
uv run python api.py
```

[GitHub Actions](https://github.com/zuzannalidia/Horyzonty/actions) reports the automated checks for each published commit. The repository is public; credentials, local vector stores and the supplied article extracts are excluded.

To publish a separate copy from the original downloadable archive, `publish_github.py` uses your GitHub CLI authentication and defaults to private visibility. It does not overwrite existing remotes or force-push.

## Project notes

See [architecture](docs/ARCHITECTURE.md), [changes](CHANGELOG.md), [security and deployment](SECURITY.md), and [third-party material](THIRD_PARTY_NOTICES.md). An open-source license has not been selected for the project code; choose one before granting reuse rights. Provider libraries retain their own licenses.
