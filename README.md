# Publications

Лабораторные работы по технологиям сетевого программирования.

ЛР1 - работа с PostgreSQL через SQLAlchemy.
ЛР2 - REST API на FastAPI, JWT-авторизация и Nginx.
ЛР3 - поиск похожих постов через отдельный gRPC-сервис.
ЛР4 - уведомление автора о новом подписчике через RabbitMQ и WebSocket.

В приложении есть пользователи, посты, категории, комментарии, лайки и подписки.
Роли - пользователь, модератор и администратор. Пароли хранятся в виде хешей Argon2,
JWT действует один час.

## Запуск через Docker Compose (ЛР5)

1. Открой Docker Desktop и дождись запуска Docker Engine.
2. Используй существующий `.env` с `JWT_SECRET` длиной от 32 символов.
   Если файла ещё нет, создай его в корне проекта из PowerShell:

   ```powershell
   python -c "import secrets; print('JWT_SECRET=' + secrets.token_hex(32))" | Set-Content -Encoding ascii .env
   ```

3. Из папки проекта запусти:

   ```powershell
   docker compose up
   ```

Compose запускает PostgreSQL, RabbitMQ, API, gRPC, уведомления и Nginx.
API при запуске создаёт недостающие таблицы и категорию «Новости».
У контейнеров отдельная база в томе `postgres-data`. Локальная база из
предыдущих лабораторных остаётся доступной при обычном запуске из Windows.

- Swagger — [http://127.0.0.1:8088/docs](http://127.0.0.1:8088/docs).
- Статический файл Nginx — [http://127.0.0.1:8088/status.txt](http://127.0.0.1:8088/status.txt).
- WebSocket — `ws://127.0.0.1:8001/notifications`.
- Состояние контейнеров — `docker compose ps` или вкладка **Containers** в Docker Desktop.
- Логи обмена между сервисами — `docker compose logs -f api similarity notifications`.

Коллекции Postman настроены на Compose по адресу `http://127.0.0.1:8088`.
Для входа получи новый токен через `POST /login`.

Если порты 8088 или 8001 заняты, можно указать другие в `.env` через
`COMPOSE_HTTP_PORT` и `COMPOSE_WS_PORT`. При смене порта WebSocket обнови
адрес в клиенте. PostgreSQL, RabbitMQ и gRPC доступны по именам внутри
сети Compose, поэтому их порты в Windows освобождать не нужно.

Для демонстрации зарегистрируй двух пользователей и получи их токены через
`POST /login`. С токеном автора создай и опубликуй два поста с общим словом
в заголовке или тексте. Запрос `GET /posts/{id}/similar` покажет результат gRPC.
Затем в отдельном терминале запусти клиент из Python-окружения ЛР4:

```powershell
.\.venv\Scripts\python.exe notification_client.py
```

Вставь токен автора и отправь `PUT /subscriptions/{author_id}` с токеном
второго пользователя. Уведомление появится в терминале клиента.

Для остановки нажми Ctrl+C в терминале запуска. Команда `docker compose down`
удаляет контейнеры, сохраняя данные в томе. После изменений кода пересобери образ
командой `docker compose up --build`.

## Веб-интерфейс «Почерк» (ЛР6)

Пересобери образ командой `docker compose up --build` и открой
[Почерк](http://127.0.0.1:8088/). При первом запуске с чистой базой
зарегистрируй пользователя через `POST /register` в Swagger и войди на сайт.
На защите можно открыть ленту, выбрать рубрику, открыть статью, создать черновик,
отредактировать его и опубликовать. В разделе «Черновики» видны свои черновики.
Лента и страница статьи используют фиксированную картинку рубрики из папки
`static/pocherk/images/`. Соответствие рубрик и файлов задано в `routers/web.py`.

На чужой опубликованной статье есть кнопка «Подписаться на автора». При новой
подписке автор увидит уведомление на открытой странице сайта. Для проверки
войди под автором и читателем в разных профилях браузера.

FastAPI отдаёт готовый HTML из шаблонов Jinja2 в `templates/`. Вёрстка основана
на [учебном сайте «Почерк»](https://github.com/koshirox/web6402-simonov_ka/tree/main/lab5).
Веб-маршруты находятся в `routers/web.py` и используют существующие функции
входа, просмотра и изменения постов. JSON API доступен через Swagger по прежнему адресу.

## Запуск без Docker Compose

1. Создать базу `Publications` в PostgreSQL.
2. Создать `.env` с настройками подключения к БД и `JWT_SECRET`
   случайной строкой длиной от 32 символов.
3. В папке проекта выполнить команды.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe init_db.py
.\.venv\Scripts\python.exe main.py
```

На настроенном компьютере достаточно запустить `main.py`.
Swagger - [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Для Nginx используется `nginx.conf`. На этом компьютере он запускается отдельно.

```powershell
$nginx = "$env:LOCALAPPDATA\Publications\nginx-1.31.10"
Start-Process "$nginx\nginx.exe" -WorkingDirectory $nginx -ArgumentList '-c','C:/Projects/TCP/nginx.conf' -WindowStyle Hidden
```

Через Nginx API доступен на порту `8080`, статический файл - `/status.txt`.
Файл `static/status.txt` должен лежать в папке `html` установленного Nginx.

В новой базе сначала зарегистрировать администратора и назначить ему роль через SQL,
подставив его email.

```sql
UPDATE users SET role = 'admin' WHERE email = 'admin@example.com';
```

## Уведомления (ЛР4)

Установи зависимости из `requirements.txt`. На этом компьютере RabbitMQ
запускается в отдельном терминале:

```powershell
& "$env:LOCALAPPDATA\Publications\start-rabbitmq.cmd"
```

RabbitMQ можно запустить через Docker Desktop вместе с веб-панелью.
Для этого локальный RabbitMQ должен освободить порт `5672`.

```powershell
docker run -d --name publications-rabbitmq -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=publications -e RABBITMQ_DEFAULT_PASS=publications rabbitmq:4-management
```

Для контейнера укажи в `.env` значение
`RABBITMQ_URL=amqp://publications:publications@127.0.0.1:5672/`.
Веб-панель доступна на `http://127.0.0.1:15672/` с логином и паролем
`publications`. При повторном запуске используй `docker start publications-rabbitmq`.

Для обычной установки есть [инструкция RabbitMQ для Windows](https://www.rabbitmq.com/docs/install-windows).
Если адрес или пароль брокера отличаются, укажи `RABBITMQ_URL` в `.env`.

В трёх отдельных терминалах из папки проекта запусти:

1. `.\.venv\Scripts\python.exe main.py` — API.
2. `.\.venv\Scripts\python.exe notification_service.py` — сервис уведомлений.
3. `.\.venv\Scripts\python.exe notification_client.py` — клиент.

В Postman возьми `access_token` автора из `POST /login` и вставь его в клиент.
Затем с токеном **другого пользователя** сделай `PUT /subscriptions/{author_id}`.
Postman покажет `204`, клиент покажет уведомление, а в терминалах API и сервиса
будет видно прохождение сообщения через очередь. Если подписка уже есть, сначала
выполни `DELETE /subscriptions/{author_id}`.

Уведомления приходят только подключённым клиентам. Если RabbitMQ выключен,
подписка всё равно сохраняется, а API пишет в консоль, что событие не отправлено.
