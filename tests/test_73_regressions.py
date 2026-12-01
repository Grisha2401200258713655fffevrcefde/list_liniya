import socket
import subprocess
import sys
import os
from pathlib import Path
from test_api import clients, shop, register, make_admin, modify


def test_blank_staff_name(clients):
    a, _, _ = clients
    root = register(a, 'chief@example.org')['user']; make_admin(root['id'])
    assert a.post('/api/auth/login',json={'username':root['username'],'password':'Testing_123456'}).status_code == 200
    r=modify(a,'/api/admin/staff',{'name':'  ','username':'blankname','email':'blank@example.org','password':'Testing_123456','role':'editor'})
    assert r.status_code == 400


def test_offline_css(clients):
    a, _, _ = clients
    assert '@import' not in a.get('/style.css').text
    assert 'maximumFractionDigits:2' in a.get('/app.js').text


def test_launcher_refuses_busy_port(tmp_path):
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0)); listener.listen(1)
        port=listener.getsockname()[1]
        env={**os.environ,'SHOP_PORT':str(port),'SHOP_DB':str(tmp_path/'must_not_create.sqlite3')}
        p=subprocess.run([sys.executable,'launch_local.py','--no-browser'],cwd=Path(__file__).resolve().parents[1],env=env,capture_output=True,text=True,timeout=10)
        assert p.returncode==1 and 'already in use' in p.stdout
        assert not (tmp_path/'must_not_create.sqlite3').exists()
