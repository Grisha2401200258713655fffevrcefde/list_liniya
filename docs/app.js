/* Лист & Линия 7.3 — витрина + настоящие серверные аккаунты и роли. */
(() => {
  'use strict';
  const SESSION='listline:pages-demo:cart:v1';
  const images=['notebook','pens','planner','markers','sketchbook','paper','sticky','organizer','pencils','folder','erasers','glue','scissors','pen','album','stickers'];
  const app=document.getElementById('app');
  let data=null, viewer=null, csrf=null, orders=[], addresses=[], adminOrders=[], adminUsers=[], staffArticles=[], auditEvents=[];
  let state={cart:{},favorites:[],adminTab:'overview',editorTab:'products',sort:'popular',filter:'all'};
  let noticeTimer;
  const canAdmin=()=>viewer?.role==='admin';
  const canEdit=()=>['admin','editor'].includes(viewer?.role);

  // Static Pages demo. No real credentials, remote writes or server authorization.
  const demoUsers = [
    {id:1,username:'customer',name:'Демо-покупатель',email:'customer@example.invalid',role:'customer'},
    {id:2,username:'admin',name:'Демо-администратор',email:'admin@example.invalid',role:'admin'},
    {id:3,username:'editor',name:'Демо-редактор',email:'editor@example.invalid',role:'editor'}
  ];
  let demoStore=null, demoUser=null, demoOrders=[], demoAudit=[], demoAddresses={}, demoFavorites={};
  const cloneDemo=x=>JSON.parse(JSON.stringify(x));
  const nextId=xs=>Math.max(0,...xs.map(x=>Number(x.id)||0))+1;
  async function api(path,opts={}){
    const method=opts.method||'GET', b=opts.body?JSON.parse(opts.body):{};
    const parts=path.split('/'), id=Number(parts[2]);
    const need=(roles)=>{if(!demoUser||(roles&&!roles.includes(demoUser.role)))throw Error('Выберите подходящую учебную роль');};
    const edit=(xs,id,values)=>{const x=xs.find(x=>x.id===id);if(!x)throw Error('Объект не найден');Object.assign(x,values);return x;};
    const audit=(action,entity,entity_id)=>demoAudit.unshift({created_at:Math.floor(Date.now()/1000),actor:demoUser.name,action,entity,entity_id});
    if(path==='site'){
      if(!demoStore){const r=await fetch('./data/site.json',{cache:'no-cache'});if(!r.ok)throw Error('Каталог недоступен: HTTP '+r.status);demoStore=await r.json();}
      const out=cloneDemo(demoStore);out.articles=out.articles.filter(a=>a.published);return out;
    }
    if(path==='auth/me')return {user:demoUser?cloneDemo(demoUser):null,csrf:null};
    if(path==='auth/login'||path==='auth/register'){
      const u=demoUsers.find(x=>x.username===b.username);
      if(!u)throw Error('Выберите учебный аккаунт');
      demoUser=u;return {user:cloneDemo(u),csrf:null};
    }
    if(path==='auth/logout'){demoUser=null;return {};}
    need();
    const uid=demoUser.id;
    const fav=demoFavorites[uid]??(demoFavorites[uid]=[]);
    const addr=demoAddresses[uid]??(demoAddresses[uid]=[]);
    if(path==='account/favorites')return {ids:cloneDemo(fav)};
    if(parts[0]==='account'&&parts[1]==='favorites'){
      if(method==='PUT'&&!fav.includes(id))fav.push(id);
      if(method==='DELETE'&&fav.includes(id))fav.splice(fav.indexOf(id),1);
      return {};
    }
    if(path==='account/orders')return cloneDemo(demoOrders.filter(o=>o.userId===uid));
    if(path==='account/addresses'&&method==='GET')return cloneDemo(addr);
    if(path==='account/addresses'&&method==='POST'){addr.push({...b,id:nextId(addr)});return {};}
    if(parts[0]==='account'&&parts[1]==='addresses'&&method==='DELETE'){const n=addr.findIndex(x=>x.id===id);if(n>=0)addr.splice(n,1);return {};}
    if(path==='account'&&method==='PATCH'){demoUser.name=String(b.name||'').slice(0,70);return cloneDemo(demoUser);}
    if(path==='account/password')throw Error('В демо нет настоящих паролей');
    if(parts[0]==='account'&&parts[1]==='orders'&&parts[3]==='cancel'){
      const o=demoOrders.find(x=>x.id===id&&x.userId===uid);
      if(!o||!['new','processing'].includes(o.status))throw Error('Нельзя отменить заказ');
      o.status='cancelled';return {};
    }
    if(path==='orders'&&method==='POST'){
      const items=b.items.map(i=>{const p=demoStore.products.find(x=>x.id===i.id);if(!p||!Number.isInteger(i.qty)||i.qty<1||i.qty>p.stock)throw Error('Проверьте наличие товара');return {id:p.id,productId:p.id,product_id:p.id,name:p.name,price:p.price,qty:i.qty};});
      const o={id:nextId(demoOrders),userId:uid,buyer:demoUser.name,person:b.person,delivery:b.delivery,comment:b.comment,items,total:items.reduce((n,i)=>n+i.price*i.qty,0),status:'new',date:new Date().toLocaleString('ru-RU')};
      demoOrders.unshift(o);return {orderId:o.id};
    }
    if(parts[0]==='staff'||parts[0]==='editor')need(['admin','editor']);
    else if(parts[0]==='admin')need(['admin']);
    else throw Error('Действие недоступно в демо');
    if(path==='staff/articles')return cloneDemo(demoStore.articles);
    if(path==='admin/orders')return cloneDemo(demoOrders);
    if(path==='admin/users')return cloneDemo(demoUsers);
    if(path==='admin/audit')return cloneDemo(demoAudit.slice(0,100));
    if(parts[0]==='admin'&&parts[1]==='orders'&&method==='PATCH'){edit(demoOrders,id,{status:b.status});audit('status','order',id);return {};}
    if(parts[0]==='admin'&&parts[1]==='users'||path==='admin/staff')throw Error('Учебные роли фиксированы; настоящие аккаунты доступны только на сервере');
    if(parts[0]==='admin'&&['products','categories'].includes(parts[1])){
      const xs=demoStore[parts[1]];
      if(parts[1]==='categories'&&!/^#[0-9a-f]{6}$/i.test(b.color||''))throw Error('Цвет должен быть в формате #RRGGBB');
      if(method==='POST'){const n=nextId(xs);xs.push({...b,id:n});audit('create',parts[1],n);return {};}
      if(method==='PUT'){edit(xs,id,b);audit('update',parts[1],id);return {};}
      if(method==='DELETE'&&parts[1]==='products'){const n=xs.findIndex(x=>x.id===id);if(n>=0)xs.splice(n,1);audit('archive',parts[1],id);return {};}
    }
    if(parts[0]==='editor'&&parts[1]==='products'&&parts[3]==='content'){edit(demoStore.products,id,b);audit('update','product',id);return {};}
    if(parts[0]==='editor'&&parts[1]==='articles'){
      const xs=demoStore.articles;
      if(method==='POST'){const n=nextId(xs);xs.push({...b,id:n});audit('create','article',n);return {};}
      if(method==='PUT'){edit(xs,id,b);audit('update','article',id);return {};}
      if(method==='DELETE'){const n=xs.findIndex(x=>x.id===id);if(n>=0)xs.splice(n,1);audit('delete','article',id);return {};}
    }
    if(path==='editor/hero'){Object.assign(demoStore.hero,b);audit('update','hero',1);return {};}
    if(parts[0]==='editor'&&parts[1]==='collections'&&demoStore.collections[id-1]){Object.assign(demoStore.collections[id-1],b);audit('update','collection',id);return {};}
    throw Error('Действие недоступно в демо');
  }
  async function loadStore(){data=syncData(await api('site'));}
  async function loadSession(){const s=await api('auth/me');viewer=s.user;csrf=s.csrf||null;await loadPrivate();}
  async function loadPrivate(){
    orders=[];addresses=[];adminOrders=[];adminUsers=[];staffArticles=[];auditEvents=[];
    if(viewer){[orders,addresses]=await Promise.all([api('account/orders'),api('account/addresses')]);const f=await api('account/favorites');state.favorites=f.ids;}
    if(canEdit()){staffArticles=await api('staff/articles');}
    if(canAdmin()){[adminOrders,adminUsers,auditEvents]=await Promise.all([api('admin/orders'),api('admin/users'),api('admin/audit')]);}
  }
  async function reloadAll(){await loadStore();await loadPrivate();render();}
  const permissionMessage=()=>`<main class="wrap page-space">${empty('🔒','Доступ ограничен',viewer?'У этого аккаунта нет нужных прав.':'Сначала войдите в аккаунт.','Войти','/login')}</main>`;
    const esc=(s)=>String(s??'').replace(/[&<>"']/g,(c)=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const money=(v)=>new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB',minimumFractionDigits:0,maximumFractionDigits:2}).format(Number(v)||0);
  const count=(arr)=>Array.isArray(arr)?arr.length:0;
  const img=(name)=>'./assets/products/'+(images.includes(name)?name:'notebook')+'.svg';
  const getRoute=()=>{let raw;try{raw=decodeURIComponent(location.hash.slice(1)||'/')}catch{raw='/'}let [p,q='']=raw.split('?');return {path:p||'/',q:new URLSearchParams(q)};};
  const product=(id)=>data.products.find(p=>p.id===Number(id));
  const category=(id)=>data.categories.find(c=>c.id===Number(id));
  const safeNumber=(n,fallback=0)=>Number.isFinite(Number(n))?Number(n):fallback;
  const saveState=()=>{try{localStorage.setItem(SESSION,JSON.stringify({cart:state.cart,favorites:state.favorites}));}catch{toast('Не удалось сохранить корзину.');}};
  const saveData=()=>{}; // данные каталога изменяются только на сервере
  const restore=(k)=>{try{return JSON.parse(localStorage.getItem(k)||'null')}catch{return null}};
  const nav=(path)=>{location.hash=path; if(location.hash.slice(1)===path) render();};
  const cartQty=()=>Object.values(state.cart).reduce((a,b)=>a+Math.max(0,safeNumber(b)),0);
  const cartLines=()=>Object.entries(state.cart).map(([id,qty])=>({p:product(id),qty:Math.max(0,safeNumber(qty))})).filter(x=>x.p&&x.qty>0);
  const total=()=>cartLines().reduce((a,x)=>a+x.p.price*x.qty,0);
  const badge=(text,custom='')=>text?`<span class="tag ${custom}">${esc(text)}</span>`:'';
  const empty=(emoji,title,desc,btn='В каталог',link='/catalog')=>`<div class="empty"><div class="empty-icon">${emoji}</div><h2>${esc(title)}</h2><p>${esc(desc)}</p><a class="btn primary" href="#${link}">${esc(btn)} →</a></div>`;
  const textBlocks=(s)=>String(s??'').split(/\n\s*\n/).map(x=>`<p>${esc(x).replace(/\n/g,'<br>')}</p>`).join('');

  function toast(message){
    let n=document.getElementById('toast');
    if(!n){n=document.createElement('div');n.id='toast';n.setAttribute('role','status');n.setAttribute('aria-live','polite');document.body.append(n)}
    n.textContent=message; n.classList.add('visible');clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>n.classList.remove('visible'),3500);
  }
  function syncData(obj){
    if(!obj||!Array.isArray(obj.products)||!Array.isArray(obj.categories)||!Array.isArray(obj.articles)||!Array.isArray(obj.collections)||!obj.hero)throw Error('Некорректная структура JSON');
    const json=JSON.stringify(obj);if(json.length>1600000)throw Error('Слишком большой файл');
    const copy=JSON.parse(json);
    if(copy.products.some(p=>!Number.isFinite(Number(p.price))||Number(p.price)<0||!p.name)||copy.articles.some(a=>!a.title))throw Error('Некорректные товары или статьи');
    return copy;
  }
  function header(){
    const cartN=cartQty(),favN=state.favorites.length;
    const accountLabel=viewer?viewer.name:'Войти';
    return `<div class="demo-banner"><span class="status-dot"></span><strong>Лист & Линия · интерактивная демоверсия</strong><span class="banner-secondary">Учебные роли без паролей. Изменения и заказы временные, реальных покупок нет.</span></div>
    <div class="mini-head"><div class="wrap mini-row"><span>✳ Канцелярия для ярких идей</span><span class="mini-right">✦ Вдохновение каждый день &nbsp; · &nbsp; Учебный магазин</span></div></div>
    <header class="site-head"><div class="wrap header-flex">
      <a class="logo" href="#/" aria-label="На главную"><span class="logo-icon">✳</span><span class="logo-name">лист<span>.</span>линия<small>канцелярия с характером</small></span></a>
      <a class="btn catalog-btn" href="#/catalog">☷ &nbsp; Каталог</a>
      <form class="search-field" data-form="search"><span>⌕</span><input aria-label="Поиск по товарам" id="header-search" name="q" type="search" placeholder="Найти тетради, ручки, маркеры…" maxlength="80"><button type="submit">Найти</button></form>
      <nav class="head-actions" aria-label="Разделы магазина">
       <a href="#${viewer?'/profile':'/login'}" class="head-action"><span>♙</span><small>${esc(accountLabel)}</small></a>
       ${canAdmin()?'<a href="#/admin" class="head-action"><span>⚙</span><small>Админка</small></a>':''}
       ${canEdit()?'<a href="#/editor" class="head-action"><span>✎</span><small>Контент</small></a>':''}
       <a href="#/favorites" class="head-action"><span>♡</span>${favN?`<i>${favN}</i>`:''}<small>Избранное</small></a>
       <a href="#/cart" class="head-action"><span>▢</span>${cartN?`<i>${cartN}</i>`:''}<small>Корзина</small></a>
      </nav>
    </div></header>
    <div class="nav-line"><nav class="wrap nav-inner" aria-label="Категории товаров">
      <a href="#/catalog">Все товары</a>${data.categories.map(c=>`<a href="#/catalog?category=${encodeURIComponent(c.slug)}">${esc(c.name)}</a>`).join('')}
      <a href="#/articles">Журнал идей ↗</a>
    </nav></div>`;
  }
  function footer(){return `<footer class="footer"><div class="wrap footer-main">
    <div><a class="logo footer-logo" href="#/"><span class="logo-icon">✳</span><span class="logo-name">лист<span>.</span>линия<small>канцелярия с характером</small></span></a><p>Красивые мелочи для больших идей. Публичная учебная демонстрация без реальных платежей.</p></div>
    <div><h3>Магазин</h3><a href="#/catalog">Каталог</a><a href="#/favorites">Избранное</a><a href="#/cart">Корзина</a><a href="#/articles">Журнал идей</a></div>
    <div><h3>Покупатель</h3><a href="#/profile">Личный кабинет</a><a href="#/checkout">Оформить заказ</a><a href="#/help">Информация</a></div>
    <div><h3>Сотрудникам</h3>${canAdmin()?'<a href="#/admin">Админка</a>':''}${canEdit()?'<a href="#/editor">Контент-студия</a>':''}<a href="#/login">Вход в аккаунт</a></div>
  </div><div class="wrap footer-bottom"><span>© 2026 Лист & Линия</span><span>Демонстрационный ассортимент, без онлайн-оплаты</span></div></footer>`}

    function sectionIntro(kicker,title,description,link,linkText){return `<div class="section-intro"><div><div class="eyebrow">${esc(kicker)}</div><h2>${esc(title)}</h2>${description?`<p>${esc(description)}</p>`:''}</div>${link?`<a href="#${link}" class="text-link">${esc(linkText||'Смотреть всё')} &nbsp; →</a>`:''}</div>`}
  function card(p){const fav=state.favorites.includes(p.id);return `<article class="product-card" data-id="${p.id}">
    <div class="product-photo"><a href="#/product?id=${p.id}" aria-label="Открыть ${esc(p.name)}"><img src="${img(p.image)}" alt="${esc(p.name)}" loading="lazy"></a>${badge(p.badge, String(p.badge).includes('−')?'discount':'')}<button class="fav-switch ${fav?'chosen':''}" data-action="favorite" data-id="${p.id}" aria-label="${fav?'Убрать из избранного':'В избранное'}" aria-pressed="${fav}">${fav?'♥':'♡'}</button></div>
    <div class="product-body"><div class="sku">Арт. ${esc(p.sku)}</div><a href="#/product?id=${p.id}" class="product-title">${esc(p.name)}</a>
    <div class="product-bottom"><div><strong>${money(p.price)}</strong>${p.oldPrice?`<s>${money(p.oldPrice)}</s>`:''}</div><button data-action="add" data-id="${p.id}" class="add-button" title="В корзину" aria-label="Добавить ${esc(p.name)} в корзину">+</button></div>
    </div></article>`}
  function productsGrid(items){return items.length?`<div class="products-grid">${items.map(card).join('')}</div>`:empty('🔎','Ничего не нашлось','Попробуйте изменить запрос или выбрать другую категорию.');}
  function home(){const popular=data.products.filter(p=>p.featured).slice(0,8);const articles=data.articles.filter(a=>a.published).slice(0,3);
    return `<main><div class="wrap">
      <section class="hero"><div class="hero-copy"><span class="hero-kicker">✳ ${esc(data.hero.eyebrow)}</span><h1>${esc(data.hero.title)}</h1><p>${esc(data.hero.description)}</p><a class="btn hero-btn" href="#/catalog">${esc(data.hero.button)} &nbsp; →</a><div class="hero-perks">✦ Для учёбы &nbsp; ✦ Для работы &nbsp; ✦ Для вдохновения</div></div>
      <div class="hero-art" aria-hidden="true"><span class="orbit orbit-a"></span><span class="orbit orbit-b"></span><div class="notebook-art"><div class="note-ring">✳</div><span>write<br>your<br>story.</span><small>make today beautiful ✦</small></div><div class="pencil-art p-one"></div><div class="pencil-art p-two"></div><div class="art-sticker">☺</div><div class="round-sticker">new<br>ideas!</div></div></section>
      <div class="benefits"><div>✦ <strong>${data.products.length} идеи для начала</strong><small>Каталог магазина</small></div><div>♡ <strong>Сохраняй любимое</strong><small>Избранное на этом устройстве</small></div><div>▢ <strong>Собери корзину</strong><small>Учебный заказ в демо</small></div><div>✳ <strong>Делись идеями</strong><small>Статьи и подборки</small></div></div>
      <section class="block-space">${sectionIntro('ПО ВАШЕМУ НАСТРОЕНИЮ','Что ищем сегодня?','Мы аккуратно разложили всё по полочкам.','/catalog','Все категории')}<div class="category-grid">${data.categories.map(c=>`<a class="category-tile" href="#/catalog?category=${encodeURIComponent(c.slug)}" style="--tile:${esc(c.color)}"><span class="cat-emoji">${esc(c.emoji)}</span><strong>${esc(c.name)}</strong><span class="cat-arrow">↗</span></a>`).join('')}</div></section>
      <section class="block-space">${sectionIntro('ТОП ВЫБОРА','Любимчики покупателей','Красивые вещи, которые радуют каждый день.','/catalog','Весь каталог')}${productsGrid(popular)}</section>
      <section class="wide-promo"><div><span>ПОДБОРКИ ДЛЯ ВДОХНОВЕНИЯ</span><h2>Маленькие вещи.<br>Большие идеи.</h2><p>Собирайте свою идеальную канцелярию — учебная витрина без покупок.</p><a class="btn light" href="#/catalog">Выбрать своё →</a></div><div class="promo-art">✳</div></section>
      <section class="block-space">${sectionIntro('СОБРАНО С ЛЮБОВЬЮ','Подборки по настроению','Подсказки для любого дела.')}<div class="collections-grid">${data.collections.map(c=>`<a class="collection-card" href="#/catalog?category=${encodeURIComponent(c.category)}" style="--tile:${esc(c.color)}"><span>${esc(c.emoji)}</span><strong>${esc(c.title)}</strong><small>${esc(c.subtitle)}</small><b>Смотреть ↗</b></a>`).join('')}</div></section>
      <section class="block-space">${sectionIntro('ЖУРНАЛ ЛИСТ & ЛИНИЯ','Идеи, которые остаются','Советы по учёбе, планированию и творчеству.','/articles','Все статьи')}${articleCards(articles)}</section>
    </div></main>`}
  function catalog(){const {q}=getRoute();const cat=q.get('category')||'all', term=(q.get('q')||'').trim().toLocaleLowerCase('ru');const sort=q.get('sort')||'popular';
    let list=data.products.filter(p=>(cat==='all'||category(p.categoryId)?.slug===cat)&&(!term||`${p.name} ${p.description} ${p.sku}`.toLocaleLowerCase('ru').includes(term)));
    if(sort==='cheap')list.sort((a,b)=>a.price-b.price);if(sort==='expensive')list.sort((a,b)=>b.price-a.price);if(sort==='name')list.sort((a,b)=>a.name.localeCompare(b.name,'ru'));if(sort==='popular')list.sort((a,b)=>(Number(b.featured)-Number(a.featured))||a.id-b.id);
    return `<main class="wrap page-space"><div class="crumbs"><a href="#/">Главная</a> / Каталог</div><div class="page-heading"><div><span class="eyebrow">ТВОЯ КАНЦЕЛЯРИЯ</span><h1>${cat==='all'?'Каталог товаров':esc(data.categories.find(c=>c.slug===cat)?.name||'Каталог товаров')}</h1><p>Подбирай идеи для учёбы, работы и творчества.</p></div><span class="count-pill">${list.length} товаров</span></div>
    <div class="catalog-layout"><aside class="catalog-aside"><h3>Категории</h3><div class="category-filter"><a class="${cat==='all'?'active':''}" href="#/catalog">Все товары <span>${data.products.length}</span></a>${data.categories.map(c=>`<a class="${cat===c.slug?'active':''}" href="#/catalog?category=${encodeURIComponent(c.slug)}">${esc(c.emoji)} ${esc(c.name)} <span>${data.products.filter(p=>p.categoryId===c.id).length}</span></a>`).join('')}</div><div class="small-info">✳ Все товары и цены представлены для учебной демонстрации.</div></aside>
    <div><div class="catalog-toolbar"><div>${term?`Результаты по запросу <b>«${esc(term)}»</b>`:'Откройте для себя что-то новое'}</div><label>Сортировка <select id="sort-select" aria-label="Сортировка"><option value="popular" ${sort==='popular'?'selected':''}>Популярные</option><option value="cheap" ${sort==='cheap'?'selected':''}>Сначала дешевле</option><option value="expensive" ${sort==='expensive'?'selected':''}>Сначала дороже</option><option value="name" ${sort==='name'?'selected':''}>По названию</option></select></label></div>${productsGrid(list)}</div></div></main>`;
  }
  function detail(){let id=getRoute().q.get('id');let p=product(id);if(!p)return `<main class="wrap page-space">${empty('✳','Товар не найден','Возможно, карточку удалили в редакторе.')}</main>`;
    const related=data.products.filter(x=>x.categoryId===p.categoryId&&x.id!==p.id).slice(0,4);
    return `<main class="wrap page-space"><div class="crumbs"><a href="#/">Главная</a> / <a href="#/catalog">Каталог</a> / ${esc(p.name)}</div><div class="detail-grid"><div class="detail-figure"><img src="${img(p.image)}" alt="${esc(p.name)}">${badge(p.badge,'floating-badge')}</div><div class="detail-copy"><span class="eyebrow">АРТ. ${esc(p.sku)}</span><h1>${esc(p.name)}</h1><div class="detail-category">${esc(category(p.categoryId)?.emoji||'✳')} ${esc(category(p.categoryId)?.name||'Каталог')}</div><p>${esc(p.description)}</p><div class="detail-price">${money(p.price)} ${p.oldPrice?`<s>${money(p.oldPrice)}</s>`:''}</div><div class="detail-actions"><button class="btn primary" data-action="add" data-id="${p.id}">▢ &nbsp; Добавить в корзину</button><button class="btn outline" data-action="favorite" data-id="${p.id}">${state.favorites.includes(p.id)?'♥ В избранном':'♡ В избранное'}</button></div><div class="detail-note"><strong>Демонстрационная карточка</strong><br>Настоящего склада, доставки и оплаты нет. Добавление в корзину работает локально.</div></div></div><section class="block-space">${sectionIntro('ВАМ МОЖЕТ ПОНРАВИТЬСЯ','Похожие находки','В той же категории')}${productsGrid(related)}</section></main>`;
  }
  function favorites(){const list=data.products.filter(p=>state.favorites.includes(p.id));return `<main class="wrap page-space"><div class="crumbs"><a href="#/">Главная</a> / Избранное</div><div class="page-heading"><div><span class="eyebrow">♡ ВАШИ НАХОДКИ</span><h1>Избранное</h1><p>Место для всего, что хочется сохранить.</p></div></div>${list.length?productsGrid(list):empty('♡','Здесь пока пусто','Добавляйте сердечком понравившиеся товары.')}</main>`;}
  function cartPage(){let lines=cartLines();return `<main class="wrap page-space"><div class="crumbs"><a href="#/">Главная</a> / Корзина</div><div class="page-heading"><div><span class="eyebrow">ВАШИ ВЫБРАННЫЕ ТОВАРЫ</span><h1>Корзина <span class="soft">(${cartQty()})</span></h1><p>Можно менять количество и удалять позиции.</p></div></div>${lines.length?`<div class="checkout-grid"><div class="paper"><div class="table-head"><h3>Состав корзины</h3><button class="ghost-link" data-action="clearcart">Очистить корзину</button></div>${lines.map(({p,qty})=>`<div class="cart-line"><img src="${img(p.image)}" alt=""><div class="cart-details"><a href="#/product?id=${p.id}">${esc(p.name)}</a><span>Арт. ${esc(p.sku)}</span><button data-action="remove" data-id="${p.id}" class="ghost-link">Удалить</button></div><div class="stepper"><button data-action="decrease" data-id="${p.id}" aria-label="Уменьшить">−</button><b>${qty}</b><button data-action="increase" data-id="${p.id}" aria-label="Увеличить">+</button></div><b>${money(p.price*qty)}</b></div>`).join('')}</div><aside class="summary paper"><h3>Итого</h3><div class="summary-row"><span>Товары (${cartQty()} шт.)</span><strong>${money(total())}</strong></div><div class="summary-row"><span>Доставка</span><strong>Не рассчитывается</strong></div><div class="summary-line"></div><div class="summary-row big"><span>Сумма</span><strong>${money(total())}</strong></div><a class="btn primary full" href="#/checkout">Оформить заказ →</a><p class="tiny-text">Заказ записывается в базу; оплата и доставка не подключены.</p></aside></div>`:empty('▢','Корзина ждёт красивых находок','Выберите что-нибудь в каталоге.')}</main>`;}

  function authPage(mode='login'){
    if(viewer)return profile();
    return `<main class="wrap page-space"><div class="auth-container paper form-stack"><span class="eyebrow">ЛИСТ & ЛИНИЯ · DEMO</span><h1>${mode==='register'?'Демонстрация регистрации':'Выберите учебную роль'}</h1><p>Это публичная демонстрация без настоящей авторизации. Не вводите личные данные или пароли. Данные заказов и изменений сбрасываются при перезагрузке.</p>${demoUsers.filter(u=>mode!=='register'||u.role==='customer').map(u=>`<form data-form="login"><input type="hidden" name="username" value="${u.username}"><button type="submit" class="btn primary full">${esc(u.name)} →</button></form>`).join('')}<p><a class="text-link" href="#/${mode==='register'?'login':'register'}">${mode==='register'?'Другие учебные роли':'Попробовать регистрацию покупателя'} →</a></p></div></main>`;
  }
  function checkout(){const lines=cartLines();if(!viewer)return authPage('login');
    if(!lines.length)return `<main class="wrap page-space">${empty('▢','Корзина пуста','Добавьте товар перед оформлением заказа.')}</main>`;
    return `<main class="wrap page-space"><div class="crumbs"><a href="#/cart">Корзина</a> / Оформление</div><div class="page-heading"><div><span class="eyebrow">ОФОРМЛЕНИЕ</span><h1>Новый заказ</h1><p>Учебный заказ появится в демо-админке до перезагрузки страницы.</p></div></div>
      <div class="callout warning">⚠️ <div><strong>Учебный режим.</strong> Не вводите настоящие адреса и платёжные данные. Заказ существует только в текущем сеансе браузера.</div></div>
      <div class="checkout-grid"><form class="paper form-stack" data-form="checkout"><h3>Получатель</h3><label>Имя<input name="person" maxlength="70" minlength="2" value="${esc(viewer.name)}" required></label><label>Способ получения<select name="delivery"><option>Самовывоз (демо)</option><option>Курьер (демо)</option><option>Пункт выдачи (демо)</option></select></label><label>Комментарий<textarea name="comment" maxlength="300" rows="3" placeholder="Только тестовые данные"></textarea></label><button class="btn primary" type="submit">Подтвердить заказ →</button></form><aside class="summary paper"><h3>Ваш заказ</h3>${lines.map(({p,qty})=>`<div class="summary-row"><span>${esc(p.name)} × ${qty}</span><strong>${money(p.price*qty)}</strong></div>`).join('')}<div class="summary-line"></div><div class="summary-row big"><span>Итого</span><strong>${money(total())}</strong></div><p class="tiny-text">Платёжная система не подключена</p></aside></div></main>`;
  }
  function profile(){
    if(!viewer)return authPage('login');
    const p=viewer;
    return `<main class="wrap page-space"><div class="crumbs"><a href="#/">Главная</a> / Личный кабинет</div><div class="page-heading"><div><span class="eyebrow">ВАШЕ ПРОСТРАНСТВО</span><h1>Личный кабинет</h1><p>Учебные данные и заказы временно находятся в памяти браузера. Роль: ${esc(p.role)}</p></div><button class="btn outline" data-action="logout">Выйти</button></div>
    <div class="profile-grid"><aside class="paper profile-aside"><div class="avatar">${esc((p.name[0]||'?').toUpperCase())}</div><strong>${esc(p.name)}</strong><small>@${esc(p.username)} · ${esc(p.email)}</small><a href="#/favorites">♡ Избранное (${state.favorites.length})</a><a href="#/cart">▢ Корзина (${cartQty()})</a>${canAdmin()?'<a href="#/admin">⚙ Админ-панель →</a>':''}${canEdit()?'<a href="#/editor">✎ Контент-студия →</a>':''}</aside>
    <div class="profile-main"><form class="paper form-stack" data-form="profile"><h3>Мои данные</h3><label>Имя<input name="name" maxlength="70" minlength="2" required value="${esc(p.name)}"></label><label>Email<input disabled value="${esc(p.email)}"></label><button class="btn primary" type="submit">Сохранить</button></form>
    <div class="paper"><h3>Пароль</h3><p>В учебных ролях пароль не используется.</p></div>
    <div class="paper form-stack"><h3>Адресная книга (${addresses.length})</h3><p class="muted">Только вымышленные адреса. Данные удаляются при перезагрузке.</p>
    ${addresses.map(a=>`<div class="address-item"><div><b>${esc(a.label)}</b><p>${esc(a.recipient)} · ${esc(a.city)} · ${esc(a.details)}</p></div><button class="ghost-link danger-text" data-action="removeaddress" data-id="${a.id}">Удалить</button></div>`).join('')}
    <form class="form-stack" data-form="address"><div class="fields-2"><label>Название<input name="label" maxlength="45" required placeholder="Работа"></label><label>Получатель<input name="recipient" maxlength="70" required value="${esc(p.name)}"></label></div><label>Город<input name="city" maxlength="100" required placeholder="Учебный город"></label><label>Адрес<input name="details" maxlength="300" minlength="5" required placeholder="Тестовый адрес"></label><button class="btn outline" type="submit">+ Сохранить адрес</button></form></div>
    <div class="paper orders-panel"><h3>История заказов (${orders.length})</h3>${orders.length?orders.map(o=>`<div class="order-item"><div class="order-top"><strong>Заказ №${esc(o.id)}</strong><span class="tag">${esc(o.status)}</span></div><small>${esc(o.date)} · ${esc(o.delivery)}</small><p>${o.items.map(i=>`${esc(i.name)} × ${esc(i.qty)}`).join(', ')}</p><div class="order-bottom"><b>${money(o.total)}</b><button class="ghost-link" data-action="repeat" data-id="${esc(o.id)}">Повторить в корзине ↗</button>${['new','processing'].includes(o.status)?`<button class="ghost-link danger-text" data-action="cancelorder" data-id="${o.id}">Отменить заказ</button>`:''}</div></div>`).join(''):'<p class="muted">Пока нет заказов. Добавьте товары в корзину и оформите заказ.</p>'}</div></div></div></main>`;
  }

    function articleCards(items){return items.length?`<div class="articles-grid">${items.map(a=>`<a class="article-card" href="#/article?slug=${encodeURIComponent(a.slug)}"><div class="article-img"><img src="${img(a.image)}" alt="" loading="lazy"></div><span class="eyebrow">ЖУРНАЛ ИДЕЙ</span><h3>${esc(a.title)}</h3><p>${esc(a.excerpt)}</p><b>Читать статью →</b></a>`).join('')}</div>`:empty('✎','Пока нет публикаций','Контент-менеджер может добавить статью в редакторе.')}
  function articles(){return `<main class="wrap page-space"><div class="crumbs"><a href="#/">Главная</a> / Журнал идей</div><div class="page-heading"><div><span class="eyebrow">ВДОХНОВЕНИЕ КАЖДЫЙ ДЕНЬ</span><h1>Журнал идей</h1><p>Советы, подборки, вдохновение и красивые привычки.</p></div></div>${articleCards(data.articles.filter(a=>a.published))}</main>`}
  function article(){const a=data.articles.find(x=>x.slug===getRoute().q.get('slug')&&x.published);if(!a)return `<main class="wrap page-space">${empty('✎','Статья не найдена','Возможно, статья ещё не опубликована.','Все статьи','/articles')}</main>`;
  return `<main class="wrap page-space"><div class="crumbs"><a href="#/">Главная</a> / <a href="#/articles">Журнал идей</a> / ${esc(a.title)}</div><article class="story"><span class="eyebrow">ЖУРНАЛ ЛИСТ & ЛИНИЯ</span><h1>${esc(a.title)}</h1><p class="story-lead">${esc(a.excerpt)}</p><div class="story-cover"><img src="${img(a.image)}" alt="Иллюстрация к статье"></div><div class="story-body">${textBlocks(a.body)}</div><a class="btn outline" href="#/articles">← Все статьи</a></article></main>`}
  function adminShell(title,body,tabs,section){return `<main class="wrap page-space"><div class="crumbs"><a href="#/">Главная</a> / ${esc(title)}</div><div class="work-header"><div><span class="eyebrow">ДЕМО-ПАНЕЛЬ · ${esc(viewer.name)}</span><h1>${esc(title)}</h1><p>Изменения видны только в этом сеансе браузера и сбрасываются после перезагрузки.</p></div><a class="btn outline" href="#/">↗ На главную</a></div>
   <div class="work-layout"><aside class="work-sidebar"><strong>${esc(section)} ✳</strong>${tabs.map(t=>`<button class="work-tab ${t.id===(section==='Магазин'?state.adminTab:state.editorTab)?'active':''}" data-action="tab" data-section="${section==='Магазин'?'admin':'editor'}" data-tab="${t.id}">${t.icon} ${esc(t.label)}</button>`).join('')}${canEdit()?'<a class="work-tab secondary" href="#/editor">✎ Контент-студия →</a>':''}${canAdmin()?'<a class="work-tab secondary" href="#/admin">⚙ Админка магазина →</a>':''}</aside><section class="work-content">${body}</section></div></main>`}
  const adminTabs=[{id:'overview',label:'Обзор',icon:'◫'},{id:'products',label:'Товары',icon:'▦'},{id:'orders',label:'Заказы',icon:'▢'},{id:'users',label:'Пользователи',icon:'♙'},{id:'categories',label:'Категории',icon:'▧'},{id:'audit',label:'Журнал действий',icon:'◷'}];
  function admin(){if(!canAdmin())return permissionMessage();let tab=state.adminTab,body='';
    if(tab==='overview')body=`<div class="admin-title"><h2>Панель администратора</h2><p>Статистика текущего учебного сеанса.</p></div><div class="stats"><div><small>Товаров</small><strong>${data.products.length}</strong><span>Активных</span></div><div><small>Категорий</small><strong>${data.categories.length}</strong></div><div><small>Заказов</small><strong>${adminOrders.length}</strong></div><div><small>Сумма заказов</small><strong>${money(adminOrders.reduce((n,o)=>n+o.total,0))}</strong></div></div><div class="paper"><h3>Быстрые действия</h3><div class="quick-actions"><button class="btn outline" data-action="tab" data-section="admin" data-tab="products">Редактировать товары</button><button class="btn outline" data-action="tab" data-section="admin" data-tab="orders">Открыть заказы</button><a href="#/editor" class="btn outline">Контент-студия →</a></div></div>`;
    if(tab==='products')body=`<div class="admin-title"><h2>Товары (${data.products.length})</h2><button class="btn primary" data-action="newproduct">+ Добавить товар</button></div><div class="paper table-scroll"><table class="admin-table"><thead><tr><th>Товар</th><th>Категория</th><th>Цена</th><th>Остаток</th><th></th></tr></thead><tbody>${data.products.map(p=>`<tr><td><div class="table-product"><img src="${img(p.image)}" alt=""><div><b>${esc(p.name)}</b><small>${esc(p.sku)}</small></div></div></td><td>${esc(category(p.categoryId)?.name||'—')}</td><td>${money(p.price)}</td><td>${p.stock}</td><td class="table-actions"><button class="ghost-link" data-action="editproduct" data-id="${p.id}">Изменить</button><button class="ghost-link danger-text" data-action="deleteproduct" data-id="${p.id}">В архив</button></td></tr>`).join('')}</tbody></table></div>`;
    if(tab==='orders')body=`<div class="admin-title"><h2>Заказы (${adminOrders.length})</h2><p>Учебные заказы текущего сеанса.</p></div><div class="paper table-scroll"><table class="admin-table"><thead><tr><th>Заказ</th><th>Клиент</th><th>Сумма</th><th>Статус</th></tr></thead><tbody>${adminOrders.map(o=>`<tr><td><b>№${o.id}</b><br><small>${esc(o.date)}</small><br><small>${o.items.map(i=>esc(i.name)+' × '+i.qty).join(', ')}</small></td><td>${esc(o.buyer)}<br><small>${esc(o.person)}</small></td><td><b>${money(o.total)}</b></td><td><select data-order-status="${o.id}">${['new','processing','shipped','cancelled'].map(v=>`<option value="${v}" ${o.status===v?'selected':''}>${{'new':'Новый','processing':'В работе','shipped':'Отправлен','cancelled':'Отменён'}[v]}</option>`).join('')}</select></td></tr>`).join('')||'<tr><td colspan="4">Заказов ещё нет</td></tr>'}</tbody></table></div>`;
    if(tab==='users')body=`<div class="admin-title"><h2>Пользователи (${adminUsers.length})</h2><button class="btn primary" data-action="newstaff">+ Создать сотрудника</button></div><div class="paper table-scroll"><table class="admin-table"><thead><tr><th>Имя</th><th>Логин</th><th>Email</th><th>Роль</th><th>Доступ</th></tr></thead><tbody>${adminUsers.map(x=>`<tr><td>${esc(x.name)}</td><td><strong>${esc(x.username)}</strong></td><td>${esc(x.email)}</td><td><select data-user-role="${x.id}" ${x.id===viewer.id?'disabled':''}>${[['customer','Покупатель'],['editor','Контент-менеджер'],['admin','Администратор']].map(([v,l])=>`<option value="${v}" ${x.role===v?'selected':''}>${l}</option>`).join('')}</select></td><td><button data-action="toggleuser" data-id="${x.id}" data-disabled="${x.disabled?'1':'0'}" ${x.id===viewer.id?'disabled':''} class="ghost-link ${x.disabled?'danger-text':''}">${x.disabled?'Разблокировать':'Заблокировать'}</button></td></tr>`).join('')}</tbody></table></div>`;
    if(tab==='categories')body=`<div class="admin-title"><h2>Категории товаров</h2><button class="btn primary" data-action="newcategory">+ Категория</button></div><div class="paper table-scroll"><table class="admin-table"><thead><tr><th>Категория</th><th>Адрес</th><th>Товаров</th><th></th></tr></thead><tbody>${data.categories.map(c=>`<tr><td>${esc(c.emoji)} ${esc(c.name)}</td><td>${esc(c.slug)}</td><td>${data.products.filter(p=>p.categoryId===c.id).length}</td><td><button class="ghost-link" data-action="editcategory" data-id="${c.id}">Редактировать</button></td></tr>`).join('')}</tbody></table></div>`;
    if(tab==='audit')body=`<div class="admin-title"><h2>Журнал действий</h2><p>Последние изменения текущего сеанса.</p></div><div class="paper table-scroll"><table class="admin-table"><thead><tr><th>Когда</th><th>Сотрудник</th><th>Действие</th><th>Объект</th></tr></thead><tbody>${auditEvents.map(x=>`<tr><td>${new Date(x.created_at*1000).toLocaleString('ru-RU')}</td><td>${esc(x.actor)}</td><td>${esc(x.action)}</td><td>${esc(x.entity)} №${esc(x.entity_id)}</td></tr>`).join('')}</tbody></table></div>`;
    return adminShell('Админка магазина',body,adminTabs,'Магазин');
  }
  const editorTabs=[{id:'products',label:'Данные товаров',icon:'▦'},{id:'pages',label:'Статьи',icon:'✎'},{id:'hero',label:'Баннер',icon:'✳'},{id:'collections',label:'Подборки',icon:'◈'}];
  function editor(){if(!canEdit())return permissionMessage();const tab=state.editorTab;let body='';
    if(tab==='products')body=`<div class="admin-title"><div><h2>Контент каталога (${data.products.length})</h2><p>Названия, описания, изображения и карточки товаров. Цены, остатки и заказы доступны только администратору.</p></div></div><div class="paper table-scroll"><table class="admin-table"><thead><tr><th>Товар</th><th>Категория</th><th>Состояние контента</th><th></th></tr></thead><tbody>${data.products.map(p=>`<tr><td><div class="table-product"><img src="${img(p.image)}" alt=""><div><b>${esc(p.name)}</b><small>${esc(p.sku)}</small></div></div></td><td>${esc(category(p.categoryId)?.name)}</td><td>${p.description?'Описание есть':'Нужно описание'}</td><td><button class="ghost-link" data-action="editcontent" data-id="${p.id}">Редактировать карточку</button></td></tr>`).join('')}</tbody></table></div>`;
    if(tab==='pages')body=`<div class="admin-title"><h2>Статьи (${staffArticles.length})</h2><button data-action="newarticle" class="btn primary">+ Новая статья</button></div><div class="editor-articles">${staffArticles.map(a=>`<div class="editor-article paper"><img src="${img(a.image)}" alt=""><div><span class="eyebrow">${a.published?'● ОПУБЛИКОВАНО':'○ ЧЕРНОВИК'}</span><h3>${esc(a.title)}</h3><p>${esc(a.excerpt)}</p><div><button class="ghost-link" data-action="editarticle" data-id="${a.id}">Редактировать</button><button class="ghost-link danger-text" data-action="deletearticle" data-id="${a.id}">Удалить</button></div></div></div>`).join('')}</div>`;
    if(tab==='hero')body=`<div class="admin-title"><h2>Главный баннер</h2><p>Изменения видны в текущем сеансе.</p></div><form class="paper form-stack" data-form="hero"><label>Надпись<input name="eyebrow" value="${esc(data.hero.eyebrow)}" maxlength="90" required></label><label>Заголовок<input name="title" value="${esc(data.hero.title)}" maxlength="100" required></label><label>Описание<textarea name="description" rows="4" maxlength="320" required>${esc(data.hero.description)}</textarea></label><label>Кнопка<input name="button" maxlength="55" required value="${esc(data.hero.button)}"></label><button type="submit" class="btn primary">Опубликовать изменения</button></form>`;
    if(tab==='collections')body=`<div class="admin-title"><h2>Подборки на главной</h2></div><div class="collection-edit">${data.collections.map((c,i)=>`<form class="paper form-stack" data-form="collection" data-index="${i}"><h3>Подборка ${i+1}</h3><label>Название<input name="title" value="${esc(c.title)}" maxlength="80" required></label><label>Подпись<input name="subtitle" value="${esc(c.subtitle)}" maxlength="100" required></label><label>Эмодзи<input name="emoji" value="${esc(c.emoji)}" maxlength="8" required></label><label>Категория<select name="category">${data.categories.map(k=>`<option value="${esc(k.slug)}" ${c.category===k.slug?'selected':''}>${esc(k.name)}</option>`).join('')}</select></label><button class="btn outline" type="submit">Сохранить</button></form>`).join('')}</div>`;
    return adminShell('Контент-студия',body,editorTabs,'Контент');
  }
  function help(){return `<main class="wrap page-space"><div class="page-heading"><div><span class="eyebrow">О ПРОЕКТЕ</span><h1>Как устроен магазин</h1><p>Демонстрация интерфейса магазина. Серверный проект FastAPI и SQLite находится отдельно в репозитории.</p></div></div><div class="paper form-stack"><h2>Что работает?</h2><p>Выбор учебных ролей, каталог, корзина, личный кабинет, заказы, админка и контент-студия. Никаких реальных аккаунтов и платежей; изменения временные.</p><h3>Как разместить через GitHub?</h3><p>GitHub хранит код. Для настоящей регистрации, заказов и базы нужен хостинг с поддержкой Python и постоянного хранилища данных. На GitHub Pages можно разместить только статичную витрину.</p><h3>Можно ли совершать реальные покупки?</h3><p>Пока нет. Нет эквайринга, фискальных чеков, юридических данных продавца и доставки. Заказы являются учебными и не отправляются на сервер.</p><a href="#/login" class="btn primary">Перейти к входу →</a></div></main>`}

    function overlay(body){let el=document.getElementById('dialog-root');if(!el){el=document.createElement('div');el.id='dialog-root';document.body.append(el)}el.innerHTML=`<div class="modal-backdrop" data-action="close-modal"><div class="modal paper" role="dialog" aria-modal="true" aria-label="Редактор" data-noclose="1"><button class="modal-x" data-action="close-modal" aria-label="Закрыть">×</button>${body}</div></div>`;el.querySelector('input,textarea,select,button')?.focus();}
  function closeOverlay(){const root=document.getElementById('dialog-root');if(root)root.innerHTML=''}
  function productDialog(id){const p=id?product(id):null;overlay(`<form data-form="product" class="form-stack"><h2>${p?'Редактировать товар':'Новый товар'}</h2><input type="hidden" name="id" value="${p?.id||''}"><label>Название<input name="name" required maxlength="130" value="${esc(p?.name||'')}"></label><label>Артикул<input name="sku" required maxlength="30" value="${esc(p?.sku||'LL-'+Math.floor(2000+Math.random()*7000))}"></label><label>Категория<select name="categoryId">${data.categories.map(c=>`<option value="${c.id}" ${p?.categoryId===c.id?'selected':''}>${esc(c.name)}</option>`).join('')}</select></label><div class="fields-2"><label>Цена, ₽<input name="price" type="number" min="0" max="999999" step="1" required value="${p?.price??100}"></label><label>Остаток<input name="stock" type="number" min="0" max="999999" step="1" required value="${p?.stock??20}"></label></div><label>Описание<textarea name="description" rows="3" maxlength="600">${esc(p?.description||'')}</textarea></label><label>Иллюстрация<select name="image">${images.map(n=>`<option value="${n}" ${p?.image===n?'selected':''}>${n}</option>`).join('')}</select></label><label>Ярлык<input name="badge" maxlength="25" value="${esc(p?.badge||'Новинка')}"></label><label class="checkbox-line"><input type="checkbox" name="featured" ${p?.featured?'checked':''}> Показывать в подборке главной</label><button class="btn primary" type="submit">Сохранить товар</button></form>`)}
  function articleDialog(id){let a=id?staffArticles.find(x=>x.id===Number(id)):null;overlay(`<form data-form="article" class="form-stack"><h2>${a?'Редактировать статью':'Новая статья'}</h2><input type="hidden" name="id" value="${a?.id||''}"><label>Заголовок<input required name="title" maxlength="120" value="${esc(a?.title||'')}"></label><label>Короткое описание<input required name="excerpt" maxlength="200" value="${esc(a?.excerpt||'')}"></label><label>Текст статьи<textarea name="body" rows="8" maxlength="12000" required>${esc(a?.body||'')}</textarea></label><label>Иллюстрация<select name="image">${images.map(n=>`<option value="${n}" ${a?.image===n?'selected':''}>${n}</option>`).join('')}</select></label><label class="checkbox-line"><input type="checkbox" name="published" ${a?.published?'checked':''}> Опубликовать статью</label><button type="submit" class="btn primary">Сохранить статью</button></form>`)}
  function contentDialog(id){const p=product(id);if(!p)return;overlay(`<form data-form="productcontent" class="form-stack"><h2>Контент карточки товара</h2><p class="muted">Редактор может изменить тексты и изображение, но не цену, наличие или артикул.</p><input type="hidden" name="id" value="${p.id}"><label>Название<input name="name" required minlength="2" maxlength="130" value="${esc(p.name)}"></label><label>Описание<textarea name="description" maxlength="800" rows="5">${esc(p.description)}</textarea></label><label>Иллюстрация<select name="image">${images.map(i=>`<option value="${i}" ${i===p.image?'selected':''}>${i}</option>`).join('')}</select></label><label>Метка<input name="badge" maxlength="25" value="${esc(p.badge||'')}"></label><label class="checkbox-line"><input type="checkbox" name="featured" ${p.featured?'checked':''}> На главной</label><button class="btn primary" type="submit">Сохранить контент</button></form>`)}
  function categoryDialog(id){const c=data.categories.find(x=>x.id===id);overlay(`<form class="form-stack" data-form="category"><h2>${c?'Редактирование категории':'Новая категория'}</h2><input name="id" type="hidden" value="${c?.id||''}">${c?`<p class="muted">URL категории: ${esc(c.slug)}</p>`:`<label>Адрес (латиница, дефисы)<input name="slug" required minlength="2" maxlength="55" pattern="[a-z0-9\\-]+" placeholder="sketchbooks"></label>`}<label>Название<input required name="name" maxlength="65" value="${esc(c?.name||'')}"></label><label>Эмодзи<input required name="emoji" maxlength="8" value="${esc(c?.emoji||'📘')}"></label><label>Цвет категории (#HEX)<input required name="color" maxlength="20" value="${esc(c?.color||'#e4e2fa')}"></label><button class="btn primary" type="submit">Сохранить категорию</button></form>`)}
  function staffDialog(){toast('Настоящие аккаунты создаются только в серверной версии.');}
  function render(){if(!data)return;const route=getRoute();let content;
    switch(route.path){case '/':content=home();break;case '/catalog':content=catalog();break;case '/product':content=detail();break;case '/favorites':content=favorites();break;case '/cart':content=cartPage();break;case '/checkout':content=checkout();break;case '/login':content=authPage('login');break;case '/register':content=authPage('register');break;case '/account':case '/profile':content=profile();break;case '/articles':content=articles();break;case '/article':content=article();break;case '/admin':content=admin();break;case '/editor':content=editor();break;case '/help':content=help();break;default:content=`<main class="wrap page-space">${empty('✳','Такой страницы нет','Вернитесь на главную.','На главную','/')}</main>`;}
    app.innerHTML=header()+content+footer();document.title='Лист & Линия · '+(app.querySelector('main h1')?.textContent||'Магазин');closeOverlay();
  }

    function refresh(keepScroll=false){let y=window.scrollY;saveState();render();if(keepScroll)window.scrollTo(0,y);else window.scrollTo(0,0)}
  function setQty(id,qty){let p=product(id);if(!p)return;qty=Math.max(0,Math.min(99,Math.round(safeNumber(qty))));if(qty===0)delete state.cart[id];else state.cart[id]=qty;refresh(true)}
  async function handleAction(btn){
    const act=btn.dataset.action,id=Number(btn.dataset.id),section=btn.dataset.section,tab=btn.dataset.tab;
    try{
      if(act==='add'){setQty(id,(state.cart[id]||0)+1);toast('Добавлено в корзину');return}
      if(act==='favorite'){const was=state.favorites.includes(id);if(viewer)await api('account/favorites/'+id,{method:was?'DELETE':'PUT',body:'{}'});state.favorites=was?state.favorites.filter(x=>x!==id):[...state.favorites,id];refresh(true);toast('Избранное обновлено');return}
      if(act==='increase'||act==='decrease'){setQty(id,(state.cart[id]||0)+(act==='increase'?1:-1));return}
      if(act==='remove'){setQty(id,0);return}
      if(act==='clearcart'){if(confirm('Очистить корзину?')){state.cart={};refresh(true)}return}
      if(act==='tab'){if(section==='admin')state.adminTab=tab;else state.editorTab=tab;refresh(true);return}
      if(act==='close-modal'){closeOverlay();return}
      if(act==='newstaff'){staffDialog();return}
      if(act==='newcategory'||act==='editcategory'){categoryDialog(act==='editcategory'?id:null);return}
      if(act==='editcontent'){contentDialog(id);return}
      if(act==='removeaddress'){if(confirm('Удалить сохранённый адрес?')){await api('account/addresses/'+id,{method:'DELETE',body:'{}'});await reloadAll();toast('Адрес удалён')}return}
      if(act==='cancelorder'){if(confirm('Отменить заказ №'+id+'?')){await api('account/orders/'+id+'/cancel',{method:'POST',body:'{}'});await reloadAll();toast('Заказ отменён')}return}
      if(act==='toggleuser'){if(confirm('Изменить доступ к аккаунту?')){await api('admin/users/'+id+'/disabled',{method:'PATCH',body:JSON.stringify({disabled:btn.dataset.disabled==='0'})});await reloadAll();toast('Доступ пользователя обновлён')}return}
      if(act==='newproduct'||act==='editproduct'){productDialog(act==='editproduct'?id:null);return}
      if(act==='newarticle'||act==='editarticle'){articleDialog(act==='editarticle'?id:null);return}
      if(act==='deleteproduct'){if(confirm('Архивировать товар? Он исчезнет из каталога, но останется в истории заказов.')){await api('admin/products/'+id,{method:'DELETE'});await reloadAll();toast('Товар архивирован')}return}
      if(act==='deletearticle'){if(confirm('Удалить статью из базы?')){await api('editor/articles/'+id,{method:'DELETE'});await reloadAll();toast('Статья удалена')}return}
      if(act==='logout'){await api('auth/logout',{method:'POST',body:'{}'});viewer=null;csrf=null;orders=[];addresses=[];adminOrders=[];adminUsers=[];staffArticles=[];state.favorites=[];saveState();nav('/');toast('Вы вышли из аккаунта');return}
      if(act==='repeat'){const order=orders.find(o=>o.id===id);if(order){for(const i of order.items){if(product(i.id))state.cart[i.id]=(state.cart[i.id]||0)+i.qty}saveState();nav('/cart');toast('Товары снова в корзине')}return}
    }catch(err){toast(err.message)}
  }
  document.addEventListener('click',e=>{const t=e.target.closest('[data-action]');if(!t)return;if(t.dataset.action==='close-modal'&&e.target.closest('[data-noclose]')&&t.classList.contains('modal-backdrop'))return;e.preventDefault();void handleAction(t)});
  document.addEventListener('submit',async e=>{
    const form=e.target.closest('[data-form]');if(!form)return;e.preventDefault();if(!form.reportValidity())return;
    const type=form.dataset.form,fd=new FormData(form),v=k=>String(fd.get(k)||'').trim();
    const send=(path,method,obj)=>api(path,{method,body:JSON.stringify(obj)});
    const submit=form.querySelector('[type=submit]');if(submit)submit.disabled=true;
    try{
      if(type==='search'){nav('/catalog'+(v('q')?'?q='+encodeURIComponent(v('q')):document.getElementById('header-search')?.value?'?q='+encodeURIComponent(document.getElementById('header-search').value):''));return}
      if(type==='login'||type==='register'){
        if(type==='register'&&v('password')!==v('confirm'))throw Error('Пароли не совпадают');
        const payload={username:v('username')};if(type==='register'){payload.name=v('name');payload.email=v('email')}const u=await send('auth/'+type,'POST',payload);viewer=u.user;csrf=u.csrf;
        await loadPrivate();nav(canAdmin()?'/admin':canEdit()?'/editor':'/profile');toast('Вход выполнен');return;
      }
      if(type==='address'){await send('account/addresses','POST',{label:v('label'),recipient:v('recipient'),city:v('city'),details:v('details')});await reloadAll();toast('Адрес сохранён');return}
      if(type==='staff'){await send('admin/staff','POST',{name:v('name'),username:v('username'),email:v('email'),password:v('password'),role:v('role')});closeOverlay();await reloadAll();toast('Сотрудник создан');return}
      if(type==='category'){const id=Number(v('id'));await send(id?'admin/categories/'+id:'admin/categories',id?'PUT':'POST',{...(id?{}:{slug:v('slug')}),name:v('name'),emoji:v('emoji'),color:v('color')});closeOverlay();await reloadAll();toast('Категория сохранена');return}
      if(type==='productcontent'){await send('editor/products/'+Number(v('id'))+'/content','PUT',{name:v('name'),description:v('description'),image:v('image'),badge:v('badge'),featured:fd.has('featured')});closeOverlay();await reloadAll();toast('Карточка обновлена в демо');return}
      if(type==='profile'){viewer=await send('account','PATCH',{name:v('name')});render();toast('Профиль сохранён');return}
      if(type==='password'){await send('account/password','POST',{old_password:v('old_password'),new_password:v('new_password')});viewer=null;csrf=null;nav('/login');toast('Пароль изменён. Войди снова');return}
      if(type==='checkout'){
        const items=cartLines().map(({p,qty})=>({id:p.id,qty}));if(!items.length)throw Error('Корзина пуста');
        const result=await send('orders','POST',{items,person:v('person'),delivery:v('delivery'),comment:v('comment')});
        state.cart={};saveState();await reloadAll();nav('/profile');toast('Заказ №'+result.orderId+' создан в демо');return;
      }
      if(type==='hero'){await send('editor/hero','PUT',{eyebrow:v('eyebrow'),title:v('title'),description:v('description'),button:v('button')});await reloadAll();toast('Баннер обновлён в демо');return}
      if(type==='collection'){await send('editor/collections/'+(Number(form.dataset.index)+1),'PUT',{title:v('title'),subtitle:v('subtitle'),emoji:v('emoji'),category:v('category')});await reloadAll();toast('Подборка сохранена');return}
      if(type==='product'){
        const id=Number(v('id')),record={sku:v('sku'),name:v('name'),categoryId:Number(v('categoryId')),price:Number(v('price')),stock:Number(v('stock')),description:v('description'),image:v('image'),badge:v('badge'),featured:fd.has('featured')};
        await send(id?'admin/products/'+id:'admin/products',id?'PUT':'POST',record);closeOverlay();await reloadAll();toast('Товар обновлён в демо');return;
      }
      if(type==='article'){
        const id=Number(v('id'));
        const record={slug:(id?staffArticles.find(a=>a.id===id)?.slug:null)||('article-'+Date.now()),title:v('title'),excerpt:v('excerpt'),body:v('body'),image:v('image'),published:fd.has('published')};
        await send(id?'editor/articles/'+id:'editor/articles',id?'PUT':'POST',record);closeOverlay();await reloadAll();toast('Статья обновлена в демо');return;
      }
    }catch(err){toast(err.message)}finally{if(submit&&submit.isConnected)submit.disabled=false}
  });
  document.addEventListener('change',async e=>{
    const t=e.target;
    if(t.id==='sort-select'){const r=getRoute(),params=r.q;params.set('sort',t.value);nav('/catalog?'+params.toString());return}
    try{
      if(t.dataset.orderStatus){if(!confirm('Изменить статус заказа?')){await loadPrivate();render();return}await api('admin/orders/'+t.dataset.orderStatus,{method:'PATCH',body:JSON.stringify({status:t.value})});await reloadAll();toast('Статус заказа изменён');return}
      if(t.dataset.userRole){if(!confirm('Изменить права пользователя? Его текущие сессии будут завершены.')){await loadPrivate();render();return}await api('admin/users/'+t.dataset.userRole+'/role',{method:'PATCH',body:JSON.stringify({role:t.value})});await loadPrivate();render();toast('Роль изменена');return}
    }catch(err){toast(err.message);await loadPrivate();render()}
  });
  window.addEventListener('hashchange',async()=>{try{if(getRoute().path==='/admin'||getRoute().path==='/editor'||getRoute().path==='/profile'){await loadPrivate()}}catch(err){toast(err.message)}render();window.scrollTo(0,0)});
  document.addEventListener('keydown',e=>{if(e.key==='Escape')closeOverlay()});
  async function start(){try{
    await loadStore();let saved=restore(SESSION);
    if(saved&&typeof saved==='object'){
      if(saved.cart&&typeof saved.cart==='object')state.cart=saved.cart;
      if(Array.isArray(saved.favorites))state.favorites=saved.favorites;
    }
    await loadSession();render();
  }catch(err){app.innerHTML=`<main class="wrap page-space">${empty('⚠️','Не удалось подключиться к серверу','Обновите страницу. Если ошибка повторится, проверьте доступность файла data/site.json.')}<p class="muted">${esc(err.message)}</p></main>`}}
  start();
})();
