BEGIN TRANSACTION;
CREATE TABLE addresses (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 label TEXT NOT NULL, recipient TEXT NOT NULL, city TEXT NOT NULL, details TEXT NOT NULL,
 created_at INTEGER NOT NULL);
CREATE TABLE articles (
 id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE, title TEXT NOT NULL, excerpt TEXT NOT NULL DEFAULT '',
 body TEXT NOT NULL DEFAULT '', image TEXT NOT NULL DEFAULT 'notebook', published INTEGER NOT NULL DEFAULT 0);
INSERT INTO "articles" VALUES(3,'kontakty','Контакты','Связь с магазином и информация о проекте','«Лист & Линия» — учебный интернет-магазин канцтоваров.

Для коммерческой эксплуатации необходимо добавить реальные реквизиты, адрес и контактные данные.','notebook',1);
INSERT INTO "articles" VALUES(4,'kak-vybrat-tetrad','Как выбрать тетрадь для учёбы','Клетка, линейка, точка: что подходит для разных задач','Для математики и расчётов обычно удобнее клетка: она помогает аккуратно записывать формулы и строить таблицы.

Линейка подходит для конспектов и текстовых записей. А точка — универсальный выбор для планеров, схем и скетчей.

Обратите внимание на плотность бумаги, формат и переплёт. Для ежедневной носки удобно А5, а для больших рисунков и схем — А4.','planner',1);
INSERT INTO "articles" VALUES(5,'rabochee-mesto','Рабочее место без лишнего','Пять полезных вещей для спокойной и организованной работы','Начните с чистой поверхности и определите место для вещей, которыми пользуетесь ежедневно.

Органайзер поможет собрать ручки, карандаши и маркеры. Блок стикеров — быстро записать важное. Папка — убрать документы, которые не нужны прямо сейчас.

Достаточно нескольких удобных предметов, чтобы стол оставался свободным и приятным для работы.','planner',1);
INSERT INTO "articles" VALUES(6,'planirovanie-nedeli','Планирование недели: с чего начать','Небольшой гид по планерам и спискам задач','Запишите три главные задачи на неделю, а затем распределите их по дням.

Оставьте свободное время на неожиданности и не пытайтесь заполнить каждую минуту. Отмечайте завершённые дела — это помогает замечать прогресс.

Недатированный планер особенно удобен, если вы ведёте записи не каждый день.','planner',1);
INSERT INTO "articles" VALUES(7,'risovanie-materialy','Начинаем рисовать: базовый набор','Что пригодится для первых скетчей','Необязательно покупать сразу много материалов. Начните со скетчбука, пары простых карандашей, ластика и набора цветных карандашей.

Для сухих материалов подойдёт бумага средней плотности. Для маркеров стоит проверить, не просвечивает ли чернила на обратную сторону.

Попробуйте нарисовать один небольшой предмет каждый день — регулярность важнее идеального результата.','planner',1);
INSERT INTO "articles" VALUES(8,'idei-dlya-podarkov','Маленькие подарки для больших идей','Наборы канцелярии для учёбы, работы и творчества','Соберите тематический набор: тетрадь и красивые ручки для любителя записей, скетчбук и карандаши для творческого человека или планер и стикеры для тех, кто любит планирование.

Подбирайте предметы по привычкам и интересам, а не только по внешнему виду. Небольшая записка сделает подарок личным.','planner',1);
INSERT INTO "articles" VALUES(9,'bumaga-dlya-pechati','Бумага для домашнего и офисного принтера','Форматы, плотность и несколько полезных советов','Для большинства повседневных документов подходит офисная бумага формата А4 плотностью 80 г/м².

Если часто печатаете с двух сторон, выбирайте бумагу с хорошей непрозрачностью. Для открыток и открыток для рисования понадобится более плотная основа.

Храните пачки горизонтально, в сухом помещении, чтобы листы не деформировались.','planner',1);
INSERT INTO "articles" VALUES(10,'sobiraem-penal','Собираем удобный пенал к учёбе','Небольшой список без лишних покупок','Для базового набора пригодятся две-три ручки, простой карандаш, ластик, точилка, небольшая линейка и один маркер.

Если учитесь на художественном направлении, отдельно добавьте набор цветных карандашей и материалы для скетчей.

Перед покупкой проверьте, что уже есть дома: это помогает избегать ненужных трат.','planner',1);
INSERT INTO "articles" VALUES(11,'markery-dlya-zametok','Как удобно выделять главное маркерами','Метод цветовых меток для конспектов','Выберите не больше трёх-четырёх цветов и закрепите за каждым значение. Например: определения, примеры, задания и сроки.

Сначала прочитайте абзац полностью, а затем подчеркните только ключевую часть.

Тестируйте маркер на незаметном месте: некоторые чернила могут просвечивать через тонкую бумагу.','planner',1);
INSERT INTO "articles" VALUES(12,'hranenie-dokumentov','Организация документов дома и в офисе','Простая система папок и меток','Разделите документы на несколько групп: текущие дела, долгосрочное хранение и архив.

Папки разного цвета помогают находить нужную группу быстрее. На корешке подпишите назначение и дату.

Раз в месяц просматривайте текущие папки, убирайте устаревшие копии и берегите важные оригиналы.','planner',1);
CREATE TABLE audit_log (
 id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id INTEGER REFERENCES users(id), action TEXT NOT NULL,
 entity TEXT NOT NULL, entity_id TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE categories (
 id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL, emoji TEXT NOT NULL, color TEXT NOT NULL);
INSERT INTO "categories" VALUES(1,'paper','Бумага и тетради','📒','#efe8ff');
INSERT INTO "categories" VALUES(2,'writing','Ручки и карандаши','✏️','#ffefe3');
INSERT INTO "categories" VALUES(3,'art','Для творчества','🎨','#e5f5ed');
INSERT INTO "categories" VALUES(4,'office','Для офиса','📎','#e5efff');
INSERT INTO "categories" VALUES(5,'school','Для школы','🎒','#fff2d9');
INSERT INTO "categories" VALUES(6,'storage','Папки и хранение','🗂️','#ffe9f0');
CREATE TABLE collections (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, subtitle TEXT NOT NULL, emoji TEXT NOT NULL, category TEXT NOT NULL);
INSERT INTO "collections" VALUES(1,'Учёба в удовольствие','Всё для ярких конспектов','🎒','school');
INSERT INTO "collections" VALUES(2,'Рабочее вдохновение','Для идей и продуктивных дней','🖇️','office');
INSERT INTO "collections" VALUES(3,'Творить каждый день','Маркеры, скетчбуки и красота','🎨','art');
CREATE TABLE favorites (
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
 created_at INTEGER NOT NULL, PRIMARY KEY(user_id, product_id));
CREATE TABLE order_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
 actor_id INTEGER REFERENCES users(id), status TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE order_items (
 id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
 product_id INTEGER NOT NULL REFERENCES products(id), name_snapshot TEXT NOT NULL,
 price_kopeks INTEGER NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0));
CREATE TABLE orders (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id), person TEXT NOT NULL,
 delivery TEXT NOT NULL, comment TEXT NOT NULL DEFAULT '', total_kopeks INTEGER NOT NULL,
 status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','processing','shipped','cancelled')),
 created_at INTEGER NOT NULL);
CREATE TABLE products (
 id INTEGER PRIMARY KEY AUTOINCREMENT, sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
 category_id INTEGER NOT NULL REFERENCES categories(id), price_kopeks INTEGER NOT NULL CHECK(price_kopeks>=0),
 old_price_kopeks INTEGER, image TEXT NOT NULL, badge TEXT NOT NULL DEFAULT '', featured INTEGER NOT NULL DEFAULT 0,
 stock INTEGER NOT NULL CHECK(stock>=0), active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)));
INSERT INTO "products" VALUES(1,'LL-1001','Тетрадь А5 «Точка», 48 листов','Тетрадь в точку с плотной обложкой. Подходит для конспектов, планирования и скетчей.',1,8900,12900,'notebook','−31%',1,140,1);
INSERT INTO "products" VALUES(2,'LL-1002','Набор гелевых ручек, 6 цветов','Шесть гелевых ручек с плавным письмом и насыщенными оттенками.',2,24900,32900,'pens','Хит',1,65,1);
INSERT INTO "products" VALUES(3,'LL-1003','Планер «Мои планы» на неделю','Недатированный планер для учебы и работы. Разделы для целей, задач и заметок.',1,44900,NULL,'planner','Новинка',1,35,1);
INSERT INTO "products" VALUES(4,'LL-1004','Маркеры пастельные, набор 6 шт.','Мягкие пастельные оттенки для выделения важных строк в конспектах.',2,42900,49900,'markers','−14%',1,26,1);
INSERT INTO "products" VALUES(5,'LL-1005','Скетчбук A4, бумага 160 г/м²','Плотная бумага для карандаша, линера и сухих художественных материалов.',3,54900,NULL,'sketchbook','',1,47,1);
INSERT INTO "products" VALUES(6,'LL-1006','Бумага офисная A4, 500 листов','Белая бумага для ежедневной печати в офисе и дома.',4,39900,44900,'paper','Выгодно',1,118,1);
INSERT INTO "products" VALUES(7,'LL-1007','Стикеры «Солнечный день», 100 шт.','Самоклеящиеся заметки для страниц книг и важных напоминаний.',1,11900,NULL,'sticky','',1,150,1);
INSERT INTO "products" VALUES(8,'LL-1008','Органайзер для стола, металл','Универсальная подставка для ручек, карандашей, мелочей и заметок.',4,69900,89900,'organizer','−22%',1,20,1);
INSERT INTO "products" VALUES(9,'LL-1009','Карандаши цветные, 24 цвета','Набор цветных карандашей для школьных и творческих работ.',3,35900,NULL,'pencils','',0,60,1);
INSERT INTO "products" VALUES(10,'LL-1010','Папка для документов A4','Прочная папка с удобным закрыванием для хранения важных бумаг.',6,17900,NULL,'folder','',0,92,1);
INSERT INTO "products" VALUES(11,'LL-1011','Ластики цветные, набор 3 шт.','Мягкие ластики для графитного карандаша, не повреждают бумагу.',5,9900,12900,'erasers','−23%',0,70,1);
INSERT INTO "products" VALUES(12,'LL-1012','Клей-карандаш, 21 г','Клей для бумаги и картона. Подходит для школьного пенала.',5,9500,NULL,'glue','',0,70,1);
INSERT INTO "products" VALUES(13,'LL-1013','Ножницы с закруглёнными концами','Ножницы для школьных и творческих проектов, удобные ручки.',5,14900,NULL,'scissors','',0,45,1);
INSERT INTO "products" VALUES(14,'LL-1014','Ручка шариковая, синяя','Повседневная шариковая ручка с мягким ходом письма.',2,4900,NULL,'pen','',0,210,1);
INSERT INTO "products" VALUES(15,'LL-1015','Альбом для рисования А4, 40 л.','Бумага для рисования карандашами, фломастерами и красками.',3,15900,19900,'album','−20%',0,45,1);
INSERT INTO "products" VALUES(16,'LL-1016','Набор наклеек для ежедневника','Наклейки для планирования, оформления и яркого настроения.',1,13900,NULL,'stickers','Новинка',0,105,1);
INSERT INTO "products" VALUES(17,'LL-1017','Тетрадь А5 «Линия», 96 листов','Тетрадь в линейку для длинных конспектов и заметок.',1,15900,NULL,'notebook','',0,52,1);
INSERT INTO "products" VALUES(18,'LL-1018','Набор гелевых ручек, 12 цветов','Цветные гелевые ручки для записей, скетчей и оформления ежедневника.',2,42900,NULL,'pens','Набор',0,37,1);
INSERT INTO "products" VALUES(19,'LL-1019','Маркеры для выделения, 4 цвета','Четыре нежных оттенка для учебных и рабочих материалов.',2,29900,34900,'markers','−14%',0,51,1);
INSERT INTO "products" VALUES(20,'LL-1020','Скетчбук A5, 80 листов','Компактный скетчбук для рисунков и быстрых зарисовок.',3,38900,NULL,'sketchbook','',0,42,1);
INSERT INTO "products" VALUES(21,'LL-1021','Настольный планер на месяц','Планер для рабочего стола, который помогает видеть задачи месяца целиком.',4,52900,NULL,'planner','Новинка',0,36,1);
INSERT INTO "products" VALUES(22,'LL-1022','Папка с кнопкой A4','Лёгкая папка для хранения распечаток, справок и документов.',6,12900,NULL,'folder','',0,90,1);
INSERT INTO "products" VALUES(23,'LL-1023','Стикеры для заметок, 200 листов','Клейкие листки для заметок и маркировки страниц.',1,18900,NULL,'sticky','',0,74,1);
INSERT INTO "products" VALUES(24,'LL-1024','Альбом для рисования A4, 20 листов','Альбом для уроков рисования и первых творческих опытов.',3,11900,NULL,'album','',0,64,1);
CREATE TABLE sessions (
 token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 csrf_hash TEXT NOT NULL, expires_at INTEGER NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT INTO "settings" VALUES('hero','{"eyebrow": "Твой день начинается с идей", "title": "Делаем обычные дни ярче.", "description": "Тетради, ручки и маленькие находки для больших планов. Выбирай, вдохновляйся и собирай свою идеальную канцелярию.", "button": "Выбрать канцтовары"}');
INSERT INTO "settings" VALUES('brand','{"name": "Лист & Линия", "tagline": "канцелярия с характером"}');
CREATE TABLE users (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL COLLATE NOCASE UNIQUE,
 password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'customer' CHECK(role IN ('customer','editor','admin')),
 created_at INTEGER NOT NULL, disabled INTEGER NOT NULL DEFAULT 0 CHECK(disabled IN (0,1)), username TEXT);
CREATE INDEX sessions_user ON sessions(user_id);
CREATE INDEX orders_user_idx ON orders(user_id,created_at DESC);
CREATE INDEX addresses_user ON addresses(user_id);
CREATE UNIQUE INDEX users_login_unique ON users(username COLLATE NOCASE);
CREATE TRIGGER users_login_required_insert BEFORE INSERT ON users
WHEN NEW.username IS NULL OR length(trim(NEW.username)) = 0
BEGIN SELECT RAISE(ABORT, 'username required'); END;
CREATE TRIGGER users_login_required_update BEFORE UPDATE OF username ON users
WHEN NEW.username IS NULL OR length(trim(NEW.username)) = 0
BEGIN SELECT RAISE(ABORT, 'username required'); END;
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('products',24);
INSERT INTO "sqlite_sequence" VALUES('articles',12);
COMMIT;
