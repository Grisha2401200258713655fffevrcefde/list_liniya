"""Chromium UI smoke test; browser network is blocked in sandbox.
Inject the real web JS and send API requests to FastAPI TestClient in memory.
No fake API responses: all mutations are executed against temporary SQLite.
"""
import os,sys,json,tempfile,base64
from pathlib import Path
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ['SHOP_ALLOWED_HOSTS']='testserver,localhost,127.0.0.1'
os.environ['SHOP_DB']=str(Path(tempfile.mkdtemp())/'ui_test.sqlite3')
import server as shop
with shop.db() as c:
    c.execute('INSERT INTO users(name,username,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)',
              ('Глава магазина','shopadmin','admin@uitest.local',shop.password_hash('GoodStaffPassword_123'),'admin',shop.now()))
client=TestClient(shop.app)

def bridge(path, method='GET', body=None, headers=None):
    kwargs={'headers':headers or {}}
    if body is not None and body!='':
        kwargs['content']=body.encode('utf-8')
        kwargs['headers'].setdefault('Content-Type','application/json')
    resp=client.request(method,'/api/'+path,**kwargs)
    try: result=resp.json()
    except ValueError: result={'detail':resp.text}
    return {'status':resp.status_code,'body':result}

js=(ROOT/'web/app.js').read_text('utf8')
# In the test-only browser adapter, inline product icons because about:blank
# cannot fetch assets; the shipped project still uses real relative SVG paths.
icons={x.stem:'data:image/svg+xml;base64,'+base64.b64encode(x.read_bytes()).decode() for x in (ROOT/'web/assets/products').glob('*.svg')}
prefix='const TEST_ICONS = '+json.dumps(icons,ensure_ascii=False)+';\n'
js=js.replace("const img=(name)=>'./assets/products/'+(images.includes(name)?name:'notebook')+'.svg';",
              "const img=(name)=>TEST_ICONS[images.includes(name)?name:'notebook'];")
js=prefix+js
css=(ROOT/'web/style.css').read_text('utf8')
errors=[]
with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=True,executable_path=os.environ.get('CHROMIUM_EXECUTABLE') or None,args=['--no-sandbox','--disable-dev-shm-usage'],timeout=7000)
  page=browser.new_page(viewport={'width':1366,'height':900},locale='ru-RU')
  page.set_default_timeout(5000)
  page.on('pageerror',lambda e: errors.append(str(e)))
  page.expose_function('qa_backend',bridge)
  page.set_content('<html lang="ru"><head><meta charset="UTF-8"><style>'+css+'</style></head><body><div id="app"></div></body></html>',wait_until='domcontentloaded')
  page.evaluate('''window.fetch=async (path,opts={})=>{
    const r=await window.qa_backend(String(path).replace(/^\\/api\\//,''),opts.method||'GET',opts.body??null,opts.headers||{});
    return new Response(JSON.stringify(r.body),{status:r.status,headers:{'Content-Type':'application/json'}})
  }''')
  page.evaluate(js)
  page.wait_for_selector('header.site-head',timeout=12000)
  assert 'лист.линия' in page.locator('header').inner_text().lower()
  print('HOME OK',flush=True)
  (ROOT/'screenshots').mkdir(exist_ok=True)
  page.locator('a.head-action[href="#/login"]').click()
  page.locator('form[data-form="login"]').wait_for()
  assert page.locator('form[data-form="login"] input[name="email"]').count()==0
  assert page.locator('form[data-form="login"] input[name="username"]').count()==1
  page.locator('a[href="#/register"]').last.click()
  page.locator('form[data-form="register"] input[name="name"]').fill('Покупатель Тест')
  page.locator('form[data-form="register"] input[name="username"]').fill('browserbuyer')
  page.locator('form[data-form="register"] input[name="email"]').fill('browserbuyer@example.org')
  page.locator('form[data-form="register"] input[name="password"]').fill('SamplePass_123456')
  page.locator('form[data-form="register"] input[name="confirm"]').fill('SamplePass_123456')
  page.locator('form[data-form="register"] button[type="submit"]').click()
  page.wait_for_selector('form[data-form="profile"]',timeout=15000)
  assert page.locator('form[data-form="profile"] input[name="name"]').input_value()=='Покупатель Тест'
  page.locator('form[data-form="address"] input[name="label"]').fill('Учебный дом')
  page.locator('form[data-form="address"] input[name="recipient"]').fill('Покупатель Тест')
  page.locator('form[data-form="address"] input[name="city"]').fill('Город')
  page.locator('form[data-form="address"] input[name="details"]').fill('Пример улицы 123')
  page.locator('form[data-form="address"] button[type="submit"]').click()
  page.wait_for_selector('.address-item',timeout=10000)
  page.evaluate("location.hash='/catalog'")
  page.locator('[data-action="add"]').first.click()
  page.evaluate("location.hash='/checkout'")
  page.locator('form[data-form="checkout"] button[type="submit"]').click()
  page.locator('.order-item').wait_for()
  print('REGISTRATION, PROFILE, ADDRESS, ORDER OK',flush=True)
  page.evaluate("location.hash='/admin'")
  page.get_by_text('Доступ ограничен',exact=True).wait_for()
  page.evaluate("location.hash='/profile'")
  page.locator('[data-action="logout"]').click()
  page.wait_for_selector('a.head-action[href="#/login"]')
  page.locator('a.head-action[href="#/login"]').click()
  page.locator('form[data-form="login"] input[name="username"]').fill('shopadmin')
  page.locator('form[data-form="login"] input[name="password"]').fill('GoodStaffPassword_123')
  page.locator('form[data-form="login"] button[type="submit"]').click()
  page.wait_for_selector('.work-sidebar strong',timeout=10000)
  assert 'Магазин' in page.locator('.work-sidebar strong').inner_text()
  print('ADMIN LOGIN OK',flush=True)
  page.locator('.work-sidebar button[data-tab="orders"]').click()
  page.locator('[data-order-status]').wait_for()
  page.on('dialog',lambda d:d.accept())
  page.locator('[data-order-status]').first.select_option('processing')
  page.wait_for_timeout(600)
  page.locator('button[data-tab="users"]').click()
  page.wait_for_selector('[data-action="newstaff"]')
  page.locator('[data-action="newstaff"]').click()
  page.locator('form[data-form="staff"] input[name="name"]').fill('Контент специалист')
  page.locator('form[data-form="staff"] input[name="username"]').fill('browsereditor')
  page.locator('form[data-form="staff"] input[name="email"]').fill('browsereditor@example.org')
  page.locator('form[data-form="staff"] input[name="password"]').fill('AnotherGoodPass_123')
  page.locator('form[data-form="staff"] button[type="submit"]').click()
  page.wait_for_timeout(600)
  assert 'browsereditor@example.org' in page.locator('.work-content').inner_text()
  page.locator('a[href="#/profile"]').first.click()
  page.locator('[data-action="logout"]').click()
  page.wait_for_selector('a.head-action[href="#/login"]')
  page.locator('a.head-action[href="#/login"]').click()
  page.locator('form[data-form="login"] input[name="username"]').fill('browsereditor')
  page.locator('form[data-form="login"] input[name="password"]').fill('AnotherGoodPass_123')
  page.locator('form[data-form="login"] button[type="submit"]').click()
  page.wait_for_selector('.work-sidebar strong',timeout=10000)
  assert 'Контент' in page.locator('.work-sidebar strong').inner_text()
  assert page.locator('a[href="#/admin"]').count()==0
  page.locator('button[data-tab="products"]').click()
  page.locator('[data-action="editcontent"]').first.click()
  page.locator('form[data-form="productcontent"] input[name="name"]').fill('Тетрадь для теста редактора')
  page.locator('form[data-form="productcontent"] button[type="submit"]').click()
  page.wait_for_timeout(600)
  assert 'Тетрадь для теста редактора' in page.locator('.work-content').inner_text()
  with shop.db() as c:
    assert c.execute('select count(*) from orders').fetchone()[0]==1
    assert c.execute('select status from orders').fetchone()[0]=='processing'
    assert c.execute("select count(*) from products where name='Тетрадь для теста редактора'").fetchone()[0]==1
    assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
    assert not c.execute('pragma foreign_key_check').fetchall()
  print('BROWSER_UI_OK; page errors:',errors)
  assert not errors,errors
  browser.close()
