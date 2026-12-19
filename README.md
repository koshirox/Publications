# Publications

Лабораторные работы по технологиям сетевого программирования.

ЛР1 - работа с PostgreSQL через SQLAlchemy.
ЛР2 - REST API на FastAPI, JWT-авторизация и Nginx.
ЛР3 - поиск похожих постов через отдельный gRPC-сервис.
ЛР4 - уведомление автора о новом подписчике через RabbitMQ и WebSocket.

В приложении есть пользователи, посты, категории, комментарии, лайки и подписки.
Роли - пользователь, модератор и администратор. Пароли хранятся в виде хешей Argon2,
JWT действует один час.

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
