"""Database singleton for World Cup 2026 graph.

Auto-starts NeuG service inside the API process (no separate process needed).
Uses Session (HTTP client) for all connections after service is started.
"""

import os
import sys
import time
import threading

import neug

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_DB = os.path.join(_PROJECT_ROOT, "data", "neug_db")

_sess = None
_db = None
_lock = threading.Lock()
_service_port = int(os.environ.get("NEUG_SERVICE_PORT", "10000"))


def start_service():
    """Start NeuG HTTP service in background (called once at API startup)."""
    global _db, _sess

    path = _DEFAULT_DB
    if not os.path.exists(path):
        raise FileNotFoundError(f"Database not found at {path}")

    # Open embedded, do health check, start service in write mode
    _db = neug.Database(path, mode="w")
    conn = _db.connect()
    result = conn.execute("MATCH (t:Team) RETURN count(t)")
    count = list(result)[0][0]
    conn.close()
    print(f"NeuG: {count} teams loaded, starting service on :{_service_port}...")

    # Start HTTP service (non-blocking)
    endpoint = _db.serve(port=_service_port, host="localhost", blocking=False)
    print(f"NeuG service: {endpoint}")

    # Connect via Session
    _sess = neug.Session(endpoint, timeout="60s", num_threads=4)
    return _sess


def get_connection(db_path=None, mode="r"):
    """Get database connection (always returns Session after service started)."""
    global _sess

    with _lock:
        if _sess is not None:
            return _sess
        return start_service()


def close():
    """Shutdown service and close connections."""
    global _sess, _db
    if _sess is not None:
        try:
            _sess.close()
        except Exception:
            pass
        _sess = None
    if _db is not None:
        try:
            _db.stop_serving()
        except Exception:
            pass
        try:
            _db.close()
        except Exception:
            pass
        _db = None