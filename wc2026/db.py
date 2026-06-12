"""Database singleton for World Cup 2026 graph."""

import os

import neug

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_DB = os.path.join(_PROJECT_ROOT, "data", "neug_db")

_db = None
_conn = None


def get_connection(db_path=None, mode="read"):
    """Get or create a database connection (singleton)."""
    global _db, _conn
    if _conn is not None:
        return _conn
    path = db_path or os.environ.get("NEUG_WC_DB", _DEFAULT_DB)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Database not found at {path}. Run 'python scripts/load_data.py' first."
        )
    _db = neug.Database(path, mode=mode)
    _conn = _db.connect()
    return _conn


def close():
    """Close the database connection."""
    global _db, _conn
    if _conn is not None:
        _conn.close()
        _conn = None
    if _db is not None:
        _db.close()
        _db = None
