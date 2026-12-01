from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from datetime import date
from typing import Any

import httpx

logger = logging.getLogger(__name__)

PLANETARY_COMPUTER_STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"

COLLECTIONS = {
    "sentinel1": "sentinel-1-grd",
    "sentinel2": "sentinel-2-l2a",
    "landsat": "landsat-c2-l2",
    "dem": "cop-dem-glo-30",
}

REQUIRED_ASSETS = {
    "sentinel1": {"vv", "vh"},
    "sentinel2": {"B02", "B04", "B08", "B11", "B12", "SCL"},
    "landsat": {"blue", "red", "nir08", "swir16", "swir22", "qa_pixel"},
}


class STACRequestError(RuntimeError):
    """A public STAC request failed after its bounded retry policy."""


class STACClient:
    def __init__(
        self,
        endpoint: str = PLANETARY_COMPUTER_STAC,
        *,
        client: httpx.Client | None = None,
        retries: int = 3,
        backoff_seconds: float = 0.5,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.client = client or httpx.Client(timeout=45.0, follow_redirects=True)
        self._owns_client = client is None
        self.retries = retries
        self.backoff_seconds = backoff_seconds

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def collection(self, collection_id: str) -> dict[str, Any]:
        response = self._request("GET", f"{self.endpoint}/collections/{collection_id}")
        return response.json()

    def search(
        self,
        collection_id: str,
        geometry: dict[str, Any],
        start: date,
        end: date,
        *,
        limit: int = 100,
    ) -> Iterator[dict[str, Any]]:
        body: dict[str, Any] = {
            "collections": [collection_id],
            "intersects": geometry,
            "datetime": f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z",
            "limit": limit,
        }
        method = "POST"
        url = f"{self.endpoint}/search"
        while True:
            if method == "POST":
                response = self._request(method, url, json=body)
            else:
                response = self._request(method, url)
            document = response.json()
            for item in document.get("features", []):
                yield item

            next_link = next(
                (link for link in document.get("links", []) if link.get("rel") == "next"),
                None,
            )
            if next_link is None:
                break
            method = str(next_link.get("method", "GET")).upper()
            url = str(next_link["href"])
            body = next_link.get("body", {})
            if method == "POST" and not body:
                raise STACRequestError("STAC pagination link omitted its POST body")

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        for attempt in range(self.retries + 1):
            try:
                response = self.client.request(method, url, **kwargs)
                if response.status_code == 429 or response.status_code >= 500:
                    response.raise_for_status()
                response.raise_for_status()
                return response
            except httpx.HTTPError as exc:
                if attempt >= self.retries:
                    raise STACRequestError(
                        f"{method} {url} failed after {attempt + 1} attempt(s): {exc}"
                    ) from exc
                delay = self.backoff_seconds * (2**attempt)
                logger.warning(
                    "STAC request failed; retrying",
                    extra={"url": url, "attempt": attempt + 1, "retry_in_seconds": delay},
                )
                time.sleep(delay)
        raise AssertionError("unreachable")


def assess_item(
    item: dict[str, Any],
    sensor: str,
    *,
    max_cloud_cover: float = 80.0,
) -> tuple[bool, list[str]]:
    """Assess catalog metadata and required assets; does not claim pixel-level validity."""
    assets = set(item.get("assets", {}))
    missing_assets = REQUIRED_ASSETS[sensor] - assets
    reasons = [f"missing_assets:{','.join(sorted(missing_assets))}"] if missing_assets else []
    properties = item.get("properties", {})

    if sensor == "sentinel1":
        polarizations = {
            str(value).upper()
            for value in properties.get("sar:polarizations", [])
        }
        missing_polarizations = {"VV", "VH"} - polarizations
        if missing_polarizations:
            reasons.append(f"missing_polarizations:{','.join(sorted(missing_polarizations))}")
        if properties.get("sar:instrument_mode") != "IW":
            reasons.append("instrument_mode_not_IW")
    else:
        cloud_cover = properties.get("eo:cloud_cover")
        if not isinstance(cloud_cover, (int, float)):
            reasons.append("cloud_cover_missing")
        elif cloud_cover > max_cloud_cover:
            reasons.append("cloud_cover_above_threshold")
        if sensor == "landsat":
            platform = str(properties.get("platform", "")).lower()
            if not ("landsat-8" in platform or "landsat-9" in platform):
                reasons.append("platform_not_landsat_8_or_9")

    return not reasons, reasons
