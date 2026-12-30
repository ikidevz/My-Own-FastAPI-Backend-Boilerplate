# Webhooks: implementation guide

Already here: register a URL, send signed events, retry, dead-letter. It needs the worker.

## Use it
1. As a tenant admin, `POST /api/v1/webhooks` with `{"url": "https://..."}`. Save the secret.
2. `POST /api/v1/webhooks/ping` and watch your receiver.

## Send your own event
In a service, before the commit that saves your change:

    events.publish(db, tenant_id, "order.paid", {"order_id": order.id})
    db.commit()

## Verify on the receiving side

    expected = hmac.new(secret.encode(), timestamp.encode() + b"." + raw_body, "sha256").hexdigest()
    ok = hmac.compare_digest(expected, signature) and abs(time.time() - int(timestamp)) < 300

`timestamp` is `X-Timestamp`, `signature` is `X-Signature`. De-duplicate on the body's `id`.

## Left for you to add (in `app/features/events/`)
- Delete or rotate: a repository function by id **and tenant**, then a route using `Manager`.
- Choose events per webhook: an `event_types` column (with a migration), filtered in `fan_out`.
- Retry dead letters: set `status="pending"`, `attempts=0`, scoped to the tenant.
- Receiving webhooks: a route that verifies the raw body's signature before parsing it.

In production, also block the worker's access to private networks.

## Receiving
`webhooks.verify(secret, x_timestamp, x_signature, raw_body)` checks signature and age.
