"""Launcher configuration, occupied ports and the owned server lifecycle."""
import errno
import json
import os
import signal
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

import pytest

from scripts.launcher_server import configure_local_demo, reserve_socket


@pytest.fixture
def launcher_environment(monkeypatch):
    for key in ("DEMO_MODE", "COOKIE_SECURE", "PORT", "HOST", "PUBLIC_BASE_URL", "DEBUG"):
        monkeypatch.delenv(key, raising=False)


def test_existing_environment_file_is_preserved(tmp_path, launcher_environment):
    settings = b"DEMO_MODE=true\nPORT=8765\nHOST=0.0.0.0\nPUBLIC_BASE_URL=https://example.invalid\n"
    path = tmp_path / ".env"
    path.write_bytes(settings)
    try:
        assert configure_local_demo(tmp_path) == 8765
        assert path.read_bytes() == settings
    finally:
        # python-dotenv writes directly to os.environ, outside monkeypatch.
        for key in ("DEMO_MODE", "PORT", "HOST", "PUBLIC_BASE_URL"):
            os.environ.pop(key, None)


@pytest.mark.parametrize("port", ["bad", "-1", "65536"])
def test_invalid_port_has_clear_error(tmp_path, launcher_environment, monkeypatch, port):
    monkeypatch.setenv("PORT", port)
    with pytest.raises(ValueError, match="PORT must"):
        configure_local_demo(tmp_path)


def test_non_demo_configuration_is_not_downgraded(tmp_path, launcher_environment, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    with pytest.raises(ValueError, match="DEMO_MODE=true"):
        configure_local_demo(tmp_path)
    assert os.environ["DEMO_MODE"] == "false"


def test_secure_cookies_are_not_downgraded(tmp_path, launcher_environment, monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "true")
    with pytest.raises(ValueError, match="requires HTTPS"):
        configure_local_demo(tmp_path)
    assert os.environ["COOKIE_SECURE"] == "true"


def test_busy_port_gets_another_loopback_port():
    with reserve_socket(0) as original:
        port = original.getsockname()[1]
        with reserve_socket(port) as alternative:
            assert alternative.getsockname()[0] == "127.0.0.1"
            assert alternative.getsockname()[1] != port
        assert original.fileno() != -1


def test_bind_permission_errors_are_not_hidden(monkeypatch):
    class DeniedSocket:
        closed = False

        def bind(self, _address):
            raise PermissionError(errno.EACCES, "Denied")

        def close(self):
            self.closed = True

    listener = DeniedSocket()
    monkeypatch.setattr(socket, "socket", lambda *_: listener)
    with pytest.raises(PermissionError):
        reserve_socket(8000)
    assert listener.closed


def test_real_server_readiness_and_stop_with_occupied_port(tmp_path):
    root = Path(__file__).resolve().parents[1]
    ready = tmp_path / "ready.json"
    env = dict(os.environ, DB_FILENAME=str(tmp_path / "launcher.db"), DEMO_MODE="true",
               COOKIE_SECURE="false", MPLCONFIGDIR=str(tmp_path / "matplotlib"),
               SECRET_KEY="isolated-launcher-test-secret-only", PYTHONDONTWRITEBYTECODE="1")
    with reserve_socket(0) as unrelated, (tmp_path / "server.log").open("w+") as log:
        occupied_port = unrelated.getsockname()[1]
        env["PORT"] = str(occupied_port)
        child = subprocess.Popen([sys.executable, str(root / "scripts/launcher_server.py"),
                                  "--ready-file", str(ready)], cwd=root, env=env, stdout=log, stderr=log,
                                 creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
        try:
            deadline = time.monotonic() + 40
            while not ready.exists() and child.poll() is None and time.monotonic() < deadline:
                time.sleep(0.05)
            log.flush()
            log.seek(0)
            assert ready.exists(), log.read()
            payload = json.loads(ready.read_text())
            assert payload["pid"] == child.pid
            from urllib.parse import urlsplit
            url = urlsplit(payload["url"])
            assert url.hostname == "127.0.0.1"
            assert url.port != occupied_port
            with urlopen(payload["url"], timeout=10) as response:
                assert response.status == 200
                assert b"HealthScout" in response.read()
            if os.name == "nt":
                child.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                child.terminate()
            child.wait(timeout=12)
            assert not ready.exists()
            with socket.socket() as probe:
                assert probe.connect_ex(("127.0.0.1", url.port)) != 0
            # Stopping our child must leave the original listener intact.
            with socket.create_connection(("127.0.0.1", occupied_port), timeout=2):
                pass
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
