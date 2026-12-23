"""Sequential first-party TLS reconciliation without touching original input pointers."""

import hashlib
import time

import httpx

from .daily import hash_file, read_json
from .duka import BASE, MAX_ATTEMPTS, address, atomic, decode, retry_delay


def confirm(client, item, cache):
    symbol, month = item["symbol"], item["month"]
    url = address(symbol, month, "https")
    target = cache / f"{symbol}-{month}.bi5"
    if not target.exists():
        for attempt in range(MAX_ATTEMPTS):
            try:
                with client.stream("GET", url) as response:
                    response.raise_for_status()
                    data = bytearray()
                    for chunk in response.iter_bytes(8192):
                        data.extend(chunk)
                        if len(data) > 65536:
                            raise ValueError("Archive too large")
                break
            except httpx.HTTPError as exc:
                if attempt == MAX_ATTEMPTS - 1:
                    raise
                time.sleep(retry_delay(exc, attempt))
        decode(bytes(data), symbol, month)
        if hashlib.sha256(data).hexdigest() != item["digest"]:
            raise ValueError(f"Changed source {symbol} {month}")
        with target.open("xb") as handle:
            handle.write(data)
    if hash_file(target) != item["digest"]:
        raise ValueError("Authentication mismatch")


def run():
    pub = read_json(BASE / "published.json")
    path = BASE / "runs" / pub["folder"] / "inputs.json"
    if hash_file(path) != pub["hashes"]["inputs.json"]:
        raise ValueError("Inputs changed")
    cache = path.parents[2] / "tls" / pub["folder"]
    cache.mkdir(parents=True, exist_ok=True)
    items = [
        item
        for group in read_json(path)["raw"].values()
        for item in group
        if item["scheme"] == "http"
    ]
    state = {"pending": len(items), "verified": 0, "started": int(time.time())}
    with httpx.Client(timeout=20) as client:
        for item in items:
            try:
                cached = (cache / f"{item['symbol']}-{item['month']}.bi5").exists()
                confirm(client, item, cache)
                state["verified"] += 1
                state["pending"] -= 1
                if not cached:
                    time.sleep(2)
            except (httpx.HTTPError, ValueError, OSError) as exc:
                state["stopped"] = str(exc)[:200]
                break
            finally:
                atomic(cache / "progress.json", state)
    print(state)
    if state["pending"]:
        raise SystemExit(1)


if __name__ == "__main__":
    run()
