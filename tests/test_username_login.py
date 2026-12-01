"""Username authentication and non-destructive v7.0 SQLite migration."""
import sqlite3
import pytest
from fastapi.testclient import TestClient
from test_api import clients, modify, shop


def test_username_auth_email_is_not_login(clients):
    buyer, _, _ = clients
    r=buyer.post('/api/auth/register',json={
        'name':'Григорий', 'username':'GrIgOrY',
        'email':'grigory@example.org','password':'Testing_123456'})
    assert r.status_code == 201, r.text
    assert r.json()['user']['username'] == 'grigory'
    assert r.json()['user']['email'] == 'grigory@example.org'
    assert modify(buyer, '/api/auth/logout',{}).status_code == 200
    assert buyer.post('/api/auth/login',json={'username':'grigory@example.org',
               'password':'Testing_123456'}).status_code == 400
    r = buyer.post('/api/auth/login',json={'username':'GRIGORY',
               'password':'Testing_123456'})
    assert r.status_code==200
    assert r.json()['user']['username']=='grigory'


def test_unique_login_and_email_validation(clients):
    buyer,other,_=clients
    reg={'name':'Покупатель','username':'grigory','email':'owner@example.org','password':'Testing_123456'}
    assert buyer.post('/api/auth/register',json=reg).status_code==201
    assert other.post('/api/auth/register',json={**reg,'username':'GRIGORY','email':'new@example.org'}).status_code==409
    assert other.post('/api/auth/register',json={**reg,'username':'person2'}).status_code==409
    for candidate in ('a', '1user', 'bad login', 'test@domain.com', 'кириллица'):
        shop._attempts.clear()
        r=other.post('/api/auth/register',json={**reg,'username':candidate,'email':'new@example.org'})
        assert r.status_code in (400,422), (candidate,r.text)


def test_registered_cannot_self_set_admin(clients):
    a,_,_=clients
    r=a.post('/api/auth/register',json={
        'name':'Покупатель','username':'onlybuyer','email':'onlybuyer@example.org',
        'password':'Testing_123456','role':'admin'})
    assert r.status_code==201
    assert r.json()['user']['role']=='customer'
    assert a.get('/api/admin/users').status_code==403


def test_existing_database_migrates_and_retains_passwords_orders(tmp_path,monkeypatch):
    path=tmp_path/'existing.sqlite3'
    # Copy actual v7.0 schema and make old-style accounts in that database.
    with sqlite3.connect(path) as c:
        c.executescript('''
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL, email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'customer',
                created_at INTEGER NOT NULL, disabled INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id),
                person TEXT NOT NULL, delivery TEXT NOT NULL, comment TEXT NOT NULL DEFAULT '',
                total_kopeks INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'new',
                created_at INTEGER NOT NULL);
            CREATE TABLE legacy_data (id INTEGER PRIMARY KEY, note TEXT);
            INSERT INTO legacy_data VALUES (1,'keep this value');
        ''')
        pw=shop.password_hash('OldUserPassword_123')
        c.execute('INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)',
                  ('Старый админ','grigory@example.org',pw,'admin',1))
        c.execute('INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)',
                  ('Другой пользователь','grigory@other.org',pw,'customer',1))
        c.execute('INSERT INTO orders(user_id,person,delivery,total_kopeks,status,created_at) VALUES(?,?,?,?,?,?)',
                  (1,'Покупатель','Самовывоз',12500,'new',1))
    monkeypatch.setattr(shop,'DB_PATH',path)
    shop._attempts.clear()
    shop.init_db()
    with shop.db() as c:
        assert c.execute('SELECT note FROM legacy_data WHERE id=1').fetchone()[0]=='keep this value'
        users=c.execute('SELECT username,email,role,password_hash FROM users ORDER BY id').fetchall()
        assert [u['username'] for u in users]==['grigory','grigory-2']
        assert [u['role'] for u in users]==['admin','customer']
        assert all(shop.check_password('OldUserPassword_123',u['password_hash']) for u in users)
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert c.execute('SELECT user_id,total_kopeks FROM orders').fetchone()['total_kopeks']==12500
    backups=list(tmp_path.glob('existing.sqlite3.before_logins_*.bak'))
    assert len(backups)==1
    with sqlite3.connect(backups[0]) as original:
        assert 'username' not in [row[1] for row in original.execute('PRAGMA table_info(users)')]
    # Second startup leaves database alone and doesn't make a second backup.
    shop.init_db()
    assert len(list(tmp_path.glob('existing.sqlite3.before_logins_*.bak')))==1
    with TestClient(shop.app) as client:
        r=client.post('/api/auth/login',json={'username':'grigory','password':'OldUserPassword_123'})
        assert r.status_code==200, r.text
        assert r.json()['user']['role']=='admin'
        assert client.get('/api/admin/users').status_code==200


def test_staff_created_with_username_and_permissions(clients):
    admin,editor,buyer=clients
    r=admin.post('/api/auth/register',json={'name':'Администратор','username':'chief','email':'chief@shop.test','password':'Testing_123456'})
    assert r.status_code==201
    with shop.db() as c:
        c.execute("UPDATE users SET role='admin' WHERE id=?",(r.json()['user']['id'],))
        c.execute('DELETE FROM sessions')
    assert admin.post('/api/auth/login',json={'username':'chief','password':'Testing_123456'}).status_code==200
    r=modify(admin,'/api/admin/staff',{'name':'Редактор','username':'editor01',
        'email':'editor@shop.test','password':'Testing_654321','role':'editor'})
    assert r.status_code==201, r.text
    assert any(u['username']=='editor01' for u in admin.get('/api/admin/users').json())
    assert editor.post('/api/auth/login',json={'username':'EDITOR01','password':'Testing_654321'}).status_code==200
    assert editor.get('/api/staff/articles').status_code==200
    assert editor.get('/api/admin/users').status_code==403
