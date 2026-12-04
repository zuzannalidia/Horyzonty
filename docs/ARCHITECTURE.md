# Architecture

The HTTP server serves the interface and a WebSocket endpoint on the same origin. Each WebSocket owns its conversation state. Demo mode never imports the planning runtime. AI mode loads the original compiled LangGraph on first valid request, off the HTTP event loop.

```mermaid
flowchart TD
  UI[Browser workspace] --> API[FastAPI and validation]
  API --> Mode{Mode}
  Mode --> Demo[Deterministic demo]
  Mode --> Graph[LangGraph intent routing]
  Graph --> Research[Research and retrieval]
  Graph --> Focus[Focused search or refinement]
  Research --> Costs[Flight and hotel estimates]
  Costs --> Plan[Ollama itinerary]
  Research --> Neo4j[Neo4j graph]
  Research --> Chroma[Chroma documents]
  Focus --> Neo4j
```

The model cannot execute arbitrary graph commands. `graph_queries.py` defines a fixed read query and a strict filter schema. User/model strings become parameters. Graph enrichment and seeding have separate, fixed write queries.

The backend preserves the legacy event types (`response`, `state_update`, `stream_start`, `stream_chunk`, `stream_end`, `mode_update`, `session_reset`) and adds `done` and `error`. `stream_end.content` is the authoritative final text, including deterministic notices. Nested LangGraph chains are ignored for node completion handling.

Example client request:

```json
{"type":"message","message":"Plan a relaxed trip","trip":{"city":"Lisbon","duration":3,"budget":2000}}
```

Trip fields are optional after the first request. The UI sends only changed fields for follow-up messages, so unchanged form values do not override a newly mentioned destination. `type: reset` clears session state. Messages are limited to 4,000 characters, transport messages to 16 KiB and trips to 30 days. History is capped and optionally summarized. The orchestration has a five-minute deadline; an already-running synchronous worker may finish its provider call after cancellation, which is why provider timeouts are also configured.

`GET /health` checks HTTP liveness only; it is not a readiness check for Ollama or Neo4j. `GET /api/config` returns mode and UI limits without secrets. Driver cleanup runs at shutdown. There is no durable chat storage, multi-user authentication or production task queue.

Implementation references:

- [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/)
- [Neo4j transactions](https://neo4j.com/docs/python-manual/current/transactions/)
- [ChatOllama](https://reference.langchain.com/python/langchain-ollama/chat_models/ChatOllama)
