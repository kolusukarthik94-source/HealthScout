"""Never run tests against the user's working database."""
import contextlib
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path
import pytest

_TEST_AREA = tempfile.TemporaryDirectory(prefix='healthscout-tests-')
_TEST_ROOT = Path(_TEST_AREA.name)
os.environ['DB_FILENAME'] = str(_TEST_ROOT / 'seed.db')
os.environ['DEMO_MODE'] = 'true'
os.environ['LOAD_OFFICIAL_HOSPITALS'] = 'false'  # Each import test opts in explicitly.
os.environ['SHOW_DEMO_DIRECTORY'] = 'true'  # Explicit isolated classroom fixtures only.
os.environ['COOKIE_SECURE'] = 'false'
os.environ['SECRET_KEY'] = 'isolated-tests-only-secret-never-for-deployment'
os.environ['MPLCONFIGDIR'] = str(_TEST_ROOT / 'matplotlib')

from backend.app.models.database import db
_BASELINE = _TEST_ROOT / 'baseline.db'
with contextlib.closing(sqlite3.connect(db.db_path)) as source, contextlib.closing(sqlite3.connect(_BASELINE)) as dest:
    source.backup(dest)
    dest.commit()


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    target = tmp_path / 'test.db'
    shutil.copyfile(_BASELINE, target)
    monkeypatch.setattr(db, 'db_path', target)
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from backend.main import app
    with TestClient(app) as session:
        yield session


@pytest.fixture
def citizen_client():
    from fastapi.testclient import TestClient
    from backend.main import app
    with TestClient(app) as session:
        response = session.post('/login', data={'username':'patient1','password':'citizen123'}, follow_redirects=False)
        assert response.status_code == 303
        yield session


@pytest.fixture
def admin_client():
    from fastapi.testclient import TestClient
    from backend.main import app
    with TestClient(app) as session:
        response = session.post('/login', data={'username':'admin','password':'admin123'}, follow_redirects=False)
        assert response.status_code == 303
        yield session
