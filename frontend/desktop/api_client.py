"""Small public API client; no credentials or patient records are stored here."""
import json
import queue
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


class ApiError(Exception):
    """An actionable connection, response or validation error."""


class HealthScoutClient:
    def __init__(self, base_url="http://127.0.0.1:8000", opener=urlopen):
        try:
            parsed = urlsplit(base_url.strip())
        except ValueError as exc:
            raise ApiError("The server address is invalid.") from exc
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                or any(character.isspace() for character in parsed.netloc)
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or parsed.path not in {"", "/"}):
            raise ApiError("Enter an HTTP(S) server origin, such as http://127.0.0.1:8000")
        try:
            parsed.port
        except ValueError as exc:
            raise ApiError("The server port is invalid.") from exc
        self.base_url = base_url.strip().rstrip("/")
        self._opener = opener

    def hospitals(self, district="", query="", only_icu=False):
        params = {"only_icu": str(bool(only_icu)).lower()}
        if district and district != "All districts":
            params["district"] = district
        if query.strip():
            params["q"] = query.strip()
        request = Request(self.base_url + "/api/v1/hospitals?" + urlencode(params),
                          headers={"Accept": "application/json"})
        try:
            with self._opener(request, timeout=8) as response:
                raw = response.read(5_000_001)
                if len(raw) > 5_000_000:
                    raise ApiError("The server response is too large.")
                records = json.loads(raw)
            if not isinstance(records, list):
                raise ApiError("The server returned an unexpected hospital response.")
            for record in records:
                if (not isinstance(record, dict) or type(record.get("id")) is not int
                        or record["id"] <= 0
                        or not all(isinstance(record.get(k), str) for k in ("name", "district", "phone"))
                        or (record.get("bed_status") is not None and not isinstance(record["bed_status"], dict))):
                    raise ApiError("The server returned an invalid hospital record.")
            return records
        except HTTPError as exc:
            raise ApiError(f"Server returned HTTP {exc.code}. Check the server address and try again.") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise ApiError("Cannot reach HealthScout. Start python main.py and check the server address.") from exc
        except (ValueError, UnicodeError) as exc:
            raise ApiError("The server response is not valid JSON.") from exc

    def hospital_url(self, hospital_id):
        if type(hospital_id) is not int or hospital_id <= 0:
            raise ApiError("Select a valid hospital first.")
        return f"{self.base_url}/hospitals/{hospital_id}"


class BackgroundTasks:
    """Workers do I/O; the GUI thread drains a queue and updates widgets."""
    def __init__(self):
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="healthscout-gui")
        self._results = queue.Queue()

    def submit(self, operation):
        def work():
            try:
                self._results.put((True, operation()))
            except Exception as exc:
                self._results.put((False, exc))
        return self._executor.submit(work)

    def poll(self):
        try:
            return self._results.get_nowait()
        except queue.Empty:
            return None

    def close(self):
        self._executor.shutdown(wait=False, cancel_futures=True)


def bed_summary(hospital):
    """Preserve the server's source/freshness decision instead of treating stale counts as live."""
    bed = hospital.get("bed_status") or {}
    if not bed.get("is_usable"):
        return "Unknown", "Unknown", str(bed.get("data_source", "unknown"))
    return (str(bed.get("available_icu_beds", "Unknown")),
            str(bed.get("available_general_beds", "Unknown")),
            str(bed.get("data_source", "unknown")))
