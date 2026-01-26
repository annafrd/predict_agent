"""FastAPI backend for the prediction agent dashboard."""
import json
import threading
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from core.agent.orchestrator import AgentOrchestrator
from core.utils.config import load_config

app = FastAPI(title="Prediction Agent Dashboard")

# CORS for React dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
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
    global orchestrator

    with _lock:
        if orchestrator is not None:
            return {"status": "already_initialized", "message": "Agent already initialized"}

        try:
            cfg = load_config()
            orchestrator = AgentOrchestrator(config=cfg)
            orchestrator.initialize(fetch_historical=not config.skip_historical)
            return {"status": "success", "message": "Agent initialized successfully"}
        except Exception as e:
            orchestrator = None
            raise HTTPException(status_code=500, detail=f"Initialization failed: {str(e)}")


@app.post("/api/cycle")
async def run_single_cycle():
    """Run a single prediction cycle."""
    global orchestrator

    if orchestrator is None:
        raise HTTPException(status_code=400, detail="Agent not initialized. Call /api/initialize first.")

    if orchestrator._running:
        raise HTTPException(status_code=400, detail="Agent loop is running. Stop it first or wait.")

    try:
        log = orchestrator.run_single_cycle()
        return log.model_dump()
    except Exception as e:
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

        def run_loop():
            orchestrator.run_loop(
                num_cycles=config.cycles if config.cycles > 0 else None,
                interval=config.interval,
                verbose=False,
            )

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
    global orchestrator

    if orchestrator is None:
        return {
            "initialized": False,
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
    return status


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
    global orchestrator, loop_thread

    with _lock:
        if orchestrator and orchestrator._running:
            orchestrator.stop()

        orchestrator = None
        loop_thread = None

    return {"status": "reset", "message": "Agent reset. Call /api/initialize to start fresh."}
