# My Own FastAPI Backend Boilerplate Ultimate (WIP)

A reusable starting point for REST APIs: accounts, multi-tenancy, roles, API keys, events, webhooks and operations tooling. Built on the UNIX philosophy: small modules with one job, configuration from the environment, logs as a text stream and scripts that work with pipes.

![Cover Image](./assets/cover.png)

> **Status:** a solid boilerplate, not yet proven in production. See [Known limitations](#known-limitations) and the [production checklist](#production-checklist).

## Contents

[Features](#features) · [Architecture](#architecture) · [Project structure](#project-structure) · [Quick start](#quick-start) · [First steps](#first-steps-with-the-api) · [Configuration](#configuration) · [API reference](#api-reference) · [Access control](#access-control) · [Events and webhooks](#events-and-webhooks) · [File uploads](#file-uploads) · [Databases](#databases) · [Operations](#operations) · [Development](#development) · [Troubleshooting](#troubleshooting) · [Backend standards](#backend-standards)

## Features

| Area       | Included                                                                                          |
| ---------- | ------------------------------------------------------------------------------------------------- |
| Accounts   | Register, email verification, login, password reset and change, sessions, lockout                 |
| Tokens     | Short-lived JWT, rotating refresh tokens with reuse detection                                     |
| Access     | Tenant isolation (optional), custom roles, permissions, scoped API keys                           |
| API        | Versioned, paginated lists, sorting, search, one error shape, idempotency                         |
| Events     | Transactional outbox, Arq worker, signed webhooks, retries, dead letters                          |
| Files      | Optional uploads to local disk, S3, Google Cloud Storage or Azure Blob                            |
| Operations | JSON logs, request IDs, audit trail, Prometheus metrics, health checks, retention, backup scripts |

## Architecture

```mermaid
flowchart LR
  C[Client] --> A[FastAPI]
  A --> R[(Redis)]
  A --> D[(SQL database)]
  W[Arq worker] --> R
  W --> D
  W --> H[Webhooks and email]
```

A request passes through: **router** (HTTP only) → **service** (rules and transactions) → **repository** (queries) → **model**. Simple reads may go from router to repository.

Tests enforce three rules:

- Only the data layer (`repository.py`, `models.py`, `app/db/`) builds queries.
- Repositories and routers never commit.
- `app/core/` never imports from `app/features/`.

## Project structure

```
app/
  main.py            app factory
  worker.py          outbox relay (every 10s) and daily purge
  purge.py           one-off cleanup
  openapi.py         prints the API schema
  core/              config, security, logging, errors, limits, idempotency, metrics
  db/                engine, sessions, pagination, database errors
  features/
    auth/            accounts, sessions, audit trail
    users/           profile and member list
    tenants/         membership, roles, permissions
    apikeys/         machine credentials
    events/          outbox, webhooks, consumers
    files/           uploads and storage backends
    monitoring/      /metrics
    retention/       deleting old records
migrations/          Alembic
scripts/             backup, restore, database roles, load test
ops/alerts.yml       Prometheus alert rules
tests/
```

## Quick start

### Requirements

- Python 3.12 or newer and [uv](https://docs.astral.sh/uv/)
- Redis (rate limits, idempotency, metrics and the job schedule)
- Optional: PostgreSQL or MySQL. SQLite is the default.

### Run locally

```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # run twice
```

In `.env`, set `JWT_SECRET` and `WEBHOOK_KEY` to the two values. For local work also set `DEBUG=true`, which shows `/docs` and prints emails to the terminal.

```bash
uv sync --all-extras
uv run alembic upgrade head
uv run uvicorn app.main:create_app --factory --reload   # terminal 1
uv run arq app.worker.WorkerSettings                    # terminal 2
```

Open <http://localhost:8000/docs>.

### Run with Docker

```bash
cp .env.example .env     # set the secrets as above
docker compose up --build
```

This starts Redis, a one-off migration, the API and the worker, with SQLite on a shared volume. Every setting in `.env` is passed to the containers. With `DEBUG=true`, read emails with `docker compose logs web`.

## First steps with the API

Set `ADMIN_EMAIL=you@example.com` in `.env` and restart. Do this and register that address **before** exposing the API.

```bash
B=http://localhost:8000/api/v1
J='Content-Type: application/json'
LOGIN='{"email":"you@example.com","password":"a-long-password-here"}'

curl -H "$J" -d "$LOGIN" $B/auth/register
curl -H "$J" -d '{"token":"<token from the email>"}' $B/auth/verify
curl -H "$J" -d "$LOGIN" $B/auth/login            # returns access_token and refresh_token

AUTH="Authorization: Bearer <access_token>"
curl -H "$AUTH" -H "$J" -d '{"id":"acme"}' $B/tenants
curl -H "$AUTH" -H 'X-Tenant-Id: acme' $B/users
```

## Configuration

Settings come from environment variables, `.env` or files in `/run/secrets`. `.env.example` lists the common ones; all are defined in `app/core/config.py`.

| Variable                                             | Default                    | Purpose                                                               |
| ---------------------------------------------------- | -------------------------- | --------------------------------------------------------------------- |
| `JWT_SECRET`                                         | required                   | Signs access tokens, 32+ characters                                   |
| `WEBHOOK_KEY`                                        | required                   | Derives webhook secrets, 32+ characters. Changing it changes them all |
| `DATABASE_URL`                                       | `sqlite:///./app.db`       | Database connection                                                   |
| `REDIS_URL`                                          | `redis://localhost:6379/0` | Redis connection                                                      |
| `DEBUG`, `LOG_LEVEL`                                 | `false`, `INFO`            | Docs and local mail; log detail                                       |
| `MULTI_TENANT`                                       | `true`                     | Tenant isolation on or off                                            |
| `ADMIN_EMAIL`                                        | empty                      | Platform admin, once verified                                         |
| `REQUIRE_VERIFIED_EMAIL`                             | `true`                     | Block login until verified                                            |
| `MAIL_COMMAND`, `MAIL_FROM`                          | empty                      | Command that reads a message on stdin, such as `msmtp -t`             |
| `CORS_ORIGINS`                                       | `[]`                       | JSON list of allowed browser origins                                  |
| `RATE_LIMIT`, `AUTH_RATE_LIMIT`                      | `120`, `10`                | Requests per minute per IP                                            |
| `REQUEST_TIMEOUT_SECONDS`                            | `30`                       | Then the client gets 504                                              |
| `MAX_CONCURRENCY`                                    | `100`                      | Per process, then 503                                                 |
| `MAX_BODY_BYTES`                                     | `1000000`                  | Request size limit (uploads have their own)                           |
| `ACCESS_TTL`, `REFRESH_TTL`                          | `900`, `1209600`           | Token lifetimes in seconds                                            |
| `API_KEY_MAX_DAYS`                                   | `365`                      | Longest API key lifetime                                              |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT` | `5`, `10`, `30`            | Connection pool (not SQLite)                                          |
| `DB_STATEMENT_TIMEOUT_MS`, `DB_SLOW_QUERY_MS`        | `30000`, `200`             | Query time limit and slow-query log                                   |
| `AUDIT_`, `EVENT_`, `TOKEN_RETENTION_DAYS`           | `365`, `30`, `7`           | `0` keeps forever                                                     |
| `METRICS_TOKEN`                                      | empty                      | Enables `/metrics`                                                    |

Email needs a mail program. The Docker image has none, so add one (such as `msmtp`) to the `Dockerfile` for production.

## API reference

All paths below start with `/api/v1`. Conventions are in [API.md](API.md).

| Method and path                                                       | Purpose                           | Needs                       |
| --------------------------------------------------------------------- | --------------------------------- | --------------------------- |
| `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Account and tokens                | nothing, or a refresh token |
| `POST /auth/verify/request`, `/auth/verify`                           | Email verification                | nothing, or emailed token   |
| `POST /auth/password/forgot`, `/auth/password/reset`                  | Password recovery                 | nothing, or emailed token   |
| `POST /auth/password/change`, `/auth/logout-all`                      | Change password, end all sessions | login                       |
| `GET /auth/sessions`, `DELETE /auth/sessions/{session_id}`            | Manage sessions                   | login                       |
| `GET /users/me`                                                       | Own profile                       | login                       |
| `GET /users`                                                          | List members                      | `members:read`              |
| `PUT /members`, `DELETE /members/{user_id}`                           | Add, change, remove members       | `members:manage`            |
| `GET /permissions`, `GET /roles`, `PUT`/`DELETE /roles/{name}`        | Manage roles                      | `roles:manage`              |
| `POST /tenants`                                                       | Create a tenant                   | platform admin              |
| `POST`/`GET /api-keys`, `DELETE /api-keys/{key_id}`                   | Manage API keys                   | `api_keys:manage`           |
| `POST /webhooks`, `POST /webhooks/ping`                               | Register and test webhooks        | `webhooks:manage`           |
| `GET /audit`                                                          | Audit trail                       | `audit:read`                |
| `POST /files`, `GET /files/{file_id}`                                 | Uploads, when enabled             | `files:write`, `files:read` |

Outside `/api/v1`: `GET /health` (process is up), `GET /ready` (database and Redis answer), `GET /metrics` (bearer `METRICS_TOKEN`).

**Lists** (`/users`, `/api-keys`, `/audit`) return `{items, total, limit, offset}` and accept `limit` (1 to 100), `offset`, `q` and `sort=field` or `sort=-field`.

**Errors** always look like this:

```json
{
	"error": {
		"code": "forbidden",
		"message": "Not permitted",
		"request_id": "..."
	}
}
```

**Safe retries:** send `Idempotency-Key` when creating webhooks, API keys or files. Responses are kept for 24 hours. Responses holding a secret are never stored, so a repeat returns 409.

## Access control

- With tenancy on, send `X-Tenant-Id`. The header only selects a tenant; **membership** grants access.
- Built-in roles: `user` (no special permissions) and `admin` (all). Tenant admins create more.
- Permissions are defined in `app/features/tenants/roles.py`: `members:read`, `members:manage`, `roles:manage`, `api_keys:manage`, `webhooks:manage`, `audit:read`, `files:read`, `files:write`.
- Nobody can grant or remove more than they hold, and a tenant keeps at least one admin.
- **API keys** go in `X-API-Key`. They are shown once, stored hashed, expire, never exceed their creator's permissions and cannot manage members, roles or keys.
- With `MULTI_TENANT=false` no header is needed and `ADMIN_EMAIL` is the admin. Choose the mode before you have real data.
- Roles do not cover ownership ("only my own record"). Filter by owner in your repository.

Passwords are hashed with Argon2id (12 to 128 characters). Five failed logins lock an account for 15 minutes.

## Events and webhooks

Publish an event in the same transaction as your change:

```python
events.publish(db, tenant_id, "order.paid", {"order_id": order.id})
db.commit()
```

The worker delivers it **at least once**, so receivers should de-duplicate on the event `id`. Failures retry after 1, 2, 4 and 8 minutes; the fifth failure marks the delivery `dead`. Webhooks are signed with `X-Timestamp` and `X-Signature`, and only public HTTPS addresses are allowed. In-process integrations go in `app/features/events/consumers.py`. See [WEBHOOKS.md](WEBHOOKS.md).

## File uploads

Off by default. Set `UPLOADS_ENABLED=true`, then send the raw file:

```bash
curl -H "$AUTH" -H 'X-Tenant-Id: acme' -H 'Content-Type: image/png' \
     --data-binary @photo.png $B/files
```

PNG, JPEG and PDF up to `MAX_UPLOAD_BYTES` (5 MB). Names are generated by the server and files are separated by tenant. There is no virus scanning, quota or deletion.

| `UPLOAD_BACKEND` | Install                 | Settings                                                                      | Credentials                     |
| ---------------- | ----------------------- | ----------------------------------------------------------------------------- | ------------------------------- |
| `local`          | nothing                 | `UPLOAD_DIR`                                                                  | none                            |
| `s3`             | `uv sync --extra s3`    | `UPLOAD_BUCKET`, `S3_REGION`, `S3_ENDPOINT_URL` (MinIO, R2)                   | IAM role or `AWS_*`             |
| `gcs`            | `uv sync --extra gcs`   | `UPLOAD_BUCKET`                                                               | Application Default Credentials |
| `azure`          | `uv sync --extra azure` | `UPLOAD_BUCKET` (container), `AZURE_ACCOUNT_URL` or `AZURE_CONNECTION_STRING` | Managed identity or the string  |

Keep the bucket private. Cloud SDKs do not read `.env`: export their variables, or use `uv run --env-file .env ...`.

## Databases

| Database   | URL                                      | Install                    | Tested |
| ---------- | ---------------------------------------- | -------------------------- | ------ |
| SQLite     | `sqlite:///./app.db`                     | included                   | yes    |
| PostgreSQL | `postgresql+psycopg://user:pass@host/db` | `uv sync --extra postgres` | 16     |
| MySQL      | `mysql+pymysql://user:pass@host/db`      | `uv sync --extra mysql`    | 8.0    |

SQLAlchemy is the only ORM. MariaDB and NoSQL databases are not tested or not supported.

## Operations

### Migrations

```bash
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "add orders"   # review before committing
```

### Backup and restore

The scripts read `DATABASE_URL` from the environment (not from `.env`) and need the database's client tools.

```bash
export DATABASE_URL=postgresql+psycopg://user:pass@host/db
scripts/backup.sh | gzip > db.sql.gz
gunzip -c db.sql.gz | scripts/restore.sh
```

> **Warning:** restore replaces data in the target database. Back up uploaded files separately.

`scripts/roles-*.sql` create a runtime database user that cannot change the schema.

### Monitoring and performance

- Logs are JSON on stdout with a `request_id`. Your host controls how long they are kept.
- Set `METRICS_TOKEN` and point Prometheus at `/metrics`. Rules are in `ops/alerts.yml`.
- Load test: `uv run python scripts/load.py http://localhost:8000/ready -n 2000 -c 50`. Results and scaling rules are in [PERFORMANCE.md](PERFORMANCE.md).

## Development

```bash
uv sync --all-extras
uv run pytest --cov=app
uv run ruff check .
uv run python -m app.openapi > openapi.json
```

Tests need no Redis server. To run them on PostgreSQL or MySQL, set `TEST_DATABASE_URL`.

> **Warning:** tests **wipe** the database in `TEST_DATABASE_URL`.

CI (`.github/workflows/ci.yml`) runs lint, tests on three databases and a dependency audit, also weekly.

### Adding a feature

1. Create `app/features/<name>/` with `models.py`, `repository.py`, `service.py`, `router.py`.
2. Include the router in `app/main.py` and import the models in `migrations/env.py`.
3. Add permissions to `roles.py` and protect routes with `require(Permission.X)`.
4. Scope every query by tenant.
5. Generate a migration and write tests, including "another tenant cannot see this".

Openings for multi-factor authentication and AI features are described in [EXTENDING.md](EXTENDING.md).

## Troubleshooting

| Symptom                                        | Cause and fix                                              |
| ---------------------------------------------- | ---------------------------------------------------------- |
| Startup fails on `jwt_secret` or `webhook_key` | Set both in `.env`, 32+ characters                         |
| Login returns `email_not_verified`             | Verify the address. Locally, `DEBUG=true` prints the token |
| "message not sent" in logs                     | Set `MAIL_COMMAND`, or `DEBUG=true` locally                |
| `tenant_required` or 403                       | Send `X-Tenant-Id` for a tenant you belong to              |
| 500 on most routes, `/ready` fails             | Check Redis and the database                               |
| `/docs` or `/metrics` returns 404              | Set `DEBUG=true` or `METRICS_TOKEN`                        |
| Webhooks never arrive                          | Start the worker; the URL must be public HTTPS             |

## Backend standards

The baseline this project was built against, area by area. ✅ means built and checked by tests or code review, not independently audited. 🟡 means partly built or not fully verified. ❌ means not built. ➖ means not applicable, with the reason.

Open a section to see every item.

<details>
<summary><b>1. Project Architecture</b></summary>

- ✅ Modular architecture
- ✅ Separation of concerns
- ✅ Feature-based modules
- ✅ Controller / Router layer
- ✅ Service layer: simple reads go straight to repositories
- ✅ Repository / Data access layer
- ✅ Centralized configuration
- ✅ Dependency injection
- ✅ Shared utilities
- ✅ Consistent naming conventions

</details>
<details>
<summary><b>2. Security Standards</b></summary>

- ✅ SQL injection prevention: bound parameters, injection test
- ✅ XSS prevention: JSON only, CSP and nosniff
- ➖ CSRF protection: no cookies used
- ✅ SSRF protection: public addresses only, connection pinned
- ✅ CORS configuration
- ✅ Authentication enforcement
- ✅ Role-based access control (RBAC)
- ✅ Object-level authorization: routes taking an id are scoped to owner or tenant
- ✅ Password hashing (Argon2id)
- ✅ JWT validation: forged and expired tokens tested
- ✅ Session management: list, revoke one, revoke all
- ✅ Refresh token rotation
- ✅ Token revocation
- ✅ Rate limiting: per IP on all API routes
- ✅ Brute-force protection
- ✅ Input validation
- ✅ Output encoding: JSON serialisation only
- ✅ Mass assignment prevention
- ✅ Privilege escalation prevention
- 🟡 Secure file uploads: local, S3, GCS and Azure backends, off by default, awaiting your tests
- ✅ Webhook signature verification: outgoing signed, verify helper tested, no receiving route
- ✅ Secrets management: env or /run/secrets, webhook secrets derived
- 🟡 Dependency vulnerability scanning: local audit clean, weekly CI job not yet run
- ✅ Security headers
- ✅ Audit logging: auth, session, role and key events

</details>
<details>
<summary><b>3. Database Standards</b></summary>

- ✅ Database-agnostic architecture: tests pass on SQLite, PostgreSQL 16, MySQL 8.0
- ✅ ORM / data access abstraction: SQLAlchemy only
- ✅ Database connection pooling: configurable, not load tested
- ✅ Schema planning
- ✅ Version-controlled migrations
- ✅ Primary and foreign keys
- ✅ Unique constraints
- ✅ Proper indexing
- ✅ N+1 query prevention: member list tested
- ✅ Transaction management: only services commit
- 🟡 Query optimization: indexes and slow query log, no load profiling
- 🟡 Connection timeout: set, never forced in a test
- ✅ Database error handling
- ✅ Backup and restore strategy: round trip on all three databases, scheduling is yours
- ✅ Data retention policy: accounts are never purged
- 🟡 Database access permissions: PostgreSQL role checked, MySQL script not run
- ✅ Tenant isolation (if multi-tenant): switchable with MULTI_TENANT

</details>
<details>
<summary><b>4. API Standards</b></summary>

- ✅ RESTful API conventions
- ✅ API versioning
- ✅ Consistent response structure
- ✅ Consistent error response structure: one tested shape
- ✅ HTTP status code conventions
- ✅ Request validation
- ✅ Response validation: typed response models
- ✅ Pagination
- ✅ Filtering and sorting
- ✅ Search conventions: text search
- ✅ API documentation (OpenAPI): exportable, docs shown in debug only
- ✅ Request size limits
- ✅ Request timeout: 504 at the limit, started work finishes
- ✅ Idempotency for critical operations: webhooks and API keys, upload replay untested
- ✅ API deprecation policy: helper and written policy

</details>
<details>
<summary><b>5. Authentication and Authorization</b></summary>

- ✅ Registration
- ✅ Login
- ✅ Logout / session invalidation
- ✅ Email verification: real mail delivery untested
- ✅ Password reset: real mail delivery untested
- ✅ Password change
- ✅ Refresh token management
- ❌ Multi-factor authentication: opening left in mfa.py
- ✅ Role management: custom roles and members over the API
- ✅ Permission management: defined in code, assigned over the API
- ✅ Account lockout / abuse controls
- ✅ Admin access controls

</details>
<details>
<summary><b>6. Error Handling</b></summary>

- ✅ Centralized exception handling
- ✅ Custom exception classes
- ✅ Validation error handling
- ✅ Database error handling
- 🟡 External API error handling: outbound webhooks only
- ✅ Safe client-facing error messages
- 🟡 No stack trace exposure in production: untested
- 🟡 Graceful shutdown: untested
- ✅ Retry policies: outbox delivery
- 🟡 Timeout handling

</details>
<details>
<summary><b>7. Logging and Monitoring</b></summary>

- ✅ Structured logging
- ✅ Request ID / correlation ID
- ✅ Error logging
- ✅ Authentication event logging
- ✅ Audit trails
- ✅ Performance monitoring: latency histogram at /metrics
- ✅ Database monitoring: slow query log and pool gauge
- ✅ Health checks
- ✅ Readiness checks: database and Redis
- 🟡 Alerting: rules in ops/alerts.yml, never loaded
- 🟡 Log retention: Docker size rotation, not run
- ✅ Sensitive data redaction: tokens, keys and passwords

</details>
<details>
<summary><b>8. Performance and Scalability</b></summary>

- ✅ Caching strategy: queue gauges cached, rules in PERFORMANCE.md
- ✅ Redis support
- ✅ Pagination
- ✅ Database indexing
- ✅ N+1 query prevention: member list tested
- ✅ Background job processing
- 🟡 Queue management: dead letters need manual retry
- 🟡 Connection pooling: not tuned
- 🟡 Asynchronous processing: synchronous by design
- ✅ Concurrency limits: per process
- ✅ Load testing: scripts/load.py, run once
- 🟡 Performance benchmarks: one baseline on a 1 CPU sandbox
- 🟡 Horizontal scalability: two workers on one host

</details>
<details>
<summary><b>9. Testing Standards</b></summary>

- ✅ Unit testing
- ✅ Integration testing
- ✅ API testing
- ✅ Authentication testing
- ✅ Authorization testing
- ✅ Security testing
- ✅ Database testing
- ✅ Migration testing
- ❌ End-to-end testing
- ❌ Load testing
- ✅ Test coverage reporting: 94% with pytest-cov
- 🟡 Automated test execution: CI never run

</details>
<details>
<summary><b>10. DevOps and Deployment</b></summary>

- 🟡 Environment separation
- 🟡 Environment variable validation: untested
- ✅ `.env.example`
- ✅ `.gitignore`
- 🟡 Docker support: never run
- 🟡 Docker Compose: never run
- 🟡 CI/CD pipeline: never run
- 🟡 Automated migrations: Compose step, never run
- 🟡 Health checks: endpoints only
- 🟡 Production configuration
- ❌ HTTPS enforcement: expects an HTTPS proxy
- 🟡 Secret management: environment variables only
- ❌ Deployment rollback
- 🟡 Database backup: scripts tested, not scheduled
- ❌ Disaster recovery

</details>
<details>
<summary><b>11. Code Quality and Maintenance</b></summary>

- 🟡 Type hints
- 🟡 Consistent formatting: no formatter check
- ✅ Linting: ruff
- 🟡 Static analysis: no type checker
- ✅ Dependency management
- ✅ Lockfile
- ✅ Documentation: detailed README
- ✅ Reusable components
- 🟡 Avoid duplicated logic
- ❌ Code review standards
- ✅ Architecture documentation: README architecture section
- 🟡 Dependency update policy: Dependabot configured, not yet run

</details>
<details>
<summary><b>12. AI Integration Security</b></summary>

- ➖ Prompt injection protection: no AI features yet, see EXTENDING.md
- ➖ Tool permission restrictions: no AI features yet, see EXTENDING.md
- ➖ Model output validation: no AI features yet, see EXTENDING.md
- ➖ AI request limits: no AI features yet, see EXTENDING.md
- ➖ Token usage limits: no AI features yet, see EXTENDING.md
- ➖ AI cost monitoring: no AI features yet, see EXTENDING.md
- ➖ Sensitive data protection: no AI features yet, see EXTENDING.md
- ➖ Human approval for consequential actions: no AI features yet, see EXTENDING.md
- ➖ AI activity auditing: no AI features yet, see EXTENDING.md

</details>
<details>
<summary><b>13. Production Readiness</b></summary>

- ❌ Security review completed
- ✅ All critical tests passing: locally, 49 tests
- 🟡 No known critical vulnerabilities: dependency audit only, no security review
- 🟡 Database backup verified: restore proven on test data only
- ❌ Recovery procedure tested
- ❌ Monitoring configured
- ❌ Alerting configured
- 🟡 Secrets secured: depends on host
- ✅ Authentication verified: by tests
- ✅ Authorization verified: by tests
- 🟡 Rate limiting enabled: auth routes only
- 🟡 Deployment procedure documented: local and Compose steps only
- ❌ Rollback procedure documented

</details>

### Implementation priority

| Priority | Scope                                        |
| -------- | -------------------------------------------- |
| P0       | Security, authentication, database integrity |
| P1       | API architecture, validation, error handling |
| P2       | Testing, logging, monitoring                 |
| P3       | Caching, queues, scalability                 |
| P4       | Advanced integrations and optimization       |

### Rules

- **Database-agnostic** means the architecture is not tightly coupled to one database. Database-specific features still need compatibility checks.
- Mark an item as not applicable only when the reason is documented.
- A checked item means implemented and verified, not merely planned.

## Production checklist

- [ ] Unique secrets from a secret store, `DEBUG=false`
- [ ] PostgreSQL or MySQL with the restricted runtime user
- [ ] HTTPS at a reverse proxy, with Uvicorn `--forwarded-allow-ips` set to it
- [ ] Working mail, private storage bucket
- [ ] Scheduled backups and a tested restore
- [ ] Prometheus alerts loaded and reaching someone
- [ ] Docker build and CI passing
- [ ] Independent security review

## Known limitations

- Not built: MFA, AI controls, SMS, deployment and rollback tooling.
- Docker Compose and the CI workflow have not been run by the author of this code.
- Two admins demoting each other at the same moment could leave a tenant without one.
- Registration reveals whether an email is already taken.
- Anyone who knows an email can lock that account for 15 minutes.
- Strict type checking (mypy) does not pass yet.
- Uvicorn's own log lines are plain text, not JSON.

## License

No license file is included. Add one before sharing this code.
