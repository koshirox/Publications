import asyncio
from getpass import getpass

from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException


async def listen(token: str):
    async with connect(
        "ws://127.0.0.1:8001/notifications",
        additional_headers={"Authorization": f"Bearer {token}"},
    ) as websocket:
        print("Подключились. Ждём уведомлений. Выход — Ctrl+C.", flush=True)
        async for message in websocket:
            print(message, flush=True)


if __name__ == "__main__":
    token = getpass("Вставьте access_token автора: ").strip()
    try:
        asyncio.run(listen(token))
    except KeyboardInterrupt:
        pass
    except (OSError, TimeoutError, WebSocketException):
        print("Проверьте, что сервис уведомлений запущен и JWT автора действителен.")
