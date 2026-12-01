"""Make SQLite-consistent backup without copying a live WAL file."""
from datetime import datetime
from pathlib import Path
import sqlite3
from server import DB_PATH

if not DB_PATH.exists():
    raise SystemExit('Database does not exist')
out=Path(__file__).resolve().parent/'backups'
out.mkdir(exist_ok=True)
name=out/('list-liniya-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3')
with sqlite3.connect(DB_PATH) as src,sqlite3.connect(name) as target:
    src.backup(target)
print('Backup:',name)
