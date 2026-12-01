from datetime import date

import httpx

from app.satellite.stac import STACClient, assess_item


def _item(
    *,
    assets=None,
    properties=None,
):
    return {
        "type": "Feature",
        "id": "test-item",
        "assets": assets or {},
        "properties": properties or {},
    }


def test_sentinel1_metadata_requires_iw_and_both_polarizations():
    item = _item(
        assets={"vv": {}, "vh": {}},
        properties={
            "sar:polarizations": ["VV", "VH"],
            "sar:instrument_mode": "IW",
        },
    )
    assert assess_item(item, "sentinel1") == (True, [])

    item["properties"]["sar:polarizations"] = ["VV"]
    valid, reasons = assess_item(item, "sentinel1")
    assert not valid
    assert any(reason.startswith("missing_polarizations:") for reason in reasons)


def test_sentinel2_metadata_rejects_high_cloud_and_missing_band_assets():
    assets = {name: {} for name in ("B02", "B04", "B08", "B11", "B12", "SCL")}
    item = _item(assets=assets, properties={"eo:cloud_cover": 81})
    valid, reasons = assess_item(item, "sentinel2", max_cloud_cover=80)
    assert not valid
    assert "cloud_cover_above_threshold" in reasons

    item["properties"]["eo:cloud_cover"] = 20
    del item["assets"]["SCL"]
    valid, reasons = assess_item(item, "sentinel2", max_cloud_cover=80)
    assert not valid
    assert "missing_assets:SCL" in reasons


def test_landsat_metadata_only_accepts_landsat_8_or_9():
    assets = {
        name: {}
        for name in ("blue", "red", "nir08", "swir16", "swir22", "qa_pixel")
    }
    item = _item(
        assets=assets,
        properties={"eo:cloud_cover": 5, "platform": "landsat-7"},
    )
    valid, reasons = assess_item(item, "landsat")
    assert not valid
    assert "platform_not_landsat_8_or_9" in reasons

    item["properties"]["platform"] = "landsat-9"
    assert assess_item(item, "landsat") == (True, [])


def test_stac_search_follows_pagination_body():
    requests = []

    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(
                200,
                json={
                    "features": [{"id": "page-1"}],
                    "links": [
                        {
                            "rel": "next",
                            "href": "https://example.test/search",
                            "method": "POST",
                            "body": {"collections": ["test"], "token": "next-page"},
                        }
                    ],
                },
            )
        return httpx.Response(200, json={"features": [{"id": "page-2"}], "links": []})

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = STACClient(
        endpoint="https://example.test",
        client=http_client,
        backoff_seconds=0,
    )
    items = list(
        client.search(
            "test",
            {"type": "Polygon", "coordinates": []},
            date(2020, 1, 1),
            date(2020, 12, 31),
        )
    )
    assert [item["id"] for item in items] == ["page-1", "page-2"]
    assert len(requests) == 2
    assert requests[1].content == b'{"collections":["test"],"token":"next-page"}'
    http_client.close()


def test_stac_request_retries_transient_server_error():
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503, json={"detail": "temporarily unavailable"})
        return httpx.Response(200, json={"id": "test"})

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = STACClient(
        endpoint="https://example.test",
        client=http_client,
        backoff_seconds=0,
    )
    assert client.collection("test") == {"id": "test"}
    assert attempts == 2
    http_client.close()
