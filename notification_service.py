import json
from contextlib import asynccontextmanager

import aio_pika
import jwt
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from auth import WEB_COOKIE, jwt_secret, user_id_from_token
from subscription_events import QUEUE, rabbitmq_url

clients: dict[int, set[WebSocket]] = {}


async def notify(message: aio_pika.IncomingMessage):
    async with message.process():
        event = json.loads(message.body)
        author_id = event["author_id"]
        text = f"Пользователь с ID {event['follower_id']} подписался на вас"
        print(f"[Уведомления] Событие из RabbitMQ для пользователя с ID {author_id}", flush=True)
        for websocket in list(clients.get(author_id, ())):
            try:
                await websocket.send_text(text)
            except (WebSocketDisconnect, RuntimeError):
                continue
            print(f"[Уведомления] Отправлено через WebSocket: {text}", flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    jwt_secret()
    async with await aio_pika.connect_robust(rabbitmq_url(), timeout=3) as connection:
        channel = await connection.channel()
        queue = await channel.declare_queue(QUEUE, durable=True)
        await queue.consume(notify)
        print(f"[Уведомления] Слушаю очередь {QUEUE}", flush=True)
        yield


app = FastAPI(title="Publications Notifications", lifespan=lifespan)


@app.websocket("/notifications")
async def notifications(websocket: WebSocket):
    scheme, _, token = websocket.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        await websocket.close(code=1008)
        return
    await connect_notifications(websocket, token)


@app.websocket("/web/notifications")
async def web_notifications(websocket: WebSocket):
    protocol = websocket.headers.get("x-forwarded-proto", "http")
    host = websocket.headers.get("host")
    origin = websocket.headers.get("origin")
    token = websocket.cookies.get(WEB_COOKIE)
    if origin != f"{protocol}://{host}" or not token:
        await websocket.close(code=1008)
        return
    await connect_notifications(websocket, token)


async def connect_notifications(websocket: WebSocket, token: str):
    try:
        user_id = user_id_from_token(token)
    except (jwt.InvalidTokenError, ValueError):
        await websocket.close(code=1008)
        return

    await websocket.accept()
    connections = clients.setdefault(user_id, set())
    connections.add(websocket)
    print(f"[Уведомления] Подключился пользователь с ID {user_id}", flush=True)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        connections.remove(websocket)
        if not connections:
            del clients[user_id]


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)
