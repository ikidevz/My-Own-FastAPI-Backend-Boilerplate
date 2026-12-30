"""Counters live in Redis, so all workers share them. Output is Prometheus text."""
BUCKETS = (0.05, 0.1, 0.25, 0.5, 1, 2.5, 5)

def record(store, method: str, route: str, status: int, seconds: float) -> None:
    method = method if method in {"GET", "POST", "PUT", "PATCH", "DELETE"} else "other"
    pipe = store.pipeline()
    pipe.hincrby("metrics:requests", f'method="{method}",route="{route}",status="{status}"', 1)
    for bucket in BUCKETS:
        pipe.hincrby("metrics:latency", str(bucket), int(seconds <= bucket))
    pipe.hincrby("metrics:latency", "+Inf", 1)
    pipe.hincrbyfloat("metrics:latency", "sum", seconds)
    pipe.execute()

def render(store, gauges: dict[str, int]) -> str:
    lines = [f"http_requests_total{{{k.decode()}}} {int(v)}" for k, v in store.hgetall("metrics:requests").items()]
    latency = {k.decode(): v.decode() for k, v in store.hgetall("metrics:latency").items()}
    for le in (*map(str, BUCKETS), "+Inf"):
        lines.append(f'http_request_seconds_bucket{{le="{le}"}} {latency.get(le, 0)}')
    lines.append(f"http_request_seconds_sum {latency.get('sum', 0)}")
    lines.append(f"http_request_seconds_count {latency.get('+Inf', 0)}")
    lines += [f"{name} {value}" for name, value in gauges.items()]
    return "\n".join(lines) + "\n"
