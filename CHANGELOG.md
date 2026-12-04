# Changes

## 0.2.0

- Added a responsive browser workspace with streaming chat, trip controls, connection feedback, session reset and Markdown export.
- Added a deterministic demo that runs without models or databases.
- Centralized environment configuration; removed embedded database passwords and the broken standalone flight-script configuration.
- Made base graph seeding non-destructive; added uniqueness constraints and repeatable hotel/flight writes. Scoped graph entities by city.
- Added the missing local document-ingestion script, stable chunk IDs and removal of outdated chunks on re-import.
- Replaced unrestricted model-written Cypher with fixed parameterized queries and validated filter objects.
- Added bounded WebSocket validation, explicit origin checks, recoverable errors and sanitized client error messages.
- Corrected hotel-night arithmetic, budget allocation, ISO dates and dates accidentally parsed as budgets.
- Added final-arrival handling for connecting flights and explicit test/demo/generated data labels.
- Stopped manufacturing weather when data is missing; restricted forecasts to applicable dates.
- Disabled invented graph data by default; retained explicit opt-in for experimentation.
- Added a dependency lock, pinned pip export, test suite, Ubuntu/Windows CI, architecture notes and corrected Windows setup.
- Included a GitHub publisher with private visibility by default and no remote overwriting or force-pushing.
