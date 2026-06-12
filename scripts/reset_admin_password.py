#!/usr/bin/env python3
"""Reset admin password for World Cup 2026 dashboard.

Usage:
    python scripts/reset_admin_password.py [new_password]
    
If no password provided, a strong random password will be generated.
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wc2026.auth import _load_admin_data, _save_admin_data, _hash_password
import secrets
import time

def reset_password(new_password=None):
    """Reset admin password."""
    if new_password is None:
        new_password = secrets.token_urlsafe(16)
    
    salt = secrets.token_hex(16)
    password_hash = _hash_password(new_password, salt)
    
    admin_data = _load_admin_data()
    admin_data["admin"] = {
        "password_hash": password_hash,
        "salt": salt,
        "created_at": int(time.time()),
    }
    _save_admin_data(admin_data)
    
    return new_password

if __name__ == "__main__":
    password = sys.argv[1] if len(sys.argv) > 1 else None
    new_password = reset_password(password)
    
    print("=" * 60)
    print("  Admin Password Reset Successfully")
    print("=" * 60)
    print(f"  Username: admin")
    print(f"  Password: {new_password}")
    print("=" * 60)
    print("  Please save this password securely.")
    print("=" * 60)
