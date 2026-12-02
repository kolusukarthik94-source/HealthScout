"""Production mode must not inherit demo accounts, data or broken empty dashboards."""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from backend.app.models.database import db

ROOT=Path(__file__).resolve().parents[1]


def run_python(source, db_path, **settings):
    env=os.environ | {'DB_FILENAME':str(db_path), 'DEMO_MODE':'false',
        'SECRET_KEY':'fresh-production-mode-test-secret-with-unique-purpose',
        'COOKIE_SECURE':'true'} | settings
    return subprocess.run([sys.executable,'-c',source],cwd=ROOT,env=env,
        capture_output=True,text=True,timeout=45)


def test_production_requires_a_secret(tmp_path):
    result=run_python('from backend.config import config',tmp_path/'empty.db',SECRET_KEY='')
    assert result.returncode!=0
    assert 'unique SECRET_KEY' in result.stderr


def test_production_rejects_existing_demo_database(tmp_path):
    target=tmp_path/'demo.db'
    shutil.copyfile(db.db_path,target)
    result=run_python('from backend.app.models.database import db',target)
    assert result.returncode!=0
    assert 'contains demo records' in result.stderr


def test_production_rejects_legacy_demo_credentials_without_source_marker(tmp_path):
    with db.get_connection() as connection:
        connection.execute("UPDATE bed_status SET data_source='unknown'")
    target=tmp_path/'legacy-demo.db'
    shutil.copyfile(db.db_path,target)
    result=run_python('from backend.app.models.database import db',target)
    assert result.returncode!=0
    assert 'Known demo credentials' in result.stderr


def test_clean_production_pages_and_exports_work_without_seed_data(tmp_path):
    result=run_python('''
from fastapi.testclient import TestClient
from backend.main import app
from backend.app.models.database import db
assert db.get_user_by_username('admin') is None
assert db.get_all_hospitals() == []
with TestClient(app, base_url='https://testserver') as client:
    for route in ('/', '/routine', '/emergency', '/analytics', '/api/v1/analytics/kpis',
                  '/api/v1/analytics/districts', '/api/v1/export/pdf', '/api/v1/export/excel'):
        response=client.get(route)
        assert response.status_code==200, (route,response.status_code)
    assert 'admin123' not in client.get('/login').text
''',tmp_path/'production.db')
    assert result.returncode==0, result.stderr
