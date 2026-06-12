"""Authentication module for admin access.

Stores admin credentials in a local JSON file with hashed passwords.
"""

import hashlib
import json
import os
import secrets
import time
from typing import Optional


# Session storage (in-memory, expires after 24 hours)
_sessions: dict[str, dict] = {}
SESSION_EXPIRY = 24 * 60 * 60  # 24 hours

# Admin credentials file
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ADMIN_FILE = os.path.join(_PROJECT_ROOT, "data", ".admin.json")


def _hash_password(password: str, salt: str) -> str:
    """Hash password with salt using SHA256."""
    return hashlib.sha256((salt + password).encode()).hexdigest()


def _load_admin_data() -> dict:
    """Load admin data from file."""
    if os.path.exists(_ADMIN_FILE):
        with open(_ADMIN_FILE) as f:
            return json.load(f)
    return {}


def _save_admin_data(data: dict) -> None:
    """Save admin data to file."""
    os.makedirs(os.path.dirname(_ADMIN_FILE), exist_ok=True)
    with open(_ADMIN_FILE, "w") as f:
        json.dump(data, f, indent=2)


def init_admin_user(username: str = "admin", password: Optional[str] = None) -> Optional[str]:
    """Create admin user on first initialization only.
    
    Returns the generated password if this is the first time, None otherwise.
    """
    admin_data = _load_admin_data()
    
    # If admin already exists, don't regenerate
    if username in admin_data:
        return None
    
    # Generate strong password on first init
    if password is None:
        password = secrets.token_urlsafe(16)
    
    salt = secrets.token_hex(16)
    password_hash = _hash_password(password, salt)
    
    admin_data[username] = {
        "password_hash": password_hash,
        "salt": salt,
        "created_at": int(time.time()),
    }
    _save_admin_data(admin_data)
    
    return password


def verify_admin(username: str, password: str) -> bool:
    """Verify admin credentials."""
    admin_data = _load_admin_data()
    
    if username not in admin_data:
        return False
    
    stored = admin_data[username]
    stored_hash = stored["password_hash"]
    salt = stored["salt"]
    computed_hash = _hash_password(password, salt)
    
    return secrets.compare_digest(stored_hash, computed_hash)


def create_session(username: str) -> str:
    """Create a new session for authenticated user."""
    token = secrets.token_urlsafe(32)
    _sessions[token] = {
        "username": username,
        "created_at": time.time(),
    }
    return token


def validate_session(token: str) -> Optional[str]:
    """Validate session token and return username if valid."""
    if not token or token not in _sessions:
        return None
    
    session = _sessions[token]
    if time.time() - session["created_at"] > SESSION_EXPIRY:
        del _sessions[token]
        return None
    
    return session["username"]


def delete_session(token: str) -> None:
    """Delete a session (logout)."""
    if token in _sessions:
        del _sessions[token]


def cleanup_expired_sessions() -> None:
    """Remove expired sessions."""
    now = time.time()
    expired = [
        token for token, session in _sessions.items()
        if now - session["created_at"] > SESSION_EXPIRY
    ]
    for token in expired:
        del _sessions[token]
