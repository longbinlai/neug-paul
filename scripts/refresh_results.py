"""Auto-refresh match results from ESPN API into NeuG database.

Usage:
    python scripts/refresh_results.py                  # refresh today
    python scripts/refresh_results.py 2026-06-12       # refresh specific date
    python scripts/refresh_results.py --all            # refresh all match days so far
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import neug
from neug import Session

# Add project root to path for imports
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from wc2026.db import get_connection
_SERVICE_URL = os.environ.get("NEUG_SERVICE_URL", "")

# Get database connection in read-write mode
def get_write_connection():
    """Get a writable database connection.
    Auto-detects: if API server is running (service on :10000), connects via Session.
    Otherwise uses embedded mode.
    """
    # Try to connect to API's built-in service
    service_url = os.environ.get("NEUG_SERVICE_URL", "http://localhost:10000")
    try:
        sess = Session(service_url, timeout="5s")
        # Quick health check
        sess.execute("MATCH (t:Team) RETURN count(t) LIMIT 1")
        return sess
    except Exception:
        pass  # Service not available, use embedded mode

    # Embedded mode
    db_path = os.path.join(PROJECT_ROOT, "data", "neug_db")
    lock_file = os.path.join(db_path, "neugdb.lock")
    if os.path.exists(lock_file):
        try:
            os.remove(lock_file)
        except OSError:
            pass
    db = neug.Database(db_path, mode="rw")
    return db.connect()

def close_db(conn=None):
    """Close database connection if needed."""
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass

# ESPN team name -> schedule.json team name (must match database)
TEAM_NAME_MAP = {
    "Czechia": "Czech Republic",
    "Bosnia-Herzegovina": "Bosnia and Herzegovina",
    "Cura\u00e7ao": "Curacao",
    "DR Congo": "DR Congo",
    "T\u00fcrkiye": "Turkey",
}

# ESPN status type -> our status
STATUS_MAP = {
    "STATUS_FULL_TIME": "finished",
    "STATUS_IN_PROGRESS": "live",
    "STATUS_FIRST_HALF": "live",
    "STATUS_SECOND_HALF": "live",
    "STATUS_HALFTIME": "live",
    "STATUS_END_PERIOD": "live",
    "STATUS_EXTRA_TIME": "live",
    "STATUS_PENALTY": "live",
    "STATUS_SCHEDULED": "upcoming",
}


def fetch_espn_scoreboard(date_str: str) -> list[dict]:
    """Fetch scoreboard from ESPN API for a given date (YYYY-MM-DD or YYYYMMDD)."""
    date_compact = date_str.replace("-", "")
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard?dates={date_compact}"
    result = subprocess.run(
        ["curl", "-s", "--max-time", "15", url],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"curl failed: {result.stderr}")
    data = json.loads(result.stdout)
    return data.get("events", [])


def normalize_team_name(espn_name: str) -> str:
    return TEAM_NAME_MAP.get(espn_name, espn_name)


def find_match_in_schedule(matches: list[dict], team_a: str, team_b: str) -> dict | None:
    """Find a match by team names (order-independent)."""
    for m in matches:
        if (m["team_a"] == team_a and m["team_b"] == team_b) or \
           (m["team_a"] == team_b and m["team_b"] == team_a):
            return m
    return None


def refresh_date(date_str: str, schedule_data: dict, conn) -> list[str]:
    """Refresh results for a single date. Returns list of change descriptions."""
    date_compact = date_str.replace("-", "")
    changes = []

    try:
        events = fetch_espn_scoreboard(date_compact)
    except Exception as e:
        print(f"  ⚠️  Failed to fetch ESPN data for {date_str}: {e}")
        return changes

    if not events:
        return changes

    matches = schedule_data["matches"]

    for event in events:
        comp = event["competitions"][0]
        status_type = comp["status"]["type"]["name"]
        new_status = STATUS_MAP.get(status_type, "upcoming")

        competitors = comp["competitors"]
        if len(competitors) < 2:
            continue

        # ESPN may list teams in any order
        teams = {}
        for c in competitors:
            name = normalize_team_name(c["team"]["name"])
            teams[name] = int(c["score"])

        team_names = list(teams.keys())
        if len(team_names) < 2:
            continue

        match = find_match_in_schedule(matches, team_names[0], team_names[1])
        if not match:
            changes.append(f"  ⚠️  No match found for {team_names[0]} vs {team_names[1]}")
            continue

        # Determine score_a / score_b based on schedule.json team order
        score_a = teams.get(match["team_a"])
        score_b = teams.get(match["team_b"])

        if score_a is None or score_b is None:
            changes.append(f"  ⚠️  Score mismatch for {match['id']}")
            continue

        old_status = match["status"]
        old_sa = match.get("score_a")
        old_sb = match.get("score_b")

        changed = False
        if match["status"] != new_status:
            match["status"] = new_status
            changed = True
        # Only update scores for live/finished matches, not upcoming
        if new_status in ("live", "finished"):
            if match.get("score_a") != score_a or match.get("score_b") != score_b:
                match["score_a"] = score_a
                match["score_b"] = score_b
                changed = True

        if changed:
            # Update database (f-string: values are system-controlled, no injection risk)
            try:
                conn.execute(
                    f"MATCH (m:Match {{match_id: '{match['id']}'}}) "
                    f"SET m.status = '{new_status}', m.score_a = {score_a}, m.score_b = {score_b}"
                )
                status_label = {"finished": "FT", "live": comp["status"].get("shortDetail", "LIVE"), "upcoming": "Scheduled"}.get(new_status, new_status)
                changes.append(f"  ✅ {match['id']}: {match['team_a']} {score_a}-{score_b} {match['team_b']} [{status_label}]")
            except Exception as e:
                changes.append(f"  ❌ Failed to update {match['id']}: {e}")

    return changes


def update_generate_script(schedule_data: dict):
    """Sync RESULTS dict in generate_real_schedule.py with current database state."""
    results_lines = []
    for m in schedule_data["matches"]:
        if m["status"] in ("finished", "live") and m.get("score_a") is not None:
            num = int(m["id"].split("-")[1])
            results_lines.append(
                f'    {num}: ({m["score_a"]}, {m["score_b"]}, "{m["status"]}"),'
                f'    # {m["team_a"]} {m["score_a"]}-{m["score_b"]} {m["team_b"]}'
            )

    if not results_lines:
        return

    results_block = "# Real results for completed/in-progress matches\nRESULTS = {\n"
    results_block += "\n".join(results_lines)
    results_block += "\n}"

    script_path = os.path.join(PROJECT_ROOT, "scripts", "generate_real_schedule.py")
    with open(script_path, "r", encoding="utf-8") as f:
        content = f.read()

    import re
    pattern = r"# Real results for completed/in-progress matches\nRESULTS = \{[^}]*\}"
    new_content = re.sub(pattern, results_block, content, count=1)

    # Update timestamp
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new_content = re.sub(
        r'"updated_at": "[^"]*"',
        f'"updated_at": "{now}"',
        new_content,
    )

    with open(script_path, "w", encoding="utf-8") as f:
        f.write(new_content)


def main():
    # Load current schedule from JSON (to avoid read-only DB lock conflict)
    import json
    schedule_path = os.path.join(PROJECT_ROOT, "data", "schedule.json")
    with open(schedule_path, encoding="utf-8") as f:
        schedule_data = json.load(f)

    # Determine which dates to refresh
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == "--all":
            dates = sorted(set(m["date"] for m in schedule_data["matches"]))
            today = datetime.now().strftime("%Y-%m-%d")
            dates = [d for d in dates if d <= today]
        else:
            dates = [arg]
    else:
        dates = [datetime.now().strftime("%Y-%m-%d")]

    print(f"🔄 Refreshing results for: {', '.join(dates)}")

    # Open database connection once for all updates
    conn = get_write_connection()

    all_changes = []
    for date in dates:
        changes = refresh_date(date, schedule_data, conn)
        all_changes.extend(changes)

    if all_changes:
        for c in all_changes:
            print(c)

        # Persist changes (embedded mode only; service mode auto-commits)
        if not _SERVICE_URL:
            conn.execute("CHECKPOINT")

        # Sync generate script
        update_generate_script(schedule_data)
        print(f"\n📅 Database updated at {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}")
        print(f"📝 generate_real_schedule.py RESULTS synced")
    else:
        print("  No changes found.")

    # Close connection
    close_db(conn)


if __name__ == "__main__":
    main()
