"""Start NeuG database in service mode (HTTP server).

Usage:
    python scripts/neug_service.py              # default port 10000
    python scripts/neug_service.py --port 9999  # custom port
"""

import argparse
import os
import sys

import neug

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "data", "neug_db")


def main():
    parser = argparse.ArgumentParser(description="NeuG Database Service")
    parser.add_argument("--port", type=int, default=10000, help="HTTP port (default: 10000)")
    parser.add_argument("--host", default="localhost", help="Host (default: localhost)")
    args = parser.parse_args()

    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}")
        print("Run: python scripts/load_data.py && python scripts/load_matches.py")
        sys.exit(1)

    # Clean stale lock file
    lock_file = os.path.join(DB_PATH, "neugdb.lock")
    if os.path.exists(lock_file):
        try:
            os.remove(lock_file)
        except OSError:
            pass

    print(f"Opening database: {DB_PATH}")
    db = neug.Database(DB_PATH, mode="w")

    print(f"Starting NeuG service on http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.")
    try:
        db.serve(port=args.port, host=args.host, blocking=True)
    except KeyboardInterrupt:
        print("\nShutting down...")
        db.stop_serving()


if __name__ == "__main__":
    main()