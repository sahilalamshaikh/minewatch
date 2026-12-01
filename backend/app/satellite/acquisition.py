from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import planetary_computer
import pystac
from pystac_client import Client


class AcquisitionBlocker(RuntimeError):
    pass


def search_items(
    *,
    geometry: dict[str, Any],
    collection: str,
    start: date,
    end: date,
    endpoint: str = "https://planetarycomputer.microsoft.com/api/stac/v1",
) -> list[pystac.Item]:
    catalog = Client.open(endpoint)
    search = catalog.search(
        collections=[collection],
        intersects=geometry,
        datetime=f"{start.isoformat()}/{end.isoformat()}",
    )
    return list(search.items())


def signed_asset_url(item: pystac.Item, asset_key: str) -> str:
    signed_item = planetary_computer.sign_item(item)
    asset = signed_item.assets.get(asset_key)
    if asset is None:
        raise AcquisitionBlocker(f"STAC item {item.id} has no asset {asset_key}")
    return asset.href


def download_asset(
    url: str,
    destination: str | Path,
    *,
    timeout_seconds: float = 120.0,
) -> dict[str, Any]:
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with httpx.stream("GET", url, timeout=timeout_seconds, follow_redirects=True) as response:
        response.raise_for_status()
        with destination.open("wb") as file:
            for chunk in response.iter_bytes():
                file.write(chunk)
                digest.update(chunk)
    return {
        "path": str(destination),
        "sha256": digest.hexdigest(),
        "bytes": destination.stat().st_size,
    }
