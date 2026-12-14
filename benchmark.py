import asyncio
import time

import httpx

BASE_URL = "http://127.0.0.1:8000"
TOTAL = 100


async def run(client, label, path):
    start = time.perf_counter()
    responses = await asyncio.gather(*[client.get(BASE_URL + path) for _ in range(TOTAL)])
    seconds = time.perf_counter() - start
    ok = sum(response.status_code == 200 for response in responses)
    print(f"{label}: {ok} requests in {seconds:.1f} s ({TOTAL / seconds:.0f} requests/sec)")


async def call_blocking():
    return httpx.get(BASE_URL + "/slow/async").status_code


async def call_fixed(client):
    response = await client.get(BASE_URL + "/slow/async")
    return response.status_code


async def main():
    async with httpx.AsyncClient(timeout=60, limits=httpx.Limits(max_connections=TOTAL)) as client:
        await run(client, "Sync", "/slow/sync")
        await run(client, "Async", "/slow/async")

        start = time.perf_counter()
        await asyncio.gather(*[call_blocking() for _ in range(10)])
        print(f"Before fix (httpx.get in async def): 10 requests in {time.perf_counter() - start:.1f} s")

        start = time.perf_counter()
        await asyncio.gather(*[call_fixed(client) for _ in range(10)])
        print(f"After fix (await client.get): 10 requests in {time.perf_counter() - start:.1f} s")


asyncio.run(main())
