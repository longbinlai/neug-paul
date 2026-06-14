"""
Load match schedule into NeuG database.

Creates Match node table and PLAYS_IN relationship table,
then imports data from schedule.json.

This script can be run after load_data.py to add match data.
"""

import json
import os
import time

import neug

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
DB_DIR = os.path.join(DATA_DIR, "neug_db")
SCHEDULE_PATH = os.path.join(DATA_DIR, "schedule.json")


def create_match_schema(conn):
    """Create Match node table and PLAYS_IN relationship table."""
    # Check if Match table already exists
    try:
        conn.execute("MATCH (m:Match) RETURN count(m)")
        print("Match table already exists, dropping...")
        conn.execute("DROP TABLE Match")
        print("Dropped: Match")
    except Exception:
        pass  # Table doesn't exist yet

    # Create Match node table
    conn.execute(
        "CREATE NODE TABLE Match("
        "match_id STRING, "
        "stage STRING, "
        "group_name STRING, "
        "round INT64, "
        "date STRING, "
        "time STRING, "
        "venue STRING, "
        "status STRING, "
        "score_a INT64, "
        "score_b INT64, "
        "preview VARCHAR(4096), "
        "paul_pick STRING, "
        "analysis_report VARCHAR(65536), "
        "PRIMARY KEY(match_id))"
    )
    print("Created: Match")

    # Check if PLAYS_IN relationship table already exists
    try:
        conn.execute("MATCH ()-[r:PLAYS_IN]->() RETURN count(r)")
        print("PLAYS_IN table already exists, dropping...")
        conn.execute("DROP TABLE PLAYS_IN")
        print("Dropped: PLAYS_IN")
    except Exception:
        pass  # Table doesn't exist yet

    # Create PLAYS_IN relationship table
    conn.execute(
        "CREATE REL TABLE PLAYS_IN("
        "FROM Team TO Match, side STRING)"
    )
    print("Created: PLAYS_IN")


def load_matches(conn):
    """Load matches from schedule.json into database."""
    if not os.path.exists(SCHEDULE_PATH):
        print(f"Schedule file not found: {SCHEDULE_PATH}")
        return

    with open(SCHEDULE_PATH, encoding="utf-8") as f:
        schedule = json.load(f)

    matches = schedule.get("matches", [])
    print(f"\nLoading {len(matches)} matches...")

    t0 = time.time()

    # Insert matches
    for m in matches:
        match_id = m["id"]
        stage = m.get("stage", "")
        group_name = m.get("group", "") or ""
        round_num = m.get("round", 0)
        date = m.get("date", "")
        time_str = m.get("time", "")
        venue = m.get("venue", "")
        status = m.get("status", "upcoming")
        score_a = m.get("score_a")
        score_b = m.get("score_b")

        # Convert None to -1 for nullable int (NeuG doesn't support NULL INT32 well)
        # We'll use -1 to indicate "no score yet"
        score_a_val = score_a if score_a is not None else -1
        score_b_val = score_b if score_b is not None else -1

        # Convert preview dict to JSON string
        preview = m.get("preview")
        preview_str = json.dumps(preview, ensure_ascii=False) if preview else ""

        paul_pick = m.get("paul_pick") or ""
        analysis_report = m.get("analysis_report") or ""

        # Escape single quotes for Cypher
        venue_escaped = venue.replace("'", "\\'")
        preview_escaped = preview_str.replace("'", "\\'")
        paul_pick_escaped = paul_pick.replace("'", "\\'")
        analysis_escaped = analysis_report.replace("'", "\\'")

        conn.execute(
            f"CREATE (m:Match {{"
            f"match_id: '{match_id}', "
            f"stage: '{stage}', "
            f"group_name: '{group_name}', "
            f"round: {round_num}, "
            f"date: '{date}', "
            f"time: '{time_str}', "
            f"venue: '{venue_escaped}', "
            f"status: '{status}', "
            f"score_a: {score_a_val}, "
            f"score_b: {score_b_val}, "
            f"preview: '{preview_escaped}', "
            f"paul_pick: '{paul_pick_escaped}', "
            f"analysis_report: '{analysis_escaped}'"
            f"}})"
        )

        # Create PLAYS_IN relationships
        team_a = m.get("team_a", "")
        team_b = m.get("team_b", "")

        if team_a:
            team_a_escaped = team_a.replace("'", "\\'")
            conn.execute(
                f"MATCH (t:Team {{name: '{team_a_escaped}'}}), (m:Match {{match_id: '{match_id}'}}) "
                f"CREATE (t)-[:PLAYS_IN {{side: 'a'}}]->(m)"
            )

        if team_b:
            team_b_escaped = team_b.replace("'", "\\'")
            conn.execute(
                f"MATCH (t:Team {{name: '{team_b_escaped}'}}), (m:Match {{match_id: '{match_id}'}}) "
                f"CREATE (t)-[:PLAYS_IN {{side: 'b'}}]->(m)"
            )

    elapsed = time.time() - t0
    print(f"Loaded {len(matches)} matches ({elapsed:.1f}s)")


def verify(conn):
    """Print match counts and sample data."""
    print("\n--- Match Verification ---")

    # Total matches
    result = conn.execute("MATCH (m:Match) RETURN count(m)")
    count = list(result)[0][0]
    print(f"  Total matches: {count}")

    # By status
    for status in ["upcoming", "live", "finished"]:
        result = conn.execute(
            f"MATCH (m:Match {{status: '{status}'}}) RETURN count(m)"
        )
        count = list(result)[0][0]
        print(f"  {status}: {count}")

    # By stage
    result = conn.execute(
        "MATCH (m:Match) RETURN m.stage, count(m) ORDER BY m.stage"
    )
    for row in result:
        print(f"  Stage {row[0]}: {row[1]}")

    # Sample match
    print("\n--- Sample Match (M-1) ---")
    result = conn.execute(
        "MATCH (m:Match {match_id: 'M-1'}) "
        "RETURN m.match_id, m.date, m.status, m.score_a, m.score_b"
    )
    for row in result:
        print(f"  {row[0]}: {row[1]} {row[2]} {row[3]}-{row[4]}")

    # PLAYS_IN relationships
    result = conn.execute("MATCH ()-[r:PLAYS_IN]->() RETURN count(r)")
    count = list(result)[0][0]
    print(f"\n  PLAYS_IN relationships: {count}")


def main():
    if not os.path.exists(DB_DIR):
        print(f"Database not found at {DB_DIR}")
        print("Run load_data.py first to create the base database.")
        return

    if not os.path.exists(SCHEDULE_PATH):
        print(f"Schedule file not found: {SCHEDULE_PATH}")
        return

    print(f"Opening NeuG database at {DB_DIR}")
    t0 = time.time()
    db = neug.Database(DB_DIR)
    conn = db.connect()

    print("\n--- Creating Match Schema ---")
    create_match_schema(conn)

    print("\n--- Loading Matches ---")
    load_matches(conn)

    verify(conn)

    # Explicit checkpoint to ensure data is persisted
    conn.execute("CHECKPOINT")

    elapsed = time.time() - t0
    print(f"\nTotal time: {elapsed:.1f}s")
    print("Done!")


if __name__ == "__main__":
    main()
