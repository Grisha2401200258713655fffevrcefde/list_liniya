from test_api import clients, register, modify, make_admin, make_editor, shop


def setup_roles(clients):
    admin,editor,buyer = clients
    root=register(admin,'chief-v7@example.org')['user'];make_admin(root['id'])
    assert admin.post('/api/auth/login',json={'username':root['username'],'password':'Testing_123456'}).status_code==200
    ed=register(editor,'author-v7@example.org')['user'];make_editor(ed['id'])
    assert editor.post('/api/auth/login',json={'username':ed['username'],'password':'Testing_123456'}).status_code==200
    register(buyer,'buyer-v7@example.org')
    return admin,editor,buyer,root,ed


def test_editor_can_update_public_product_content_but_cannot_change_price_stock(clients):
    admin,ed,buyer,_,_=setup_roles(clients)
    p=buyer.get('/api/site').json()['products'][0]
    data={'name':'Новое название — редактор', 'description':'Новое описание для посетителей','image':'pens','badge':'Новинка','featured':True}
    assert modify(ed,f'/api/editor/products/{p["id"]}/content',data,'put').status_code==200
    changed=buyer.get('/api/site').json()['products'][0]
    assert changed['name']==data['name']
    assert changed['description']==data['description']
    assert changed['image']==data['image']
    assert changed['price']==p['price'] and changed['stock']==p['stock']
    assert modify(ed,f'/api/admin/products/{p["id"]}',{'price':0},'put').status_code==403
    assert modify(buyer,f'/api/editor/products/{p["id"]}/content',data,'put').status_code==403
    assert ed.get('/api/admin/orders').status_code==403
    assert any(x['action']=='update_content' for x in admin.get('/api/admin/audit').json())


def test_admin_create_editor_account_login_and_revocation(clients):
    admin,ed,buyer,_,_=setup_roles(clients)
    data={'name':'Сотрудник данных', 'username':'worker7','email':'worker@example.org','password':'QualityPassword_123','role':'editor'}
    assert modify(buyer,'/api/admin/staff',data).status_code==403
    r=modify(admin,'/api/admin/staff',data)
    assert r.status_code==201,r.text
    worker_id=r.json()['id']
    from fastapi.testclient import TestClient
    with TestClient(shop.app) as worker:
        x=worker.post('/api/auth/login',json={'username':data['username'],'password':data['password']})
        assert x.status_code==200 and x.json()['user']['role']=='editor'
        assert worker.get('/api/staff/articles').status_code==200
        assert worker.get('/api/admin/users').status_code==403
        blocked=modify(admin,f'/api/admin/users/{worker_id}/disabled',{'disabled':True},'patch')
        assert blocked.status_code==200
        assert worker.get('/api/auth/me').json()['user'] is None
        assert worker.post('/api/auth/login',json={'username':data['username'],'password':data['password']}).status_code==401
        assert modify(admin,f'/api/admin/users/{worker_id}/disabled',{'disabled':False},'patch').status_code==200
        assert worker.post('/api/auth/login',json={'username':data['username'],'password':data['password']}).status_code==200


def test_admin_category_create_edit_and_editor_access_denied(clients):
    admin,ed,buyer,_,_=setup_roles(clients)
    p={'name':'Подарочная упаковка','slug':'gift-wrap','emoji':'🎁','color':'#eefaf5'}
    assert modify(ed,'/api/admin/categories',p).status_code==403
    r=modify(admin,'/api/admin/categories',p)
    assert r.status_code==201,r.text
    cid=r.json()['id']
    assert any(x['slug']=='gift-wrap' for x in buyer.get('/api/site').json()['categories'])
    assert modify(admin,f'/api/admin/categories/{cid}',{'name':'Подарки','emoji':'🎁','color':'#efefff'},'put').status_code==200
    assert any(x['name']=='Подарки' for x in buyer.get('/api/site').json()['categories'])
    assert modify(admin,'/api/admin/categories',p).status_code==409


def test_address_access_isolation_and_delete(clients):
    admin,ed,buyer,_,_=setup_roles(clients)
    address={'label':'Учебный дом','recipient':'Пример Покупателя','city':'Тестоград','details':'Тестовая улица дом 1'}
    resp=modify(buyer,'/api/account/addresses',address)
    assert resp.status_code==201,resp.text
    aid=resp.json()['id']
    assert len(buyer.get('/api/account/addresses').json())==1
    assert ed.get('/api/account/addresses').json()==[]
    assert modify(ed,f'/api/account/addresses/{aid}',{},'delete').status_code==404
    assert modify(buyer,f'/api/account/addresses/{aid}',{},'delete').status_code==200
    assert buyer.get('/api/account/addresses').json()==[]


def test_server_favorites_are_user_specific(clients):
    admin,ed,buyer,_,_=setup_roles(clients)
    pid=buyer.get('/api/site').json()['products'][0]['id']
    assert modify(buyer,f'/api/account/favorites/{pid}',{},'put').status_code==200
    assert buyer.get('/api/account/favorites').json()=={'ids':[pid]}
    assert ed.get('/api/account/favorites').json()=={'ids':[]}
    assert modify(buyer,f'/api/account/favorites/{pid}',{},'delete').status_code==200
    assert buyer.get('/api/account/favorites').json()=={'ids':[]}


def test_buyer_can_cancel_own_order_with_stock_return_once(clients):
    admin,ed,buyer,_,_=setup_roles(clients)
    p=buyer.get('/api/site').json()['products'][0]
    r=modify(buyer,'/api/orders',{'items':[{'id':p['id'],'qty':2}],'person':'Тестовый покупатель','delivery':'Самовывоз (демо)'})
    assert r.status_code==201
    oid=r.json()['orderId']
    assert modify(ed,f'/api/account/orders/{oid}/cancel',{}).status_code==404
    assert modify(buyer,f'/api/account/orders/{oid}/cancel',{}).status_code==200
    assert buyer.get('/api/site').json()['products'][0]['stock']==p['stock']
    assert modify(buyer,f'/api/account/orders/{oid}/cancel',{}).status_code==409
    assert buyer.get('/api/site').json()['products'][0]['stock']==p['stock']
    assert admin.get('/api/admin/orders').json()[0]['status']=='cancelled'


def test_admin_self_lockout_guard_and_audit_private(clients):
    admin,ed,buyer,root,_=setup_roles(clients)
    assert modify(admin,f'/api/admin/users/{root["id"]}/disabled',{'disabled':True},'patch').status_code==409
    assert buyer.get('/api/admin/audit').status_code==403
    assert ed.get('/api/admin/audit').status_code==403


def test_repeated_initialization_keeps_data(clients):
    admin,ed,buyer,_,_=setup_roles(clients)
    added=modify(buyer,'/api/account/addresses',{'label':'Офис','recipient':'Пользователь','city':'Город','details':'Учебная улица 10'})
    assert added.status_code==201
    shop.init_db()
    assert len(buyer.get('/api/account/addresses').json())==1
    with shop.db() as c:
        assert c.execute('PRAGMA foreign_key_check').fetchall()==[]
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
