"""Cache only what may be stale for `ttl` seconds. Never permissions."""
import json
from collections.abc import Callable


def cached(store, key: str, ttl: int, compute: Callable):
    if (hit := store.get(key)) is not None:
        return json.loads(hit)
    value = compute()
    store.set(key, json.dumps(value), ex=ttl)
    return value
