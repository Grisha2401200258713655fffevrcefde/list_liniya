"""Лист & Линия 7.3 — магазин + RBAC + отдельная контент-студия + SQLite.
Прототип для учебного проекта. Для публичной эксплуатации нужен отдельный аудит.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get('SHOP_DB', str(ROOT / 'storage' / 'shop.sqlite3')))
SEED = ROOT / 'seed' / 'site.json'
WEB = ROOT / 'web'
SESSION_AGE = 7 * 24 * 60 * 60
SECURE_COOKIE = os.environ.get('SHOP_SECURE_COOKIE', '0') == '1'
ALLOWED_HOSTS = {x.strip().lower() for x in os.environ.get('SHOP_ALLOWED_HOSTS', '127.0.0.1,localhost').split(',') if x.strip()}
# Configure allowed hosts and HTTPS on the reverse proxy before public deployment.
app = FastAPI(title='Лист & Линия API', docs_url='/api/docs', redoc_url=None, openapi_url='/api/openapi.json')
_attempts = defaultdict(deque)
RELEASE = '7.3'

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    detail = 'Проверьте заполнение полей формы.'
    if request.url.path == '/api/auth/login':
        detail = 'Для входа нужен логин и пароль. Если видите поле Email, обновите страницу (Ctrl+F5).'
    return JSONResponse(status_code=422, content={'detail': detail})


def now() -> int:
    return int(time.time())


@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=20, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    con.execute('PRAGMA busy_timeout=20000')
    try:
        yield con
    finally:
        con.close()


def j(row):
    return dict(row) if row is not None else None


def bad(msg, status=400):
    raise HTTPException(status_code=status, detail=msg)


def rub_to_kopeks(value) -> int:
    try:
        n = Decimal(str(value))
        if not n.is_finite() or n < 0 or n > 1_000_000 or n.as_tuple().exponent < -2:
            bad('Неверная цена')
        return int(n * 100)
    except (InvalidOperation, ValueError, TypeError):
        bad('Неверная цена')


def password_hash(password: str) -> str:
    if len(password) < 10 or len(password) > 128 or len(password.encode('utf-8')) > 512:
        bad('Пароль должен содержать от 10 до 128 символов')
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return 'scrypt$' + salt.hex() + '$' + digest.hex()


def check_password(password: str, stored: str) -> bool:
    try:
        _tag, salt, digest = stored.split('$')
        if _tag != 'scrypt' or len(password.encode()) > 512:
            return False
        check = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(check, bytes.fromhex(digest))
    except (TypeError, ValueError):
        return False


def clean_email(value):
    email = str(value).strip().lower()
    if len(email) > 254 or not re.fullmatch(r'[^\s@]{1,64}@[^\s@]+\.[^\s@]{2,}', email):
        bad('Укажи корректный email')
    return email


def clean_username(value):
    # A real, case-insensitive login. Email is for contact only.
    username = str(value).strip().lower()
    if not re.fullmatch(r'[a-z][a-z0-9_.-]{2,31}', username):
        bad('Логин: 3–32 символа, латиница; первый символ — буква, далее цифры, точка, дефис или _')
    return username


def legacy_username(email, user_id, taken):
    """Deterministically assign unique logins to accounts created before v7.1."""
    base = re.sub(r'[^a-z0-9_.-]+', '-', str(email).split('@')[0].lower()).strip('._-')
    if not base or not base[0].isalpha() or len(base) < 3:
        base = 'user-' + (base or str(user_id))
    base = base[:32]
    result = base
    suffix = 2
    while result.lower() in taken:
        ending = '-' + str(suffix)
        result = base[:32 - len(ending)] + ending
        suffix += 1
    return result


def public_user(u):
    return {'id': u['id'], 'username': u['username'], 'email': u['email'], 'name': u['name'], 'role': u['role']} if u else None


def audit(con, actor, action, object_type, object_id):
    con.execute('INSERT INTO audit_log (actor_id,action,entity,entity_id,created_at) VALUES (?,?,?,?,?)',
                (actor, action, object_type, str(object_id), now()))


def init_db():
    # Before changing a v7.0 database, create a consistent SQLite backup.
    # This also includes uncheckpointed changes in any WAL file.
    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH, timeout=20) as source:
            columns = [col[1] for col in source.execute('PRAGMA table_info(users)')]
            if columns and 'username' not in columns:
                backup = DB_PATH.with_name(DB_PATH.name + '.before_logins_' +
                          datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S') + '.bak')
                with sqlite3.connect(backup) as target:
                    source.backup(target)
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript('''
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
 username TEXT NOT NULL COLLATE NOCASE UNIQUE, email TEXT NOT NULL COLLATE NOCASE UNIQUE,
 password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'customer' CHECK(role IN ('customer','editor','admin')),
 created_at INTEGER NOT NULL, disabled INTEGER NOT NULL DEFAULT 0 CHECK(disabled IN (0,1)));
CREATE TABLE IF NOT EXISTS sessions (
 token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 csrf_hash TEXT NOT NULL, expires_at INTEGER NOT NULL, created_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
CREATE TABLE IF NOT EXISTS categories (
 id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL, emoji TEXT NOT NULL, color TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS products (
 id INTEGER PRIMARY KEY AUTOINCREMENT, sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
 category_id INTEGER NOT NULL REFERENCES categories(id), price_kopeks INTEGER NOT NULL CHECK(price_kopeks>=0),
 old_price_kopeks INTEGER, image TEXT NOT NULL, badge TEXT NOT NULL DEFAULT '', featured INTEGER NOT NULL DEFAULT 0,
 stock INTEGER NOT NULL CHECK(stock>=0), active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)));
CREATE TABLE IF NOT EXISTS articles (
 id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE, title TEXT NOT NULL, excerpt TEXT NOT NULL DEFAULT '',
 body TEXT NOT NULL DEFAULT '', image TEXT NOT NULL DEFAULT 'notebook', published INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS collections (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, subtitle TEXT NOT NULL, emoji TEXT NOT NULL, category TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS orders (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id), person TEXT NOT NULL,
 delivery TEXT NOT NULL, comment TEXT NOT NULL DEFAULT '', total_kopeks INTEGER NOT NULL,
 status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','processing','shipped','cancelled')),
 created_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS orders_user_idx ON orders(user_id,created_at DESC);
CREATE TABLE IF NOT EXISTS order_items (
 id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
 product_id INTEGER NOT NULL REFERENCES products(id), name_snapshot TEXT NOT NULL,
 price_kopeks INTEGER NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0));
CREATE TABLE IF NOT EXISTS order_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
 actor_id INTEGER REFERENCES users(id), status TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS audit_log (
 id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id INTEGER REFERENCES users(id), action TEXT NOT NULL,
 entity TEXT NOT NULL, entity_id TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS favorites (
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
 created_at INTEGER NOT NULL, PRIMARY KEY(user_id, product_id));
CREATE TABLE IF NOT EXISTS addresses (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 label TEXT NOT NULL, recipient TEXT NOT NULL, city TEXT NOT NULL, details TEXT NOT NULL,
 created_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS addresses_user ON addresses(user_id);
''')
        # Upgrade already existing SQLite databases without dropping accounts or orders.
        # v7.0 did not have `username`; existing users receive unique provisional logins.
        columns = {row['name'] for row in c.execute('PRAGMA table_info(users)')}
        if 'username' not in columns:
            c.execute('ALTER TABLE users ADD COLUMN username TEXT')
        old_users = c.execute('SELECT id,email,username FROM users ORDER BY id').fetchall()
        taken = {str(row['username']).lower() for row in old_users if row['username']}
        for old in old_users:
            if old['username']:
                continue
            username = legacy_username(old['email'], old['id'], taken)
            c.execute('UPDATE users SET username=? WHERE id=?',(username, old['id']))
            taken.add(username.lower())
        c.execute('CREATE UNIQUE INDEX IF NOT EXISTS users_login_unique ON users(username COLLATE NOCASE)')
        # Legacy tables cannot be made NOT NULL via ALTER TABLE. Enforce on their writes too.
        c.executescript('''
CREATE TRIGGER IF NOT EXISTS users_login_required_insert BEFORE INSERT ON users
WHEN NEW.username IS NULL OR length(trim(NEW.username)) = 0
BEGIN SELECT RAISE(ABORT, 'username required'); END;
CREATE TRIGGER IF NOT EXISTS users_login_required_update BEFORE UPDATE OF username ON users
WHEN NEW.username IS NULL OR length(trim(NEW.username)) = 0
BEGIN SELECT RAISE(ABORT, 'username required'); END;
''')
        if c.execute('SELECT COUNT(*) FROM categories').fetchone()[0] != 0:
            return
        seed = json.loads(SEED.read_text(encoding='utf-8'))
        c.execute('BEGIN IMMEDIATE')
        try:
            for x in seed['categories']:
                c.execute('INSERT INTO categories VALUES(?,?,?,?,?)', (x['id'], x['slug'], x['name'], x['emoji'], x['color']))
            for x in seed['products']:
                c.execute('''INSERT INTO products(id,sku,name,description,category_id,price_kopeks,old_price_kopeks,image,badge,featured,stock)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                          (x['id'], x['sku'], x['name'], x.get('description',''), x['categoryId'], rub_to_kopeks(x['price']),
                           rub_to_kopeks(x['oldPrice']) if x.get('oldPrice') is not None else None,
                           x['image'], x.get('badge',''), bool(x.get('featured')), x['stock']))
            for x in seed['articles']:
                c.execute('INSERT INTO articles(id,slug,title,excerpt,body,image,published) VALUES(?,?,?,?,?,?,?)',
                          (x['id'], x['slug'], x['title'], x['excerpt'], x['body'], x['image'], int(bool(x.get('published')))))
            for i, x in enumerate(seed['collections']):
                c.execute('INSERT INTO collections VALUES(?,?,?,?,?)', (i + 1, x['title'], x['subtitle'], x['emoji'], x['category']))
            c.execute('INSERT INTO settings VALUES (?,?)', ('hero', json.dumps(seed['hero'], ensure_ascii=False)))
            c.execute('INSERT INTO settings VALUES (?,?)', ('brand', json.dumps(seed['brand'], ensure_ascii=False)))
            c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK')
            raise


def rate_limit(key: str, max_attempts=8, window=300):
    t = time.monotonic()
    dq = _attempts[key]
    while dq and dq[0] < t - window:
        dq.popleft()
    if len(dq) >= max_attempts:
        bad('Слишком много попыток. Повтори позже.', 429)
    dq.append(t)


def client_ip(request: Request):
    # Do not trust X-Forwarded-For outside a configured trusted reverse proxy.
    return request.client.host if request.client else 'unknown'


@app.middleware('http')
async def secure_requests(request: Request, call_next):
    if request.url.path.startswith('/api/'):
        host = (request.headers.get('host') or '').split(':')[0].lower()
        if host not in ALLOWED_HOSTS:
            return Response('Host not allowed', status_code=400)
        if request.method not in ('GET','HEAD','OPTIONS'):
            origin = request.headers.get('origin')
            if origin:
                try:
                    parsed = urlsplit(origin)
                    if parsed.netloc.lower() != request.headers.get('host','').lower() or parsed.scheme != request.url.scheme:
                        return Response('Origin not allowed', status_code=403)
                except ValueError:
                    return Response('Origin not allowed', status_code=403)
            if request.headers.get('content-type','').split(';')[0].strip() != 'application/json':
                return Response('JSON content type required', status_code=415)
    response = await call_next(request)
    if request.url.path.startswith('/api/') or request.url.path in ('/', '/app.js', '/style.css'):
        response.headers['Cache-Control'] = 'no-store, max-age=0'
        response.headers['X-Shop-Version'] = RELEASE
        response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    return response


def active_session(request: Request):
    token = request.cookies.get('ll_session')
    if not token or len(token) > 100:
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    with db() as c:
        row = c.execute('''SELECT u.id,u.name,u.username,u.email,u.role,u.disabled,s.csrf_hash,s.expires_at
          FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?''',(digest,)).fetchone()
    if not row or row['disabled'] or row['expires_at'] < now():
        return None
    return j(row)


def require_user(request: Request):
    u = active_session(request)
    if not u:
        bad('Сначала войди в аккаунт', 401)
    if request.method not in ('GET','HEAD'):
        csrf = request.headers.get('x-csrf-token','')
        if not csrf or not hmac.compare_digest(hashlib.sha256(csrf.encode()).hexdigest(),u['csrf_hash']):
            bad('Не пройдена проверка CSRF',403)
    return u


def require_roles(*roles):
    def _dep(u=Depends(require_user)):
        if u['role'] not in roles:
            bad('Недостаточно прав', 403)
        return u
    return _dep


def create_session(c, u, response: Response):
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    c.execute('INSERT INTO sessions VALUES(?,?,?,?,?)',
              (hashlib.sha256(token.encode()).hexdigest(),u['id'],hashlib.sha256(csrf.encode()).hexdigest(),now()+SESSION_AGE,now()))
    response.set_cookie('ll_session', token, httponly=True, secure=SECURE_COOKIE, samesite='lax', max_age=SESSION_AGE, path='/')
    return {'user': public_user(u), 'csrf': csrf}


class Credentials(BaseModel):
    username: str = Field(min_length=3,max_length=32)
    password: str = Field(min_length=1,max_length=128)


class Registration(Credentials):
    name: str = Field(min_length=2,max_length=70)
    email: str = Field(min_length=5,max_length=254)


class NameUpdate(BaseModel):
    name: str = Field(min_length=2,max_length=70)


class PasswordChange(BaseModel):
    old_password: str = Field(min_length=1,max_length=128)
    new_password: str = Field(min_length=10,max_length=128)


@app.get('/api/health')
def health():
    return {'ok': True, 'version': RELEASE}


@app.get('/api/auth/me')
def me(request: Request):
    u = active_session(request)
    return {'user':public_user(u), 'csrf': None} if not u else {'user':public_user(u), 'csrf':request.cookies.get('ll_csrf','')}


# CSRF value is readable only through same-origin /api/auth/me, never localStorage.
# For authenticated reloads persist just a CSRF nonce in non-HttpOnly SameSite cookie.
# A forged CSRF cookie alone cannot authorize mutations because server checks session-bound hash.
def set_csrf_cookie(response, csrf):
    response.set_cookie('ll_csrf',csrf, httponly=False,secure=SECURE_COOKIE,samesite='lax',max_age=SESSION_AGE,path='/')


@app.post('/api/auth/register', status_code=201)
def register(payload:Registration, response:Response, request: Request):
    rate_limit('reg:'+client_ip(request),5,600)
    email = clean_email(payload.email)
    username = clean_username(payload.username)
    if len(payload.name.strip())<2:
        bad('Имя должно содержать минимум 2 символа')
    ph = password_hash(payload.password)
    with db() as c:
        try:
            c.execute('BEGIN IMMEDIATE')
            c.execute('INSERT INTO users(name,username,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)',
                      (payload.name.strip(),username,email,ph,'customer',now()))
            user = j(c.execute('SELECT * FROM users WHERE username=?',(username,)).fetchone())
            result=create_session(c,user,response)
            c.execute('COMMIT')
        except sqlite3.IntegrityError:
            c.execute('ROLLBACK')
            bad('Этот логин или email уже занят', 409)
    set_csrf_cookie(response,result['csrf'])
    return result


@app.post('/api/auth/login')
def login(payload:Credentials, response:Response, request: Request):
    rate_limit('login-ip:'+client_ip(request),50,300)
    # Login accepts only a username; email is not an authentication identifier.
    username=clean_username(payload.username)
    key='login:'+client_ip(request)+':'+username
    rate_limit(key,8,300)
    with db() as c:
        u=j(c.execute('SELECT * FROM users WHERE username=?',(username,)).fetchone())
        if not u or u['disabled'] or not check_password(payload.password,u['password_hash']):
            bad('Неверный логин или пароль',401)
        c.execute('BEGIN IMMEDIATE')
        result=create_session(c,u,response)
        c.execute('COMMIT')
    _attempts.pop(key,None)
    set_csrf_cookie(response,result['csrf'])
    return result


@app.post('/api/auth/logout')
def logout(request:Request,response:Response,u=Depends(require_user)):
    cookie=request.cookies.get('ll_session','')
    with db() as c:
        c.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(cookie.encode()).hexdigest(),))
    response.delete_cookie('ll_session',path='/')
    response.delete_cookie('ll_csrf',path='/')
    return {'ok':True}


@app.patch('/api/account')
def update_account(payload:NameUpdate,u=Depends(require_user)):
    if len(payload.name.strip())<2:
        bad('Имя должно содержать минимум 2 символа')
    with db() as c:
        c.execute('UPDATE users SET name=? WHERE id=?',(payload.name.strip(),u['id']))
        return public_user(c.execute('SELECT * FROM users WHERE id=?',(u['id'],)).fetchone())


@app.post('/api/account/password')
def change_password(payload:PasswordChange,u=Depends(require_user)):
    with db() as c:
        pw=c.execute('SELECT password_hash FROM users WHERE id=?',(u['id'],)).fetchone()[0]
        if not check_password(payload.old_password,pw):
            bad('Неверный текущий пароль',403)
        newhash=password_hash(payload.new_password)
        c.execute('BEGIN IMMEDIATE')
        c.execute('UPDATE users SET password_hash=? WHERE id=?',(newhash,u['id']))
        c.execute('DELETE FROM sessions WHERE user_id=?',(u['id'],))
        c.execute('COMMIT')
    return {'ok':True,'message':'Пароль изменён; войди заново'}


def public_product(p):
    return {'id':p['id'],'sku':p['sku'],'name':p['name'],'description':p['description'],'categoryId':p['category_id'],
            'price':p['price_kopeks']/100,'oldPrice':p['old_price_kopeks']/100 if p['old_price_kopeks'] is not None else None,
            'image':p['image'],'badge':p['badge'],'featured':bool(p['featured']),'stock':p['stock']}


def public_article(a):
    return {k:a[k] for k in ('id','slug','title','excerpt','body','image')}|{'published':bool(a['published'])}


def site_data(c, include_drafts=False):
    cats=[{'id':x['id'],'slug':x['slug'],'name':x['name'],'emoji':x['emoji'],'color':x['color']}
          for x in c.execute('SELECT * FROM categories ORDER BY id')]
    ps=[public_product(x) for x in c.execute('SELECT * FROM products WHERE active=1 ORDER BY id')]
    arts=[public_article(x) for x in c.execute('SELECT * FROM articles '+('' if include_drafts else 'WHERE published=1 ')+'ORDER BY id DESC')]
    collections=[{k:x[k] for k in ('title','subtitle','emoji','category')} for x in c.execute('SELECT * FROM collections ORDER BY id')]
    return {'version':2,'brand':json.loads(c.execute("SELECT value FROM settings WHERE key='brand'").fetchone()[0]),
            'hero':json.loads(c.execute("SELECT value FROM settings WHERE key='hero'").fetchone()[0]),
            'categories':cats,'products':ps,'articles':arts,'collections':collections}


@app.get('/api/site')
def get_site():
    with db() as c:
        return site_data(c)


@app.get('/api/staff/articles')
def staff_articles(u=Depends(require_roles('admin','editor'))):
    with db() as c:
        return [public_article(x) for x in c.execute('SELECT * FROM articles ORDER BY id DESC')]


class OrderLine(BaseModel):
    id: int = Field(ge=1)
    qty: int = Field(ge=1,le=99)


class OrderCreate(BaseModel):
    items: list[OrderLine] = Field(min_length=1,max_length=50)
    person: str = Field(min_length=2,max_length=70)
    delivery: Literal['Самовывоз (демо)','Курьер (демо)','Пункт выдачи (демо)']
    comment: str = Field(default='',max_length=300)


def order_view(c,order):
    items=[{'id':v['product_id'],'name':v['name_snapshot'],'price':v['price_kopeks']/100,'qty':v['quantity']}
           for v in c.execute('SELECT * FROM order_items WHERE order_id=? ORDER BY id',(order['id'],))]
    return {'id':order['id'],'date':datetime.fromtimestamp(order['created_at'],timezone.utc).strftime('%d.%m.%Y %H:%M UTC'),
            'person':order['person'],'delivery':order['delivery'],'comment':order['comment'],
            'status':order['status'],'total':order['total_kopeks']/100,'items':items,'userId':order['user_id']}


@app.post('/api/orders',status_code=201)
def place_order(payload:OrderCreate,u=Depends(require_user)):
    if len({x.id for x in payload.items})!=len(payload.items):
        bad('Повторяющиеся позиции')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            lines=[]
            total=0
            for x in payload.items:
                p=c.execute('SELECT * FROM products WHERE id=? AND active=1',(x.id,)).fetchone()
                if not p:
                    bad('Один из товаров больше недоступен',409)
                if p['stock']<x.qty:
                    bad('Недостаточно товара на складе: '+p['name'],409)
                total+=p['price_kopeks']*x.qty
                lines.append((p,x.qty))
            result=c.execute('INSERT INTO orders(user_id,person,delivery,comment,total_kopeks,created_at) VALUES(?,?,?,?,?,?)',
                             (u['id'],payload.person.strip(),payload.delivery,payload.comment,total,now()))
            oid=result.lastrowid
            for p,qty in lines:
                updated=c.execute('UPDATE products SET stock=stock-? WHERE id=? AND stock>=?', (qty,p['id'],qty))
                if updated.rowcount!=1:
                    bad('Недостаточно остатка',409)
                c.execute('INSERT INTO order_items(order_id,product_id,name_snapshot,price_kopeks,quantity) VALUES(?,?,?,?,?)',
                          (oid,p['id'],p['name'],p['price_kopeks'],qty))
            c.execute('INSERT INTO order_events(order_id,actor_id,status,created_at) VALUES(?,?,?,?)',(oid,u['id'],'new',now()))
            audit(c,u['id'],'created','order',oid)
            c.execute('COMMIT')
            return {'orderId':oid,'total':total/100}
        except Exception:
            c.execute('ROLLBACK')
            raise


@app.get('/api/account/orders')
def my_orders(u=Depends(require_user)):
    with db() as c:
        return [order_view(c,o) for o in c.execute('SELECT * FROM orders WHERE user_id=? ORDER BY id DESC',(u['id'],)).fetchall()]




# --------- Buyer account, personal data and favorites (server-side storage) ---------
class AddressInput(BaseModel):
    label: str = Field(min_length=2, max_length=45)
    recipient: str = Field(min_length=2, max_length=70)
    city: str = Field(min_length=2, max_length=100)
    details: str = Field(min_length=5, max_length=300)


@app.get('/api/account/addresses')
def list_addresses(u=Depends(require_user)):
    with db() as c:
        return [dict(x) for x in c.execute('SELECT id,label,recipient,city,details FROM addresses WHERE user_id=? ORDER BY id DESC',(u['id'],))]


@app.post('/api/account/addresses', status_code=201)
def add_address(payload: AddressInput,u=Depends(require_user)):
    with db() as c:
        if c.execute('SELECT COUNT(*) FROM addresses WHERE user_id=?',(u['id'],)).fetchone()[0] >= 10:
            bad('Максимум 10 адресов', 409)
        result=c.execute('INSERT INTO addresses(user_id,label,recipient,city,details,created_at) VALUES(?,?,?,?,?,?)',
                         (u['id'],payload.label.strip(),payload.recipient.strip(),payload.city.strip(),payload.details.strip(),now()))
        return {'id':result.lastrowid}


@app.delete('/api/account/addresses/{address_id}')
def remove_address(address_id:int,u=Depends(require_user)):
    with db() as c:
        if c.execute('DELETE FROM addresses WHERE id=? AND user_id=?',(address_id,u['id'])).rowcount==0:
            bad('Адрес не найден',404)
        return {'ok':True}


@app.get('/api/account/favorites')
def my_favorites(u=Depends(require_user)):
    with db() as c:
        return {'ids':[r['product_id'] for r in c.execute('SELECT product_id FROM favorites WHERE user_id=? ORDER BY created_at DESC',(u['id'],))]}


@app.put('/api/account/favorites/{product_id}')
def favorite_add(product_id:int,u=Depends(require_user)):
    with db() as c:
        if not c.execute('SELECT 1 FROM products WHERE id=? AND active=1',(product_id,)).fetchone():
            bad('Товар не найден',404)
        c.execute('INSERT OR IGNORE INTO favorites(user_id,product_id,created_at) VALUES(?,?,?)',(u['id'],product_id,now()))
        return {'ok':True}


@app.delete('/api/account/favorites/{product_id}')
def favorite_remove(product_id:int,u=Depends(require_user)):
    with db() as c:
        c.execute('DELETE FROM favorites WHERE user_id=? AND product_id=?',(u['id'],product_id))
        return {'ok':True}


@app.post('/api/account/orders/{order_id}/cancel')
def cancel_own_order(order_id:int,u=Depends(require_user)):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            order=c.execute('SELECT * FROM orders WHERE id=? AND user_id=?',(order_id,u['id'])).fetchone()
            if not order:
                bad('Заказ не найден',404)
            if order['status'] not in ('new','processing'):
                bad('Этот заказ уже нельзя отменить',409)
            for line in c.execute('SELECT * FROM order_items WHERE order_id=?',(order_id,)).fetchall():
                c.execute('UPDATE products SET stock=stock+? WHERE id=?',(line['quantity'],line['product_id']))
            c.execute('UPDATE orders SET status=? WHERE id=?',('cancelled',order_id))
            c.execute('INSERT INTO order_events(order_id,actor_id,status,created_at) VALUES(?,?,?,?)',(order_id,u['id'],'cancelled',now()))
            audit(c,u['id'],'cancel','order',order_id)
            c.execute('COMMIT')
            return {'ok':True}
        except Exception:
            c.execute('ROLLBACK')
            raise


@app.get('/api/admin/orders')
def admin_orders(u=Depends(require_roles('admin'))):
    with db() as c:
        orders=c.execute('''SELECT o.*,u.email AS buyer FROM orders o JOIN users u ON u.id=o.user_id ORDER BY o.id DESC''').fetchall()
        return [order_view(c,o)|{'buyer':o['buyer']} for o in orders]


class StatusChange(BaseModel):
    status:Literal['new','processing','shipped','cancelled']


@app.patch('/api/admin/orders/{order_id}')
def change_status(order_id:int,payload:StatusChange,u=Depends(require_roles('admin'))):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        try:
            o=c.execute('SELECT * FROM orders WHERE id=?',(order_id,)).fetchone()
            if not o:
                bad('Заказ не найден',404)
            if o['status']=='cancelled' and payload.status!='cancelled':
                bad('Нельзя повторно активировать отменённый заказ',409)
            if o['status']=='shipped' and payload.status=='cancelled':
                bad('Отгруженный заказ нельзя отменять из панели',409)
            if payload.status=='cancelled' and o['status']!='cancelled':
                for line in c.execute('SELECT * FROM order_items WHERE order_id=?',(order_id,)).fetchall():
                    c.execute('UPDATE products SET stock=stock+? WHERE id=?',(line['quantity'],line['product_id']))
            if o['status'] != payload.status:
                c.execute('UPDATE orders SET status=? WHERE id=?',(payload.status,order_id))
                c.execute('INSERT INTO order_events(order_id,actor_id,status,created_at) VALUES(?,?,?,?)',
                          (order_id,u['id'],payload.status,now()))
                audit(c,u['id'],'status','order',order_id)
            c.execute('COMMIT')
            return {'ok':True}
        except Exception:
            c.execute('ROLLBACK')
            raise


class ProductInput(BaseModel):
    sku:str=Field(min_length=2,max_length=30)
    name:str=Field(min_length=2,max_length=130)
    description:str=Field(default='',max_length=800)
    categoryId:int=Field(ge=1)
    price:float=Field(ge=0,le=1000000)
    stock:int=Field(ge=0,le=1000000)
    image:str=Field(default='notebook',max_length=40,pattern=r'^[a-z0-9_-]+$')
    badge:str=Field(default='',max_length=25)
    featured:bool=False


def save_product(c,p,id=None):
    if not c.execute('SELECT 1 FROM categories WHERE id=?',(p.categoryId,)).fetchone():
        bad('Неизвестная категория')
    price=rub_to_kopeks(p.price)
    args=(p.sku.strip(),p.name.strip(),p.description,p.categoryId,price,p.image,p.badge,int(p.featured),p.stock)
    try:
        if id is None:
            cur=c.execute('INSERT INTO products(sku,name,description,category_id,price_kopeks,image,badge,featured,stock) VALUES(?,?,?,?,?,?,?,?,?)',args)
            return cur.lastrowid
        if c.execute('UPDATE products SET sku=?,name=?,description=?,category_id=?,price_kopeks=?,image=?,badge=?,featured=?,stock=? WHERE id=? AND active=1',args+(id,)).rowcount==0:
            bad('Товар не найден',404)
        return id
    except sqlite3.IntegrityError:
        bad('Такой артикул уже существует',409)


@app.post('/api/admin/products',status_code=201)
def add_product(p:ProductInput,u=Depends(require_roles('admin'))):
    with db() as c:
        id=save_product(c,p)
        audit(c,u['id'],'create','product',id)
        return {'id':id}


@app.put('/api/admin/products/{id}')
def edit_product(id:int,p:ProductInput,u=Depends(require_roles('admin'))):
    with db() as c:
        save_product(c,p,id)
        audit(c,u['id'],'update','product',id)
        return {'ok':True}


@app.delete('/api/admin/products/{id}')
def archive_product(id:int,u=Depends(require_roles('admin'))):
    with db() as c:
        if c.execute('UPDATE products SET active=0 WHERE id=? AND active=1',(id,)).rowcount==0:
            bad('Товар не найден',404)
        audit(c,u['id'],'archive','product',id)
        return {'ok':True}


class ArticleInput(BaseModel):
    slug: str = Field(min_length=3,max_length=150,pattern=r'^[a-z0-9-]+$')
    title: str = Field(min_length=2,max_length=120)
    excerpt: str = Field(default='',max_length=200)
    body: str = Field(default='',max_length=12000)
    image: str = Field(default='notebook',max_length=40,pattern=r'^[a-z0-9_-]+$')
    published: bool=False


@app.post('/api/editor/articles',status_code=201)
def add_article(p:ArticleInput,u=Depends(require_roles('admin','editor'))):
    with db() as c:
        try:
            cur=c.execute('INSERT INTO articles(slug,title,excerpt,body,image,published) VALUES(?,?,?,?,?,?)',
                          (p.slug,p.title,p.excerpt,p.body,p.image,int(p.published)))
        except sqlite3.IntegrityError:
            bad('Такой адрес статьи уже занят',409)
        audit(c,u['id'],'create','article',cur.lastrowid)
        return {'id':cur.lastrowid}


@app.put('/api/editor/articles/{id}')
def edit_article(id:int,p:ArticleInput,u=Depends(require_roles('admin','editor'))):
    with db() as c:
        try:
            cur=c.execute('UPDATE articles SET slug=?,title=?,excerpt=?,body=?,image=?,published=? WHERE id=?',
                          (p.slug,p.title,p.excerpt,p.body,p.image,int(p.published),id))
        except sqlite3.IntegrityError:
            bad('Такой адрес статьи уже занят',409)
        if cur.rowcount==0:
            bad('Статья не найдена',404)
        audit(c,u['id'],'update','article',id)
        return {'ok':True}


@app.delete('/api/editor/articles/{id}')
def delete_article(id:int,u=Depends(require_roles('admin','editor'))):
    with db() as c:
        if c.execute('DELETE FROM articles WHERE id=?',(id,)).rowcount==0:
            bad('Статья не найдена',404)
        audit(c,u['id'],'delete','article',id)
        return {'ok':True}


class HeroInput(BaseModel):
    eyebrow:str=Field(min_length=2,max_length=90)
    title:str=Field(min_length=2,max_length=100)
    description:str=Field(min_length=2,max_length=320)
    button:str=Field(min_length=2,max_length=55)


@app.put('/api/editor/hero')
def update_hero(p:HeroInput,u=Depends(require_roles('admin','editor'))):
    with db() as c:
        c.execute("UPDATE settings SET value=? WHERE key='hero'",(p.model_dump_json(),))
        audit(c,u['id'],'update','hero','home')
        return {'ok':True}


class CollectionInput(BaseModel):
    title:str=Field(min_length=2,max_length=80)
    subtitle:str=Field(min_length=2,max_length=100)
    emoji:str=Field(min_length=1,max_length=8)
    category:str=Field(min_length=2,max_length=80)


@app.put('/api/editor/collections/{id}')
def update_collection(id:int,p:CollectionInput,u=Depends(require_roles('admin','editor'))):
    with db() as c:
        if not c.execute('SELECT 1 FROM categories WHERE slug=?',(p.category,)).fetchone():
            bad('Категория не найдена')
        q=c.execute('UPDATE collections SET title=?,subtitle=?,emoji=?,category=? WHERE id=?',
                    (p.title,p.subtitle,p.emoji,p.category,id))
        if q.rowcount==0:
            bad('Подборка не найдена',404)
        audit(c,u['id'],'update','collection',id)
        return {'ok':True}


@app.get('/api/admin/users')
def list_users(u=Depends(require_roles('admin'))):
    with db() as c:
        return [{'id':x['id'],'name':x['name'],'username':x['username'],'email':x['email'],'role':x['role'],'disabled':bool(x['disabled'])}
                for x in c.execute('SELECT * FROM users ORDER BY id DESC')]


class RoleChange(BaseModel):
    role: Literal['customer','editor','admin']


@app.patch('/api/admin/users/{id}/role')
def role_change(id:int,p:RoleChange,u=Depends(require_roles('admin'))):
    if id==u['id'] and p.role!='admin':
        bad('Нельзя снять собственные полномочия',400)
    with db() as c:
        if c.execute('UPDATE users SET role=? WHERE id=?',(p.role,id)).rowcount==0:
            bad('Пользователь не найден',404)
        c.execute('DELETE FROM sessions WHERE user_id=?',(id,))
        audit(c,u['id'],'role_change','user',id)
        return {'ok':True}




# --------- Distinct staff workspaces / least privilege ---------
class ProductContentInput(BaseModel):
    name: str = Field(min_length=2,max_length=130)
    description: str = Field(default='',max_length=800)
    image: str = Field(default='notebook',max_length=40,pattern=r'^[a-z0-9_-]+$')
    badge: str = Field(default='',max_length=25)
    featured: bool = False


@app.put('/api/editor/products/{id}/content')
def editor_product_content(id:int,p:ProductContentInput,u=Depends(require_roles('admin','editor'))):
    # The editor intentionally cannot change price, SKU, stock, status or category.
    with db() as c:
        q=c.execute('UPDATE products SET name=?,description=?,image=?,badge=?,featured=? WHERE id=? AND active=1',
                    (p.name.strip(),p.description.strip(),p.image,p.badge,int(p.featured),id))
        if q.rowcount==0:
            bad('Товар не найден',404)
        audit(c,u['id'],'update_content','product',id)
        return {'ok':True}


class CategoryCreate(BaseModel):
    slug: str = Field(min_length=2,max_length=55,pattern=r'^[a-z0-9-]+$')
    name: str = Field(min_length=2,max_length=65)
    emoji: str = Field(min_length=1,max_length=8)
    color: str = Field(min_length=3,max_length=20,pattern=r'^#[0-9a-fA-F]{3,8}$')


class CategoryEdit(BaseModel):
    name: str = Field(min_length=2,max_length=65)
    emoji: str = Field(min_length=1,max_length=8)
    color: str = Field(min_length=3,max_length=20,pattern=r'^#[0-9a-fA-F]{3,8}$')


@app.post('/api/admin/categories',status_code=201)
def admin_add_category(p:CategoryCreate,u=Depends(require_roles('admin'))):
    with db() as c:
        try:
            result=c.execute('INSERT INTO categories(slug,name,emoji,color) VALUES(?,?,?,?)',
                             (p.slug,p.name.strip(),p.emoji,p.color))
        except sqlite3.IntegrityError:
            bad('Категория с таким адресом уже существует',409)
        audit(c,u['id'],'create','category',result.lastrowid)
        return {'id':result.lastrowid}


@app.put('/api/admin/categories/{id}')
def admin_edit_category(id:int,p:CategoryEdit,u=Depends(require_roles('admin'))):
    with db() as c:
        if c.execute('UPDATE categories SET name=?,emoji=?,color=? WHERE id=?',
                     (p.name.strip(),p.emoji,p.color,id)).rowcount==0:
            bad('Категория не найдена',404)
        audit(c,u['id'],'update','category',id)
        return {'ok':True}


@app.get('/api/admin/audit')
def admin_audit(u=Depends(require_roles('admin'))):
    with db() as c:
        return [dict(x) for x in c.execute("SELECT a.id, COALESCE(u.username,'[удалён]') AS actor, a.action,a.entity,a.entity_id,a.created_at FROM audit_log a LEFT JOIN users u ON u.id=a.actor_id ORDER BY a.id DESC LIMIT 100")]


class StaffCreate(Registration):
    role: Literal['editor','admin']


@app.post('/api/admin/staff',status_code=201)
def admin_create_staff(p:StaffCreate,u=Depends(require_roles('admin'))):
    if len(p.name.strip()) < 2:
        bad('Имя должно содержать минимум 2 символа')
    email=clean_email(p.email)
    username=clean_username(p.username)
    digest=password_hash(p.password)
    with db() as c:
        try:
            cur=c.execute('INSERT INTO users(name,username,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)',
                          (p.name.strip(),username,email,digest,p.role,now()))
        except sqlite3.IntegrityError:
            bad('Логин или email уже занят',409)
        audit(c,u['id'],'create','staff',cur.lastrowid)
        return {'id':cur.lastrowid}


class UserEnabled(BaseModel):
    disabled:bool


@app.patch('/api/admin/users/{id}/disabled')
def admin_disable_user(id:int,p:UserEnabled,u=Depends(require_roles('admin'))):
    if id==u['id']:
        bad('Нельзя заблокировать свой аккаунт',409)
    with db() as c:
        row=c.execute('SELECT id,role,disabled FROM users WHERE id=?',(id,)).fetchone()
        if not row:
            bad('Пользователь не найден',404)
        if row['role']=='admin' and p.disabled:
            if c.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND disabled=0").fetchone()[0]<=1:
                bad('Нельзя заблокировать последнего администратора',409)
        c.execute('UPDATE users SET disabled=? WHERE id=?',(int(p.disabled),id))
        c.execute('DELETE FROM sessions WHERE user_id=?',(id,))
        audit(c,u['id'],'block' if p.disabled else 'unblock','user',id)
        return {'ok':True}


# Static pages served by the SAME origin as the API; no cross-origin cookies or CORS.
app.mount('/assets',StaticFiles(directory=WEB/'assets'),name='assets')


@app.get('/style.css',include_in_schema=False)
def stylesheet(): return FileResponse(WEB/'style.css',media_type='text/css')


@app.get('/app.js',include_in_schema=False)
def javascript(): return FileResponse(WEB/'app.js',media_type='application/javascript')


@app.get('/favicon.svg',include_in_schema=False)
def favicon(): return FileResponse(WEB/'favicon.svg',media_type='image/svg+xml')


@app.get('/',include_in_schema=False)
def index(): return FileResponse(WEB/'index.html')


def setup_staff(role: str):
    import getpass
    init_db()
    print('Создание учётной записи:', 'Администратор' if role=='admin' else 'Контент-менеджер')
    name=input('Имя: ').strip()
    if not 2 <= len(name) <= 70:
        raise SystemExit('Имя должно содержать от 2 до 70 символов')
    username=clean_username(input('Логин (латиница, 3–32 символа): '))
    email=clean_email(input('Email для связи и восстановления: '))
    passwd=getpass.getpass('Пароль (минимум 10 символов): ')
    confirm=getpass.getpass('Повтори пароль: ')
    if passwd!=confirm: raise SystemExit('Пароли не совпадают')
    digest=password_hash(passwd)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        # Never reset another account just because its email was typed here.
        # Admin and editor creation is only possible for an unused login and email.
        if c.execute('SELECT 1 FROM users WHERE username=? OR email=?',(username,email)).fetchone():
            c.execute('ROLLBACK')
            raise SystemExit('Такой логин или email уже занят. Используй change-login для старого аккаунта.')
        c.execute('INSERT INTO users(name,username,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)',
                  (name,username,email,digest,role,now()))
        c.execute('COMMIT')
    print('Аккаунт создан. Входи по логину:', username)


def has_admin():
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND disabled=0").fetchone()[0] > 0


def list_logins():
    init_db()
    with db() as c:
        for row in c.execute('SELECT id, username, name, role FROM users ORDER BY id'):
            print(f"ID {row['id']}: {row['username']} — {row['name']} ({row['role']})")


def change_login_cli():
    # Local operator only; not exposed as a public HTTP endpoint.
    init_db()
    email = clean_email(input('Email существующего аккаунта: '))
    username = clean_username(input('Новый логин: '))
    with db() as c:
        row = c.execute('SELECT id,username FROM users WHERE email=?',(email,)).fetchone()
        if not row:
            raise SystemExit('Учётная запись не найдена')
        try:
            c.execute('BEGIN IMMEDIATE')
            c.execute('UPDATE users SET username=? WHERE id=?',(username,row['id']))
            c.execute('DELETE FROM sessions WHERE user_id=?',(row['id'],))
            c.execute('COMMIT')
        except sqlite3.IntegrityError:
            c.execute('ROLLBACK')
            raise SystemExit('Этот логин уже занят')
    print('Логин обновлён:', username, '— войди заново со своим прежним паролем.')


init_db()
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='create-admin': setup_staff('admin')
    elif len(sys.argv)>1 and sys.argv[1]=='create-editor': setup_staff('editor')
    elif len(sys.argv)>1 and sys.argv[1]=='list-logins': list_logins()
    elif len(sys.argv)>1 and sys.argv[1]=='change-login': change_login_cli()
    elif len(sys.argv)>1 and sys.argv[1]=='has-admin': sys.exit(0 if has_admin() else 1)
    else:
        import uvicorn
        print(f'List & Liniya {RELEASE} | username login | {ROOT}', flush=True)
        uvicorn.run('server:app',host='127.0.0.1',port=int(os.environ.get('SHOP_PORT','8000')))
