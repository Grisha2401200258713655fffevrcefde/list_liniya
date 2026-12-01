"""Isolate even the import-time database initialization from user data."""
import os
import tempfile
from pathlib import Path

_testdir = tempfile.TemporaryDirectory(prefix='list-liniya-tests-')
os.environ['SHOP_DB'] = str(Path(_testdir.name) / 'bootstrap.sqlite3')
