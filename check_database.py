import os
import sqlite3
from pathlib import Path
p = Path(os.environ.get('SHOP_DB', str(Path(__file__).resolve().parent / 'storage' / 'shop.sqlite3')))
if not p.is_file():
    raise SystemExit('Working database not found. Run INSTALL_AND_RUN.bat first.')
with sqlite3.connect(p.resolve().as_uri() + '?mode=ro', uri=True) as c:
    integrity = c.execute('PRAGMA integrity_check').fetchall()
    foreign = c.execute('PRAGMA foreign_key_check').fetchall()
print('Integrity:', integrity, 'Foreign keys:', foreign)
if integrity != [('ok',)] or foreign:
    raise SystemExit(1)
