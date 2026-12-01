import json


def test_site_boundary_and_permission_records_are_created_as_unverified(client):
    site_response = client.post(
        "/api/v1/sites",
        json={"name": "Research test site", "commodity": "test material"},
    )
    assert site_response.status_code == 201
    site_id = site_response.json()["id"]
    assert site_response.json()["record_status"] == "operator_entered"

    boundary_response = client.post(
        "/api/v1/boundaries/manual",
        json={
            "site_id": site_id,
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [[75, 10], [75.001, 10], [75.001, 10.001], [75, 10.001], [75, 10]]
                ],
            },
            "source_reference": "integration-test fixture",
        },
    )
    assert boundary_response.status_code == 201
    assert boundary_response.json()["verification_status"] == "unverified"
    assert boundary_response.json()["area_m2"] > 0

    permission_response = client.post(
        "/api/v1/permissions",
        json={
            "site_id": site_id,
            "instrument_type": "test-only record",
            "valid_from": "2020-01-01",
            "valid_to": "2022-01-01",
            "source_reference": "integration-test fixture",
        },
    )
    assert permission_response.status_code == 201
    assert permission_response.json()["verification_status"] == "unverified"

    version_response = client.post(
        f"/api/v1/permissions/{permission_response.json()['id']}/versions",
        json={
            "site_id": site_id,
            "boundary_version_id": boundary_response.json()["id"],
            "instrument_type": "test-only record",
            "valid_from": "2022-01-02",
            "source_reference": "integration-test amendment",
        },
    )
    assert version_response.status_code == 201
    assert version_response.json()["version_number"] == 2
    assert version_response.json()["boundary_version_id"] == boundary_response.json()["id"]


def test_permission_expiry_before_start_is_rejected(client):
    site_response = client.post("/api/v1/sites", json={"name": "Date validation test"})
    assert site_response.status_code == 201
    response = client.post(
        "/api/v1/permissions",
        json={
            "site_id": site_response.json()["id"],
            "instrument_type": "test-only record",
            "valid_from": "2022-01-01",
            "valid_to": "2021-12-31",
        },
    )
    assert response.status_code == 422


def test_permission_cannot_be_marked_verified_during_initial_entry(client):
    site_response = client.post("/api/v1/sites", json={"name": "Unverified permission test"})
    assert site_response.status_code == 201
    response = client.post(
        "/api/v1/permissions",
        json={
            "site_id": site_response.json()["id"],
            "instrument_type": "test-only record",
            "valid_from": "2022-01-01",
            "verification_status": "official_verified",
        },
    )
    assert response.status_code == 422


def test_geojson_file_import_is_saved_unverified(client):
    site_response = client.post("/api/v1/sites", json={"name": "GeoJSON import test"})
    assert site_response.status_code == 201
    geojson = {
        "type": "Feature",
        "properties": {"record": "integration-test fixture"},
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [[75, 10], [75.001, 10], [75.001, 10.001], [75, 10.001], [75, 10]]
            ],
        },
    }
    response = client.post(
        "/api/v1/boundaries/import",
        data={"site_id": site_response.json()["id"], "source_reference": "integration test"},
        files={"file": ("boundary.geojson", json.dumps(geojson), "application/geo+json")},
    )
    assert response.status_code == 201
    assert response.json()["source_type"] == "official_import"
    assert response.json()["verification_status"] == "unverified"
