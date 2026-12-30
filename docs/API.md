# API conventions
- Version in the path (`/api/v1`). A breaking change needs a new version.
- Lists return `{items, total, limit, offset}` and take `limit`, `offset`, `q`, `sort=field|-field`.
- Text sort order follows the database’s collation, so it can differ between databases.
- Errors return `{"error": {"code", "message", "request_id"}}`.
- Send `Idempotency-Key` to retry a create safely. After a `504` the work may still finish.
- Deprecation: mark the route with `app/core/deprecation.py`, announce it, and keep it
  working for at least 6 months before removal.
- Schema: `python -m app.openapi > openapi.json`.
