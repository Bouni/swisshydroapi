import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(populated):
    # not used as context manager, so the lifespan (BAFU updater) does not run
    return TestClient(app)


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "SwissHydroApi" in r.text


def test_docs(client):
    assert client.get("/docs").status_code == 200


def test_stations(client):
    r = client.get("/api/v1/stations")
    assert r.status_code == 200
    assert [s["id"] for s in r.json()] == ["2009", "2016"]


def test_stations_data(client):
    r = client.get("/api/v1/stations/data")
    assert r.status_code == 200
    assert set(r.json()) == {"2009", "2016"}


@pytest.mark.parametrize("key", ["2009", "Porte du Scex"])
def test_station_by_id_or_name(client, key):
    r = client.get(f"/api/v1/station/{key}")
    assert r.status_code == 200
    assert r.json()["water-body-name"] == "Rhone"


def test_station_not_found(client):
    r = client.get("/api/v1/station/nope")
    assert r.status_code == 404
    assert r.json() == {"detail": "Station not found"}


def test_station_data_cached_until_file_changes(client, populated):
    from app import bafu
    from app.cache import cache

    first = cache.get("station_data.json")
    assert cache.get("station_data.json") is first  # unchanged file -> cache hit

    data = {"9999": {"name": "New", "water-body-name": "Aare", "water-body-type": "river", "parameters": {}}}
    bafu.write_output({}, data)  # replaces the file atomically, like the updater does

    assert cache.get("station_data.json") is not first
    assert client.get("/api/v1/station/New").json()["water-body-name"] == "Aare"
    assert client.get("/api/v1/station/2009").status_code == 404
    assert client.get("/api/v1/stations").json() == [
        {"id": "9999", "name": "New", "water-body-name": "Aare", "water-body-type": "river"}
    ]


def test_data_not_available_yet(data_dir):
    r = TestClient(app).get("/api/v1/stations")
    assert r.status_code == 503
    assert r.json() == {"detail": "Data not available yet"}
