from test_api import clients, shop

def test_current_login_assets(clients):
    c=clients[0]
    html=c.get('/')
    assert html.status_code==200
    assert './app.js?v=7.3' in html.text
    js=c.get('/app.js?v=7.3')
    assert js.status_code==200
    assert 'name="username"' in js.text
    assert 'Войдите по логину и паролю' in js.text
    assert 'Войдите по email и паролю' not in js.text
    for r in [html,js,c.get('/style.css?v=7.3')]:
        assert 'no-store' in r.headers['cache-control']
        assert r.headers['x-shop-version']=='7.3'
    assert c.get('/api/health').json()['version']=='7.3'

def test_old_payload_clear_error_without_secret(clients):
    c=clients[0]
    r=c.post('/api/auth/login',json={'email':'demo@example.org','password':'DoNotEcho_987654'})
    assert r.status_code==422
    assert 'логин' in r.json()['detail']
    assert 'DoNotEcho_987654' not in r.text
