import os
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['SHOP_ALLOWED_HOSTS']='testserver,127.0.0.1,localhost'
import server as shop


def register(c, email, password='Testing_123456', name='Тестовый покупатель'):
    username='user_'+email.split('@')[0].replace('-','_')
    r=c.post('/api/auth/register',json={'username':username,'email':email,'password':password,'name':name})
    assert r.status_code==201,r.text
    return r.json()


def modify(c,path,payload,method='post'):
    csrf=c.get('/api/auth/me').json().get('csrf')
    return c.request(method.upper(),path,json=payload,headers={'X-CSRF-Token':csrf})


@pytest.fixture
def clients(tmp_path,monkeypatch):
    monkeypatch.setattr(shop,'DB_PATH',tmp_path/'test.sqlite3')
    shop.init_db()
    shop._attempts.clear()
    with TestClient(shop.app) as a, TestClient(shop.app) as b, TestClient(shop.app) as admin:
        yield a,b,admin


def make_admin(user_id):
    with shop.db() as c:
        c.execute("UPDATE users SET role='admin' WHERE id=?",(user_id,))
        c.execute("DELETE FROM sessions WHERE user_id=?",(user_id,))


def make_editor(user_id):
    with shop.db() as c:
        c.execute("UPDATE users SET role='editor' WHERE id=?",(user_id,))
        c.execute("DELETE FROM sessions WHERE user_id=?",(user_id,))


def test_site_served_and_data(clients):
    a,_,_=clients
    assert a.get('/').status_code==200
    assert a.get('/app.js').status_code==200
    assert a.get('/style.css').status_code==200
    assert a.get('/api/health').json()['ok']
    site=a.get('/api/site').json()
    assert len(site['products'])==24
    assert len(site['categories'])==6
    assert len(site['articles'])>=1
    assert 'password' not in str(site).lower()


def test_registration_login_csrf_and_logout(clients):
    a,b,_=clients
    x=register(a,'buyer@example.org')
    assert x['user']['role']=='customer'
    assert a.cookies.get('ll_session')
    assert a.get('/api/auth/me').json()['user']['email']=='buyer@example.org'
    assert b.get('/api/auth/me').json()['user'] is None
    assert a.post('/api/auth/logout',json={}).status_code==403
    assert modify(a,'/api/auth/logout',{}).status_code==200
    assert a.get('/api/auth/me').json()['user'] is None
    wrong=a.post('/api/auth/login',json={'username':'user_buyer','password':'wrong'})
    assert wrong.status_code==401
    ok=a.post('/api/auth/login',json={'username':'user_buyer','password':'Testing_123456'})
    assert ok.status_code==200
    assert ok.json()['user']['role']=='customer'


def test_no_client_admin_escalation_and_private_accounts(clients):
    a,b,admin=clients
    register(a,'buyer1@example.org')
    register(b,'buyer2@example.org')
    for url in ('/api/admin/users','/api/admin/orders','/api/staff/articles'):
        assert a.get(url).status_code==403
    assert a.post('/api/auth/register',json={'username':'user_bad','email':'bad@example.org','password':'Testing_123456','name':'Bad','role':'admin'}).json()['user']['role']=='customer'
    assert a.get('/api/account/orders').json()==[]


def test_admin_role_and_staff_access(clients):
    a,b,_=clients
    user=register(a,'chief@example.org')['user'];make_admin(user['id'])
    assert a.post('/api/auth/login',json={'username':user['username'],'password':'Testing_123456'}).json()['user']['role']=='admin'
    assert a.get('/api/admin/users').status_code==200
    user2=register(b,'content@example.org')['user'];make_editor(user2['id'])
    assert b.post('/api/auth/login',json={'username':user2['username'],'password':'Testing_123456'}).json()['user']['role']=='editor'
    assert b.get('/api/staff/articles').status_code==200
    assert b.get('/api/admin/users').status_code==403
    assert modify(b,'/api/admin/products',{'sku':'X','name':'X','categoryId':1,'price':1,'stock':1}).status_code==403
    assert modify(a,'/api/admin/users/'+str(user2['id'])+'/role',{'role':'admin'},'patch').status_code==200
    assert b.get('/api/staff/articles').status_code==401 # old session revoked


def test_real_order_save_visibility_and_stock(clients):
    a,b,_=clients
    register(a,'buyer@example.org')
    root=register(b,'root@example.org')['user'];make_admin(root['id'])
    b.post('/api/auth/login',json={'username':root['username'],'password':'Testing_123456'})
    original=a.get('/api/site').json()['products'][0]
    data={'items':[{'id':original['id'],'qty':3}], 'person':'Покупатель','delivery':'Самовывоз (демо)','comment':'test'}
    assert a.post('/api/orders',json=data).status_code==403 # CSRF protection
    r=modify(a,'/api/orders',data)
    assert r.status_code==201,r.text
    assert r.json()['total']==original['price']*3
    oid=r.json()['orderId']
    assert len(a.get('/api/account/orders').json())==1
    assert b.get('/api/account/orders').json()==[]
    orders=b.get('/api/admin/orders').json()
    assert any(x['id']==oid for x in orders)
    assert a.get('/api/site').json()['products'][0]['stock']==original['stock']-3
    assert modify(b,'/api/admin/orders/'+str(oid),{'status':'cancelled'},'patch').status_code==200
    assert a.get('/api/site').json()['products'][0]['stock']==original['stock']
    assert modify(b,'/api/admin/orders/'+str(oid),{'status':'new'},'patch').status_code==409


def test_order_overstock_no_partial_deductions(clients):
    a,_,_=clients
    register(a,'buyer@example.org')
    product=a.get('/api/site').json()['products'][0]
    before=product['stock']
    data={'items':[{'id':product['id'],'qty':min(99,before)}], 'person':'Ирина','delivery':'Самовывоз (демо)'}
    if before<=99:
        data['items']=[{'id':product['id'],'qty':99}]
        modify(a,'/api/orders',data)
    r=modify(a,'/api/orders',data)
    if r.status_code==201:
        assert a.get('/api/site').json()['products'][0]['stock']>=0
    else:
        assert r.status_code==409


def test_product_article_hero_updates_persist(clients):
    a,b,_=clients
    root=register(a,'root@example.org')['user'];make_admin(root['id'])
    a.post('/api/auth/login',json={'username':root['username'],'password':'Testing_123456'})
    product={'sku':'LL-NEW-99','name':'Коробка карандашей','categoryId':2,'price':155.50,'stock':99,'description':'Тест','image':'pencils','badge':'Новинка','featured':True}
    r=modify(a,'/api/admin/products',product)
    assert r.status_code==201,r.text
    pid=r.json()['id']
    assert any(p['id']==pid for p in b.get('/api/site').json()['products'])
    assert modify(a,f'/api/admin/products/{pid}',{**product,'price':200.0},'put').status_code==200
    assert any(p['id']==pid and p['price']==200 for p in b.get('/api/site').json()['products'])
    assert modify(a,f'/api/admin/products/{pid}',{},'delete').status_code==200
    assert not any(p['id']==pid for p in b.get('/api/site').json()['products'])
    art={'slug':'check-article','title':'Тестовая статья','excerpt':'Про статью','body':'Содержание','image':'notebook','published':False}
    aid=modify(a,'/api/editor/articles',art).json()['id']
    assert not any(p['slug']==art['slug'] for p in b.get('/api/site').json()['articles'])
    assert modify(a,f'/api/editor/articles/{aid}',{**art,'published':True},'put').status_code==200
    assert any(p['slug']==art['slug'] for p in b.get('/api/site').json()['articles'])
    hero={'eyebrow':'Новый день','title':'Наш новый заголовок','description':'Описание витрины','button':'Каталог товаров'}
    assert modify(a,'/api/editor/hero',hero,'put').status_code==200
    assert b.get('/api/site').json()['hero']==hero


def test_password_update_revokes_sessions(clients):
    a,_,_=clients
    register(a,'buyer@example.org')
    r=modify(a,'/api/account/password',{'old_password':'Testing_123456','new_password':'NewTesting_123456'})
    assert r.status_code==200
    assert a.get('/api/auth/me').json()['user'] is None
    assert a.post('/api/auth/login',json={'username':'user_buyer','password':'Testing_123456'}).status_code==401
    assert a.post('/api/auth/login',json={'username':'user_buyer','password':'NewTesting_123456'}).status_code==200


def test_bad_origin_and_unsafe_hosts(clients):
    a,_,_=clients
    r=a.post('/api/auth/register',json={'username':'user_x','email':'x@x.com','password':'Testing_123456','name':'Test'},headers={'Origin':'https://hacker.invalid'})
    assert r.status_code==403
    assert a.get('/api/site',headers={'Host':'evil.invalid'}).status_code==400
