"""Desktop client contract and worker behavior without requiring a display in CI."""
import io
import threading
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
import pytest
from frontend.desktop.api_client import HealthScoutClient, ApiError, BackgroundTasks, bed_summary


@pytest.mark.parametrize("url", ["file:///tmp/data", "ftp://localhost", "http://", "http://u:p@localhost", "http://localhost/app", "http://localhost?x=1", "http://localhost:bad", "http://[bad", "http://local host"])
def test_reject_invalid_origin(url):
    with pytest.raises(ApiError):
        HealthScoutClient(url)


def test_desktop_backend_contract(client):
    def open_request(request, timeout):
        assert timeout == 8
        url = urlsplit(request.full_url)
        response = client.get(url.path + "?" + url.query)
        assert response.status_code == 200
        return io.BytesIO(response.content)
    desktop = HealthScoutClient(opener=open_request)
    hospitals = desktop.hospitals()
    assert hospitals
    district = hospitals[0]["district"]
    filtered = desktop.hospitals(district=district, only_icu=True)
    assert all(h["district"] == district and h["bed_status"]["is_usable"]
               and h["bed_status"]["available_icu_beds"] > 0 for h in filtered)
    assert desktop.hospitals(query="hospital-that-does-not-exist") == []
    assert client.get(urlsplit(desktop.hospital_url(hospitals[0]["id"])).path).status_code == 200


@pytest.mark.parametrize("payload", [b"not json", b"{}", b'[{}]', b'[{"id":true}]'])
def test_malformed_response(payload):
    with pytest.raises(ApiError):
        HealthScoutClient(opener=lambda *a, **kw: io.BytesIO(payload)).hospitals()


@pytest.mark.parametrize("error", [URLError("offline"), TimeoutError(), HTTPError("http://localhost", 500, "error", {}, None)], ids=["url-error", "timeout", "http-error"])
def test_connection_failure_has_useful_message(error):
    def broken(*args, **kwargs):
        raise error
    with pytest.raises(ApiError, match="HealthScout|HTTP 500"):
        HealthScoutClient(opener=broken).hospitals()


def test_stale_census_not_displayed_as_live():
    assert bed_summary({"bed_status": {"is_usable": False, "available_icu_beds": 99}})[:2] == ("Unknown", "Unknown")
    assert bed_summary({"bed_status": {"is_usable": True, "available_icu_beds": 0, "available_general_beds": 7, "data_source": "demo"}}) == ("0", "7", "demo")


def test_background_tasks_return_values_and_exceptions():
    tasks = BackgroundTasks()
    try:
        assert tasks.poll() is None
        tasks.submit(threading.get_ident).result(timeout=2)
        success, worker_id = tasks.poll()
        assert success and worker_id != threading.get_ident()
        def fail():
            raise ApiError("offline")
        tasks.submit(fail).result(timeout=2)
        success, error = tasks.poll()
        assert not success and isinstance(error, ApiError)
    finally:
        tasks.close()
