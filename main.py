import asyncio
import logging
import signal
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Set, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates


logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("ws-server")


app = FastAPI(title="FastAPI WebSocket with Graceful Shutdown")

BASE_DIR = Path(__file__).parent
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


class ConnectionManager:
    def __init__(self):
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket):
        async with self._lock:
            self._connections.add(websocket)
        logger.info("Client connected. Active: %d", await self.count())

    async def disconnect(self, websocket: WebSocket):
        async with self._lock:
            self._connections.discard(websocket)
        logger.info("Client disconnected. Active: %d", await self.count())

    async def count(self) -> int:
        async with self._lock:
            return len(self._connections)

    async def broadcast(self, message: str):
        async with self._lock:
            conns = list(self._connections)

        to_remove = []
        for ws in conns:
            try:
                await ws.send_text(message)
            except Exception:
                to_remove.append(ws)

        if to_remove:
            async with self._lock:
                for ws in to_remove:
                    self._connections.discard(ws)


manager = ConnectionManager()


_broadcaster_task: Optional[asyncio.Task] = None
SHUTDOWN_FORCE_TIMEOUT = 30 * 60  # 30 minutes

async def _broadcaster():
    seq = 0
    try:
        while True:
            seq += 1
            message = {
                "type": "test_notification",
                "seq": seq,
                "time": datetime.utcnow().isoformat() + "Z",
            }
            await manager.broadcast(str(message))
            await asyncio.sleep(10)
    except asyncio.CancelledError:
        raise


shutdown_requested = False
shutdown_start_time = None

def _handle_signal():
    """Trigger shutdown."""
    global shutdown_requested, shutdown_start_time
    if not shutdown_requested:
        shutdown_requested = True
        shutdown_start_time = time.time()
        logger.warning("Shutdown signal received → waiting for clients...")


@app.on_event("startup")
async def startup_event():
    global _broadcaster_task

    loop = asyncio.get_event_loop()
    loop.add_signal_handler(signal.SIGTERM, _handle_signal)
    loop.add_signal_handler(signal.SIGINT, _handle_signal)

    _broadcaster_task = loop.create_task(_broadcaster())
    logger.info("Broadcaster started")


@app.on_event("shutdown")
async def shutdown_event():
    global _broadcaster_task

    if _broadcaster_task:
        _broadcaster_task.cancel()
        try:
            await _broadcaster_task
        except asyncio.CancelledError:
            pass

    logger.info("Shutdown: waiting for clients to disconnect or timeout")

    start = time.time()
    deadline = start + SHUTDOWN_FORCE_TIMEOUT

    while True:
        count = await manager.count()
        now = time.time()

        remaining = max(0, int(deadline - now))
        logger.info("Shutdown progress → %d clients | time left: %s",
                    count, _format_seconds(remaining))

        if count == 0:
            logger.info("All clients disconnected → shutting down.")
            break

        if now >= deadline:
            logger.warning("Timeout reached → force shutdown.")
            break

        await asyncio.sleep(5)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    await manager.connect(websocket)

    try:
        while True:
            data = await websocket.receive_text()
            await manager.broadcast(f"[client] {data}")

    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception:
        await manager.disconnect(websocket)


@app.get("/", response_class=HTMLResponse)
async def test_page(request: Request):
    return templates.TemplateResponse("ws_test.html", {"request": request})


def _format_seconds(seconds: int) -> str:
    return str(timedelta(seconds=max(0, seconds)))
