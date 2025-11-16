import sys
import os
import asyncio
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from psycopg2.pool import SimpleConnectionPool
from psycopg2.extras import RealDictCursor

# Add the project root to the Python path for module imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.config_loader import load_config
from utils.logger import setup_logger

# Setup logger and FastAPI app
logger = setup_logger(__name__)
app = FastAPI()

# Global database connection pool
db_pool = None

# --- Database Pool Management ---

@app.on_event("startup")
async def startup_event():
    """Initialize the database connection pool and start background tasks on app startup."""
    global db_pool
    try:
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        dotenv_path = os.path.join(project_root, '.env')
        config = load_config(dotenv_path)

        db_pool = SimpleConnectionPool(minconn=1, maxconn=10, **config)
        logger.info("Database connection pool created successfully.")

        # Start the background task that broadcasts live data
        asyncio.create_task(broadcast_latest_data())
        logger.info("Background task for WebSocket broadcasting started.")

    except Exception as e:
        logger.error(f"Failed to create database connection pool: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    """Close all database connections in the pool on app shutdown."""
    if db_pool:
        db_pool.closeall()
        logger.info("Database connection pool closed.")

def get_db_connection():
    """Gets a connection from the pool."""
    if db_pool:
        return db_pool.getconn()
    return None

def put_db_connection(conn):
    """Returns a connection to the pool."""
    if db_pool:
        db_pool.putconn(conn)

# --- API Endpoints ---

@app.get("/status")
async def get_status():
    """Provides a simple health check endpoint."""
    return {"status": "ok", "message": "Backend is running"}

@app.get("/tags")
async def get_tags():
    """Returns a list of all unique PLC tags from the database."""
    conn = get_db_connection()
    if not conn:
        return JSONResponse(status_code=500, content={"error": "Database connection failed"})
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT tag FROM plc_signals ORDER BY tag")
            tags = [row[0] for row in cur.fetchall()]
            return {"tags": tags}
    except Exception as e:
        logger.error(f"Error fetching tags: {e}")
        return JSONResponse(status_code=500, content={"error": "Failed to fetch tags"})
    finally:
        put_db_connection(conn)

@app.get("/latest")
async def get_latest_values():
    """Returns the most recent value for each PLC tag."""
    conn = get_db_connection()
    if not conn:
        return JSONResponse(status_code=500, content={"error": "Database connection failed"})
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT tag, last(value, ts) as value, last(ts, ts) as timestamp FROM plc_signals GROUP BY tag")
            latest_values = cur.fetchall()
            return {"latest_values": latest_values}
    except Exception as e:
        logger.error(f"Error fetching latest values: {e}")
        return JSONResponse(status_code=500, content={"error": "Failed to fetch latest values"})
    finally:
        put_db_connection(conn)

@app.get("/tag/{tag_name}")
async def get_tag_history(tag_name: str, limit: int = 100):
    """Returns the historical data for a specific tag, with a default limit of 100 points."""
    conn = get_db_connection()
    if not conn:
        return JSONResponse(status_code=500, content={"error": "Database connection failed"})
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT ts, value FROM plc_signals WHERE tag = %s ORDER BY ts DESC LIMIT %s", (tag_name, limit))
            history = cur.fetchall()
            return {"tag": tag_name, "history": history}
    except Exception as e:
        logger.error(f"Error fetching history for tag {tag_name}: {e}")
        return JSONResponse(status_code=500, content={"error": f"Failed to fetch history for {tag_name}"})
    finally:
        put_db_connection(conn)

# --- WebSocket for Live Updates ---

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

async def broadcast_latest_data():
    """Periodically fetches and broadcasts the latest data to all connected WebSocket clients."""
    while True:
        await asyncio.sleep(2)  # Poll every 2 seconds
        if manager.active_connections:
            conn = get_db_connection()
            if not conn:
                continue
            try:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("SELECT tag, last(value, ts) as value, last(ts, ts) as timestamp FROM plc_signals GROUP BY tag")
                    latest_values = cur.fetchall()

                    # Convert datetime objects to ISO format strings for JSON serialization
                    for row in latest_values:
                        if 'timestamp' in row and hasattr(row['timestamp'], 'isoformat'):
                            row['timestamp'] = row['timestamp'].isoformat()

                    await manager.broadcast(json.dumps({"latest_values": latest_values}))
            except Exception as e:
                logger.error(f"Error broadcasting latest values: {e}")
            finally:
                put_db_connection(conn)

@app.websocket("/ws/updates")
async def websocket_endpoint(websocket: WebSocket):
    """Handles incoming WebSocket connections."""
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()  # Keep the connection alive
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("Client disconnected from WebSocket.")

if __name__ == "__main__":
    import uvicorn
    # This block allows running the app directly for testing
    # Use: python backend/app.py
    uvicorn.run(app, host="0.0.0.0", port=8000)
