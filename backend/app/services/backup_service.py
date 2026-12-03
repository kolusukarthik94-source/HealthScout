"""Consistent full backups and strictly validated, transactional restoration.

Uploaded schema is never executed. Only rows from an identical trusted schema
are copied with bound parameters. Restore revokes every session.
"""
import contextlib
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from backend.app.models.database import db
from backend.config import config

MAX_BACKUP_BYTES=50*1024*1024


def schema(conn):
    return [tuple(r) for r in conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name")]


def tables(conn):
    return [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def full_backup():
    with db.get_connection() as conn, contextlib.closing(sqlite3.connect(':memory:')) as target:
        conn.backup(target)
        target.execute('DELETE FROM sessions')
        target.execute('DELETE FROM recovery_codes')
        target.commit()
        with tempfile.TemporaryDirectory(prefix='healthscout-backup-') as temp:
            snapshot = Path(temp) / 'snapshot.db'
            with contextlib.closing(sqlite3.connect(snapshot)) as stored:
                target.backup(stored)
                stored.commit()
            return snapshot.read_bytes()


def restore_backup(payload,actor_id):
    if not payload.startswith(b'SQLite format 3\x00') or len(payload)>MAX_BACKUP_BYTES:
        raise ValueError('Choose a HealthScout database backup smaller than 50 MB.')
    with tempfile.TemporaryDirectory(prefix='healthscout-restore-') as temp:
        upload=Path(temp)/'backup.db';upload.write_bytes(payload);os.chmod(upload,0o600)
        with contextlib.closing(sqlite3.connect(f'{upload.as_uri()}?mode=ro&immutable=1',uri=True)) as source:
            source.execute('PRAGMA trusted_schema=OFF')
            # Limit work on malformed uploads as well as file size.
            remaining=[2000]
            def budget():
                remaining[0]-=1
                return int(remaining[0]<0)
            source.set_progress_handler(budget,10000)
            try:
                if source.execute('PRAGMA quick_check').fetchone()[0]!='ok':
                    raise ValueError('The backup is damaged.')
                with db.get_connection() as conn:
                    actor=conn.execute("SELECT 1 FROM users WHERE id=? AND role='superadmin' AND is_active=1",(actor_id,)).fetchone()
                    if not actor:
                        raise ValueError('Superadministrator access is required.')
                    if schema(source)!=schema(conn):
                        raise ValueError('This backup uses a different schema. Use a full backup created by this HealthScout version.')
                    if source.execute('PRAGMA foreign_key_check').fetchone():
                        raise ValueError('The backup contains broken record references.')
                    if not source.execute("SELECT 1 FROM users WHERE role='superadmin' AND is_active=1").fetchone():
                        raise ValueError('The backup must contain an active superadministrator.')
                    backup_dir=db.db_path.parent/'backups';backup_dir.mkdir(mode=0o700,exist_ok=True)
                    safety=backup_dir/('before-restore-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.db')
                    fd=os.open(safety,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
                    with contextlib.closing(sqlite3.connect(safety)) as target:
                        conn.backup(target)
                        target.commit()
                    conn.execute('BEGIN IMMEDIATE')
                    conn.execute('PRAGMA defer_foreign_keys=ON')
                    names=tables(conn)
                    for name in names:
                        conn.execute(f'DELETE FROM "{name}"')
                    # Prevent cascades from removing restored child records: all
                    # deletes happen before any insert, and FKs defer until commit.
                    for name in names:
                        if name in {'sessions','recovery_codes'}:
                            continue
                        columns=[r[1] for r in conn.execute(f'PRAGMA table_info("{name}")')]
                        marks=','.join('?' for _ in columns)
                        # Every name/column comes from the trusted local schema.
                        column_sql=','.join(f'"{column}"' for column in columns)
                        cursor=source.execute(f'SELECT {column_sql} FROM "{name}"')
                        while batch:=cursor.fetchmany(500):
                            conn.executemany(f'INSERT INTO "{name}" ({column_sql}) VALUES ({marks})',batch)
                    if conn.execute('PRAGMA foreign_key_check').fetchone():
                        raise ValueError('Backup references failed validation; existing data was preserved.')
                    return safety.name
            except sqlite3.Error as exc:
                raise ValueError('The backup could not be validated. Existing data was preserved.') from exc
