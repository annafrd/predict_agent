"""FastAPI backend for the prediction agent dashboard."""
import asyncio
import json
import threading
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from core.agent.orchestrator import AgentOrchestrator
from core.utils.config import load_config

app = FastAPI(title="Prediction Agent Dashboard")


class ConnectionManager:
    """Manages WebSocket connections for realtime log streaming."""

    def __init__(self):
        self.active_connections: list[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        async with self._lock:
            self.active_connections.append(websocket)

    async def disconnect(self, websocket: WebSocket):
        async with self._lock:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        """Broadcast a message to all connected clients."""
        async with self._lock:
            disconnected = []
            for connection in self.active_connections:
                try:
                    await connection.send_json(message)
                except Exception:
                    disconnected.append(connection)
            for conn in disconnected:
                if conn in self.active_connections:
                    self.active_connections.remove(conn)


ws_manager = ConnectionManager()

# Text log buffer for storing log messages
text_logs: list[dict] = []
_text_logs_lock = threading.Lock()
_text_log_id = 0
MAX_TEXT_LOGS = 500

# Main event loop reference for broadcasting from threads
_main_loop: Optional[asyncio.AbstractEventLoop] = None

# Initialization state
_initializing = False
_init_error: Optional[str] = None


@app.on_event("startup")
async def startup_event():
    """Capture the main event loop on startup."""
    global _main_loop
    _main_loop = asyncio.get_running_loop()


def add_text_log(level: str, message: str):
    """Add a text log entry and broadcast it."""
    global _text_log_id
    from datetime import datetime

    with _text_logs_lock:
        _text_log_id += 1
        entry = {
            "id": _text_log_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": level,
            "message": message,
        }
        text_logs.append(entry)
        # Keep only the last N logs
        if len(text_logs) > MAX_TEXT_LOGS:
            text_logs.pop(0)

    # Broadcast to WebSocket clients using the main event loop
    if _main_loop:
        asyncio.run_coroutine_threadsafe(broadcast_text_log(entry), _main_loop)


# CORS for React dev server and production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins (frontend served from same server in prod)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
orchestrator: Optional[AgentOrchestrator] = None
loop_thread: Optional[threading.Thread] = None
_lock = threading.Lock()


class LoopConfig(BaseModel):
    """Configuration for starting the loop."""
    cycles: int = 0  # 0 = indefinite
    interval: int = 60


class InitConfig(BaseModel):
    """Configuration for initialization."""
    skip_historical: bool = False


# --- API Endpoints ---

@app.post("/api/initialize")
async def initialize(config: InitConfig = InitConfig()):
    """Initialize the agent (load models, fetch historical data)."""
    global orchestrator, _initializing, _init_error

    with _lock:
        if _initializing:
            return {"status": "initializing", "message": "Initialization already in progress"}

        if orchestrator is not None:
            return {"status": "already_initialized", "message": "Agent already initialized"}

        _initializing = True
        _init_error = None

        def do_init():
            global orchestrator, _initializing, _init_error
            try:
                cfg = load_config()
                orch = AgentOrchestrator(config=cfg)
                # Set up log callback to capture text logs
                orch.set_log_callback(add_text_log)
                orch.initialize(fetch_historical=not config.skip_historical)
                orchestrator = orch
            except Exception as e:
                _init_error = str(e)
                add_text_log("error", f"Initialization failed: {e}")
            finally:
                _initializing = False
                # Broadcast status update
                if _main_loop:
                    status = get_current_status()
                    asyncio.run_coroutine_threadsafe(broadcast_status(status), _main_loop)

        init_thread = threading.Thread(target=do_init, daemon=True)
        init_thread.start()

        return {"status": "initializing", "message": "Initialization started"}


def get_current_status() -> dict:
    """Get current agent status as a dict."""
    if orchestrator is None:
        return {
            "initialized": False,
            "initializing": _initializing,
            "init_error": _init_error,
            "running": False,
            "buffer_size": 0,
            "buffer_ready": False,
            "latest_price": None,
            "volatility_1h": None,
            "total_cycles": 0,
            "grok_available": False,
            "log_file": None,
        }

    status = orchestrator.get_status()
    status["initialized"] = True
    status["initializing"] = False
    status["init_error"] = None
    return status


@app.post("/api/cycle")
async def run_single_cycle():
    """Run a single prediction cycle."""
    global orchestrator

    if orchestrator is None:
        raise HTTPException(status_code=400, detail="Agent not initialized. Call /api/initialize first.")

    if orchestrator._running:
        raise HTTPException(status_code=400, detail="Agent loop is running. Stop it first or wait.")

    try:
        add_text_log("info", "Running single cycle...")
        log = orchestrator.run_single_cycle()
        log_data = log.model_dump()
        add_text_log("success", f"Cycle {log_data['cycle_id']} completed")

        # Broadcast log to WebSocket clients
        await broadcast_log(log_data)

        # Broadcast status update
        status = orchestrator.get_status()
        status["initialized"] = True
        await broadcast_status(status)

        return log_data
    except Exception as e:
        add_text_log("error", f"Cycle failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Cycle failed: {str(e)}")


@app.post("/api/start")
async def start_loop(config: LoopConfig = LoopConfig()):
    """Start the agent loop in a background thread."""
    global orchestrator, loop_thread

    if orchestrator is None:
        raise HTTPException(status_code=400, detail="Agent not initialized. Call /api/initialize first.")

    with _lock:
        if orchestrator._running:
            return {"status": "already_running", "message": "Loop is already running"}

        # Get the event loop for broadcasting from the thread
        try:
            main_loop = asyncio.get_running_loop()
        except RuntimeError:
            main_loop = None

        def run_loop():
            import time
            orchestrator._running = True
            cycle_count = 0
            max_cycles = config.cycles if config.cycles > 0 else None

            cycles_str = f"{max_cycles} cycles" if max_cycles else "indefinitely"
            add_text_log("info", f"Starting loop: {cycles_str}, interval: {config.interval}s")

            while orchestrator._running:
                if max_cycles and cycle_count >= max_cycles:
                    break

                try:
                    add_text_log("info", f"Running cycle {cycle_count + 1}...")
                    log = orchestrator.run_single_cycle()
                    cycle_count += 1
                    add_text_log("success", f"Cycle {cycle_count} completed")

                    # Broadcast log to WebSocket clients
                    if main_loop and log:
                        asyncio.run_coroutine_threadsafe(
                            broadcast_log(log.model_dump()),
                            main_loop
                        )
                        # Also broadcast status update
                        status = orchestrator.get_status()
                        status["initialized"] = True
                        asyncio.run_coroutine_threadsafe(
                            broadcast_status(status),
                            main_loop
                        )
                except Exception as e:
                    add_text_log("error", f"Cycle error: {e}")

                if orchestrator._running and (max_cycles is None or cycle_count < max_cycles):
                    add_text_log("info", f"Waiting {config.interval}s until next cycle...")
                    time.sleep(config.interval)

            orchestrator._running = False
            add_text_log("info", f"Loop stopped after {cycle_count} cycles")

        loop_thread = threading.Thread(target=run_loop, daemon=True)
        loop_thread.start()

        return {
            "status": "started",
            "cycles": config.cycles if config.cycles > 0 else "indefinite",
            "interval": config.interval,
        }


@app.post("/api/stop")
async def stop_loop():
    """Stop the running agent loop."""
    global orchestrator

    if orchestrator is None:
        raise HTTPException(status_code=400, detail="Agent not initialized.")

    if not orchestrator._running:
        return {"status": "not_running", "message": "Loop is not running"}

    orchestrator.stop()
    return {"status": "stopped", "message": "Stop signal sent"}


@app.get("/api/status")
async def get_status():
    """Get current agent status."""
    return get_current_status()


@app.get("/api/logs")
async def get_logs():
    """Get all cycle logs from the current session."""
    global orchestrator

    if orchestrator is None:
        return {"logs": []}

    logs = orchestrator.logger.get_all_logs()
    return {"logs": [log.model_dump() for log in logs]}


@app.get("/api/logs/latest")
async def get_latest_log():
    """Get the most recent cycle log."""
    global orchestrator

    if orchestrator is None:
        return {"log": None}

    log = orchestrator.logger.get_last_log()
    return {"log": log.model_dump() if log else None}


@app.get("/api/logs/sessions")
async def list_sessions():
    """List available log session files."""
    log_dir = Path("logs")
    if not log_dir.exists():
        return {"sessions": []}

    sessions = []
    for f in sorted(log_dir.glob("session_*.jsonl"), reverse=True):
        sessions.append({
            "filename": f.name,
            "size_bytes": f.stat().st_size,
            "modified": f.stat().st_mtime,
        })

    return {"sessions": sessions}


@app.get("/api/logs/session/{filename}")
async def load_session(filename: str):
    """Load logs from a specific session file."""
    log_file = Path("logs") / filename

    if not log_file.exists():
        raise HTTPException(status_code=404, detail=f"Session file not found: {filename}")

    if not filename.endswith(".jsonl"):
        raise HTTPException(status_code=400, detail="Invalid file type")

    logs = []
    try:
        with open(log_file, "r") as f:
            for line in f:
                if line.strip():
                    logs.append(json.loads(line))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse session file: {str(e)}")

    return {"filename": filename, "logs": logs}


@app.post("/api/reset")
async def reset_agent():
    """Reset the agent (create new instance)."""
    global orchestrator, loop_thread, text_logs

    with _lock:
        if orchestrator and orchestrator._running:
            orchestrator.stop()

        orchestrator = None
        loop_thread = None

    # Clear text logs
    with _text_logs_lock:
        text_logs.clear()

    return {"status": "reset", "message": "Agent reset. Call /api/initialize to start fresh."}


# --- WebSocket Endpoints ---

@app.get("/api/text-logs")
async def get_text_logs():
    """Get all text log entries."""
    with _text_logs_lock:
        return {"logs": list(text_logs)}


@app.websocket("/ws/logs")
async def websocket_logs(websocket: WebSocket):
    """WebSocket endpoint for realtime log streaming."""
    await ws_manager.connect(websocket)
    try:
        # Send current cycle logs on connect
        if orchestrator:
            logs = orchestrator.logger.get_all_logs()
            await websocket.send_json({
                "type": "init",
                "logs": [log.model_dump() for log in logs],
            })
        else:
            await websocket.send_json({"type": "init", "logs": []})

        # Send current text logs on connect
        with _text_logs_lock:
            await websocket.send_json({
                "type": "init_text_logs",
                "logs": list(text_logs),
            })

        # Keep connection alive and handle incoming messages
        while True:
            try:
                # Wait for any message (ping/pong or commands)
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_text("pong")
            except WebSocketDisconnect:
                break
    finally:
        await ws_manager.disconnect(websocket)


async def broadcast_log(log_data: dict):
    """Broadcast a new log to all connected WebSocket clients."""
    await ws_manager.broadcast({"type": "log", "log": log_data})


async def broadcast_status(status_data: dict):
    """Broadcast status update to all connected WebSocket clients."""
    await ws_manager.broadcast({"type": "status", "status": status_data})


async def broadcast_text_log(log_entry: dict):
    """Broadcast a text log entry to all connected WebSocket clients."""
    await ws_manager.broadcast({"type": "text_log", "log": log_entry})


# Serve frontend static files (must be after all API routes)
FRONTEND_DIR = Path(__file__).parent.parent / "frontend" / "dist"

if FRONTEND_DIR.exists():
    # Serve static assets (js, css, images)
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")

    # Serve index.html for all non-API routes (SPA fallback)
    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        """Serve the React frontend for all non-API routes."""
        # Check if requesting a specific file that exists
        file_path = FRONTEND_DIR / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        # Otherwise serve index.html (SPA routing)
        return FileResponse(FRONTEND_DIR / "index.html")
