"""python scripts/load.py URL [-n 2000] [-c 50] [-H "Name: value"]  -> JSON on stdout"""
import argparse
import asyncio
import json
import time

import httpx


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("url")
    p.add_argument("-n", type=int, default=2000)
    p.add_argument("-c", type=int, default=50)
    p.add_argument("-H", action="append", default=[])
    args = p.parse_args()
    gate, times, errors = asyncio.Semaphore(args.c), [], []
    headers = dict(h.split(": ", 1) for h in args.H)

    async with httpx.AsyncClient(headers=headers, timeout=10, trust_env=False) as client:
        async def one() -> None:
            async with gate:
                start = time.perf_counter()
                try:
                    (await client.get(args.url)).raise_for_status()
                except httpx.HTTPError:
                    errors.append(1)
                times.append((time.perf_counter() - start) * 1000)

        started = time.perf_counter()
        await asyncio.gather(*(one() for _ in range(args.n)))
        total = time.perf_counter() - started
    times.sort()
    at = lambda q: round(times[int(q * (len(times) - 1))], 1)
    print(json.dumps({"requests": args.n, "errors": len(errors), "per_second": round(args.n / total),
                      "p50_ms": at(0.5), "p95_ms": at(0.95), "p99_ms": at(0.99)}))

if __name__ == "__main__":
    asyncio.run(main())
