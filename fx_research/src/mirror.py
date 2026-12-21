"""Fetch pinned hourly mirror files over TLS and verify published LFS hashes."""

import hashlib
import json
import re
import uuid

import httpx

from .daily import BASE, SYMBOLS, hash_file, read_json

EXT = BASE / "external"
REPO = "Yllvar/fx-historical-data"
REV = "4e694887c7f63d7e2c15a66aeebc4f45450cb381"
ROOT_URL = "https://huggingface.co/"
ALL = (*SYMBOLS, "XAUUSD", "XAGUSD")


def catalog():
    EXT.mkdir(exist_ok=True, parents=True)
    path = EXT / "hf.json"
    if not path.exists():
        r = httpx.get(ROOT_URL + "api/datasets/" + REPO + "?blobs=true", timeout=30)
        r.raise_for_status()
        if r.json()["sha"] != REV:
            raise ValueError("Review new mirror revision before using")
        path.write_bytes(r.content)
    meta = read_json(path)
    if meta["sha"] != REV or meta["id"] != REPO:
        raise ValueError("Wrong mirror")
    items = {row["rfilename"]: row for row in meta["siblings"]}
    hashes = {k: v["lfs"]["sha256"] for k, v in items.items() if "_H1.parquet" in k}
    if (
        hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
        != "0a98ab9415cc466c3189dc03faf300230190f2f205ea5e5b18da84d2e3649413"
    ):
        raise ValueError("Unexpected H1 digests")
    return items


def checked(s, items, download=False, interval="H1"):
    if s not in ALL:
        raise ValueError(s)
    if interval != "H1" and (s, interval) != ("XAGUSD", "M30"):
        raise ValueError(interval)
    key = f"{s}/{s}_{interval}.parquet"
    row = items[key]
    digest = row["lfs"]["sha256"]
    if (
        interval == "M30"
        and digest != "7ead88436d819b6d90a9e97d86bad79b655e3773a0086ecabff4c6f2afb336af"
    ):
        raise ValueError("Unexpected silver digest")
    if not re.fullmatch("[0-9a-f]{64}", digest) or not 0 < row["size"] <= 16000000:
        raise ValueError(key)
    target = EXT / (s + ("" if interval == "H1" else "_M30") + ".parquet")
    if not target.exists() and download:
        tmp = target.with_suffix("." + uuid.uuid4().hex)
        url = ROOT_URL + "datasets/" + REPO + "/resolve/" + REV + "/" + key
        with httpx.Client(timeout=60) as client:
            for _ in range(5):
                if httpx.URL(url).scheme != "https":
                    raise ValueError("Insecure redirect")
                with client.stream("GET", url) as r:
                    if r.is_redirect:
                        url = str(r.next_request.url)
                        continue
                    r.raise_for_status()
                    with tmp.open("xb") as out:
                        for chunk in r.iter_bytes(65536):
                            if out.tell() + len(chunk) > row["size"]:
                                raise ValueError(key)
                            out.write(chunk)
                    if hash_file(tmp) != digest:
                        raise ValueError(key)
                    tmp.replace(target)
                    break
    if hash_file(target) != digest:
        raise ValueError(s)
    return target


if __name__ == "__main__":
    items = catalog()

    def fetch(s):
        try:
            checked(s, items, True)
            print(s, "OK", flush=True)
        except httpx.HTTPStatusError as exc:
            print(s, exc.response.status_code, flush=True)
            if exc.response.status_code == 429:
                raise SystemExit("Rate limited")
        except (OSError, httpx.HTTPError, ValueError) as exc:
            print(s, type(exc).__name__, flush=True)

    for s in ("XAUUSD", "XAGUSD", *SYMBOLS):
        fetch(s)
