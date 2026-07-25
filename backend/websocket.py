from fastapi import WebSocket
import json


class ConnectionManager:
    def __init__(self):
        self.active_connections: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)

    async def broadcast(self, message: dict):
        data = json.dumps(message, ensure_ascii=False)
        dead: list[WebSocket] = []
        for connection in self.active_connections:
            try:
                await connection.send_text(data)
            except Exception:
                dead.append(connection)
        for conn in dead:
            self.active_connections.discard(conn)

    async def send_to(self, websocket: WebSocket, message: dict):
        data = json.dumps(message, ensure_ascii=False)
        try:
            await websocket.send_text(data)
        except Exception:
            self.disconnect(websocket)


manager = ConnectionManager()
