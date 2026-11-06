"""Exercise the application with the files selected by the Dockerfile."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys


def test_docker_payload_starts_and_supports_local_demo_scraping(tmp_path):
    root = Path(__file__).resolve().parents[1]
    image = tmp_path / 'image'
    image.mkdir()
    for line in (root / 'Dockerfile').read_text().splitlines():
        fields = shlex.split(line)
        if not fields or fields[0] != 'COPY':
            continue
        source, destination = fields[1:]
        source = root / source
        target = image / destination
        if source.is_dir():
            shutil.copytree(source, target, ignore=shutil.ignore_patterns('__pycache__', '._*'))
        else:
            if destination.endswith('/'):
                target /= source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    env = dict(os.environ, DB_FILENAME=str(tmp_path / 'runtime.db'),
               DEMO_MODE='true', LOAD_OFFICIAL_HOSPITALS='true')
    env.pop('PYTHONPATH', None)
    result = subprocess.run([sys.executable, '-c', '''
from fastapi.testclient import TestClient
from backend.main import app
from backend.app.models.database import db
from backend.app.services.india_discovery import india_discovery
from backend.app.services.scraper import scraper_service
with TestClient(app) as client:
    assert client.get('/health').status_code == 200
    assert any(h.code.startswith('OFF-') for h in db.get_all_hospitals())
    assert int(india_discovery.catalog_info()['hospital_count']) > 0
    results = scraper_service.run_concurrent_scraping()
    assert len(results) == 3 and all(r['status'] == 'SUCCESS' for r in results), results
'''], cwd=image, env=env, capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stderr
