import sqlite3
from contextlib import closing
from pathlib import Path
from datetime import datetime

DB = Path.home()/'.daemonguard'/'history_v2.db'

def init_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB)) as c, c:
        c.execute('CREATE TABLE IF NOT EXISTS metrics (id INTEGER PRIMARY KEY, timestamp TEXT, cpu REAL, ram REAL, processes INTEGER, candidates INTEGER)')

def log(metrics, rows, threshold):
    with closing(sqlite3.connect(DB)) as c, c:
        c.execute('INSERT INTO metrics(timestamp,cpu,ram,processes,candidates) VALUES(?,?,?,?,?)',(datetime.now().isoformat(timespec='seconds'),metrics['cpu'],metrics['ram'],len(rows),sum(r['score'] is not None and r['score']>=threshold and not r['protected'] for r in rows)))
        c.execute('DELETE FROM metrics WHERE id NOT IN (SELECT id FROM metrics ORDER BY id DESC LIMIT 10000)')

def history(limit=120):
    with closing(sqlite3.connect(DB)) as c, c:
        return list(reversed(c.execute('SELECT timestamp,cpu,ram,processes,candidates FROM metrics ORDER BY id DESC LIMIT ?', (limit,)).fetchall()))
