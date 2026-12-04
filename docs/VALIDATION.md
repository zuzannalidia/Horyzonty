# Validation record

Verified on 2026-12-03 in Linux, Python 3.12, using the checked-in dependency lock.

| Check | Result |
| --- | --- |
| `uv sync --locked` | Passed |
| `uv run pytest -q` | 57 passed |
| `uv run ruff check .` | Passed (fatal syntax/undefined-name checks) |
| `uv run ruff format --check .` | Passed |
| `node --check static/app.js` | Passed |
| Browser: desktop 1440×1000 and mobile 390×844 | Passed; no horizontal mobile overflow |
| Browser: build itinerary, reset, export Markdown | Passed |
| Browser: HTML-like city name rendered as text | Passed |
| Browser: uncaught page errors | None during the checks |
| Compiled LangGraph new-trip path | Passed with mocked model/provider responses |
| Chroma upsert and stale-chunk removal | Passed with a real temporary store and offline embeddings |

Live Neo4j, downloaded Ollama models, provider APIs, Docker Compose and Windows/macOS were not available for full integration testing. The GitHub Actions OS/Python matrix is configured but has not run remotely. These checks establish local application behavior, not model answer quality or live travel accuracy.

Publication target: https://github.com/zuzannalidia/Horyzonty. Current remote CI results are available under the repository’s Actions tab. The local validation above does not imply a successful remote CI run.
