# Local development and deployment

This version binds to loopback and is intended for local use. It has no user authentication or durable access controls. Do not expose it directly to the internet. A shared deployment needs authentication, TLS termination, per-user quotas, concurrency/rate limits and a read-only graph identity for query workloads.

`.env`, vector stores and local article extracts are excluded from Git. Never commit credentials or model tokens. Client errors omit exception details; server logs can still contain provider errors, destination context and generated content. Treat logs as local development data.

Generated text and user input are displayed with `textContent`, never inserted as HTML. WebSocket origins are explicitly restricted, but origin checks are not authentication; non-browser clients can omit the header. The model selects validated graph filters rather than executing generated Cypher.

On-demand graph enrichment is disabled by default. If enabled it stores unverified model-generated data, which should not be used as evidence of actual prices, opening times or bookable offers. Document retrieval also does not establish accuracy. API provider integrations contact their respective external services; guide retrieval contacts Wikimedia sites. No booking or payment tool exists.

Use a new database for this release. Existing uniqueness conflicts stop setup instead of triggering destructive cleanup. `seed_database.py` is repeatable but not atomic across all fixture scripts; rerun it after fixing a failed step.
