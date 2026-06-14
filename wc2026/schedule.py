"""Schedule management for World Cup 2026.

Reads match data from NeuG database (source of truth).
Falls back to schedule.json if database is unavailable.
"""

import json
import os
from datetime import datetime, timedelta, timezone

from .db import get_connection

_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
_SCHEDULE_PATH = os.path.join(_DATA_DIR, "schedule.json")

# Default timezone for "today" calculation (UTC+8 = China)
_SCHEDULE_TZ = timezone(timedelta(hours=int(os.environ.get("SCHEDULE_TZ_OFFSET", "8"))))


def _match_row_to_dict(row, teams):
    """Convert database row to match dict format compatible with frontend."""
    match_id, stage, group_name, round_num, date, time_str, venue, status, score_a, score_b, preview_str, paul_pick, analysis_report = row

    # Parse preview JSON
    preview = None
    if preview_str:
        try:
            preview = json.loads(preview_str)
        except json.JSONDecodeError:
            pass

    # Convert score -1 back to None
    sa = score_a if score_a >= 0 else None
    sb = score_b if score_b >= 0 else None

    return {
        "id": match_id,
        "stage": stage,
        "group": group_name,
        "round": round_num,
        "date": date,
        "time": time_str,
        "team_a": teams.get("a", ""),
        "team_b": teams.get("b", ""),
        "venue": venue,
        "status": status,
        "score_a": sa,
        "score_b": sb,
        "preview": preview,
        "paul_pick": paul_pick or None,
        "analysis_report": analysis_report or None,
    }


def _load_matches_from_db():
    """Load all matches from database."""
    conn = get_connection()

    # Get all matches with their teams
    result = conn.execute(
        "MATCH (m:Match) "
        "OPTIONAL MATCH (ta:Team)-[:PLAYS_IN {side: 'a'}]->(m) "
        "OPTIONAL MATCH (tb:Team)-[:PLAYS_IN {side: 'b'}]->(m) "
        "RETURN m.match_id, m.stage, m.group_name, m.round, m.date, m.time, m.venue, "
        "m.status, m.score_a, m.score_b, m.preview, m.paul_pick, m.analysis_report, "
        "ta.name AS team_a, tb.name AS team_b "
        "ORDER BY m.date, m.time"
    )

    matches = []
    for row in result:
        teams = {"a": row[13], "b": row[14]}
        match_dict = _match_row_to_dict(row[:13], teams)
        matches.append(match_dict)

    return matches


def _load_from_json():
    """Fallback: load from schedule.json."""
    if not os.path.exists(_SCHEDULE_PATH):
        return []
    with open(_SCHEDULE_PATH, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("matches", [])


def load_schedule():
    """Load schedule data. Returns dict with 'meta' and 'matches' keys."""
    try:
        matches = _load_matches_from_db()
        if matches:
            return {
                "meta": {"updated_at": datetime.now().isoformat() + "Z", "current_stage": "group"},
                "matches": matches,
            }
    except Exception:
        pass

    # Fallback to JSON
    matches = _load_from_json()
    return {
        "meta": {"updated_at": datetime.now().isoformat() + "Z", "current_stage": "group"},
        "matches": matches,
    }


def save_schedule(data):
    """Save schedule to JSON (for backup/export). Database is updated via other functions."""
    with open(_SCHEDULE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def get_matches_by_date(date_str):
    """Get all matches for a specific date."""
    try:
        conn = get_connection()
        result = conn.execute(
            "MATCH (m:Match {date: $date}) "
            "OPTIONAL MATCH (ta:Team)-[:PLAYS_IN {side: 'a'}]->(m) "
            "OPTIONAL MATCH (tb:Team)-[:PLAYS_IN {side: 'b'}]->(m) "
            "RETURN m.match_id, m.stage, m.group_name, m.round, m.date, m.time, m.venue, "
            "m.status, m.score_a, m.score_b, m.preview, m.paul_pick, m.analysis_report, "
            "ta.name AS team_a, tb.name AS team_b "
            "ORDER BY m.time",
            parameters={"date": date_str}
        )
        matches = []
        for row in result:
            teams = {"a": row[13], "b": row[14]}
            match_dict = _match_row_to_dict(row[:13], teams)
            matches.append(match_dict)
        return matches
    except Exception:
        data = load_schedule()
        return [m for m in data["matches"] if m["date"] == date_str]


def get_today_matches(date_str=None):
    """Get today's matches plus yesterday and tomorrow for context.

    Match dates are US venue-local. When viewer is east of UTC+0,
    US evening matches fall on viewer's next day. We shift the query
    date by -1 so "today" shows matches played during viewer's today.
    """
    # Shift -1 day for viewers east of UTC+0 (US evening = viewer next day)
    tz_offset = _SCHEDULE_TZ.utcoffset(datetime(2026, 6, 1)).total_seconds()
    shift_days = -1 if tz_offset >= 0 else 0

    if date_str is None:
        viewer_now = datetime.now(_SCHEDULE_TZ)
        display_date = viewer_now.strftime("%Y-%m-%d")
        query_date = (viewer_now + timedelta(days=shift_days)).strftime("%Y-%m-%d")
    else:
        display_date = date_str
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        query_date = (dt + timedelta(days=shift_days)).strftime("%Y-%m-%d")
    dt = datetime.strptime(query_date, "%Y-%m-%d")
    yesterday = (dt - timedelta(days=1)).strftime("%Y-%m-%d")
    tomorrow = (dt + timedelta(days=1)).strftime("%Y-%m-%d")

    try:
        conn = get_connection()

        # Get matches for yesterday, today, tomorrow in one query
        result = conn.execute(
            "MATCH (m:Match) "
            "WHERE m.date = $y OR m.date = $t OR m.date = $tm "
            "OPTIONAL MATCH (ta:Team)-[:PLAYS_IN {side: 'a'}]->(m) "
            "OPTIONAL MATCH (tb:Team)-[:PLAYS_IN {side: 'b'}]->(m) "
            "RETURN m.match_id, m.stage, m.group_name, m.round, m.date, m.time, m.venue, "
            "m.status, m.score_a, m.score_b, m.preview, m.paul_pick, m.analysis_report, "
            "ta.name AS team_a, tb.name AS team_b, m.date AS match_date "
            "ORDER BY m.date, m.time",
            parameters={"y": yesterday, "t": query_date, "tm": tomorrow}
        )

        today = []
        yest = []
        tmrw = []

        for row in result:
            teams = {"a": row[13], "b": row[14]}
            match_dict = _match_row_to_dict(row[:13], teams)
            match_date = row[15]
            if match_date == query_date:
                today.append(match_dict)
            elif match_date == yesterday:
                yest.append(match_dict)
            elif match_date == tomorrow:
                tmrw.append(match_dict)

        # Find next match date if no today matches
        next_match_date = None
        if not today:
            future_result = conn.execute(
                "MATCH (m:Match) "
                "WHERE m.date > $today AND m.status = 'upcoming' "
                "RETURN m.date ORDER BY m.date LIMIT 1",
                parameters={"today": query_date}
            )
            for row in future_result:
                next_match_date = row[0]
                break

        return {
            "date": display_date,
            "stage": "group",
            "matches": today,
            "yesterday": yest,
            "tomorrow": tmrw,
            "next_match_date": next_match_date,
        }
    except Exception:
        # Fallback to JSON-based implementation
        data = load_schedule()
        today = [m for m in data["matches"] if m["date"] == query_date]
        yest = [m for m in data["matches"] if m["date"] == yesterday]
        tmrw = [m for m in data["matches"] if m["date"] == tomorrow]

        next_match_date = None
        if not today:
            future = sorted(set(
                m["date"] for m in data["matches"]
                if m["date"] > query_date and m["status"] == "upcoming"
            ))
            if future:
                next_match_date = future[0]

        return {
            "date": display_date,
            "stage": "group",
            "matches": today,
            "yesterday": yest,
            "tomorrow": tmrw,
            "next_match_date": next_match_date,
        }


def get_standings():
    """Compute group standings from finished matches."""
    try:
        conn = get_connection()

        # Get all finished group matches with teams
        result = conn.execute(
            "MATCH (m:Match {stage: 'group', status: 'finished'}) "
            "OPTIONAL MATCH (ta:Team)-[:PLAYS_IN {side: 'a'}]->(m) "
            "OPTIONAL MATCH (tb:Team)-[:PLAYS_IN {side: 'b'}]->(m) "
            "RETURN m.match_id, m.group_name, ta.name, tb.name, m.score_a, m.score_b"
        )

        groups = {}
        for row in result:
            _, group_name, team_a, team_b, score_a, score_b = row

            if not group_name or not team_a or not team_b:
                continue

            if group_name not in groups:
                groups[group_name] = {}

            # Initialize teams if not present
            for team in [team_a, team_b]:
                if team not in groups[group_name]:
                    groups[group_name][team] = {
                        "team": team, "played": 0, "won": 0, "drawn": 0,
                        "lost": 0, "gf": 0, "ga": 0, "pts": 0
                    }

            # Skip if scores are invalid
            if score_a < 0 or score_b < 0:
                continue

            # Update stats for team_a
            entry_a = groups[group_name][team_a]
            entry_a["played"] += 1
            entry_a["gf"] += score_a
            entry_a["ga"] += score_b
            if score_a > score_b:
                entry_a["won"] += 1
                entry_a["pts"] += 3
            elif score_a == score_b:
                entry_a["drawn"] += 1
                entry_a["pts"] += 1
            else:
                entry_a["lost"] += 1

            # Update stats for team_b
            entry_b = groups[group_name][team_b]
            entry_b["played"] += 1
            entry_b["gf"] += score_b
            entry_b["ga"] += score_a
            if score_b > score_a:
                entry_b["won"] += 1
                entry_b["pts"] += 3
            elif score_a == score_b:
                entry_b["drawn"] += 1
                entry_b["pts"] += 1
            else:
                entry_b["lost"] += 1

        # Get all teams in groups (including those with no matches)
        all_teams_result = conn.execute(
            "MATCH (m:Match {stage: 'group'}) "
            "OPTIONAL MATCH (ta:Team)-[:PLAYS_IN {side: 'a'}]->(m) "
            "OPTIONAL MATCH (tb:Team)-[:PLAYS_IN {side: 'b'}]->(m) "
            "RETURN DISTINCT m.group_name, ta.name, tb.name"
        )

        all_group_teams = {}
        for row in all_teams_result:
            group_name, team_a, team_b = row
            if not group_name:
                continue
            if group_name not in all_group_teams:
                all_group_teams[group_name] = set()
            if team_a:
                all_group_teams[group_name].add(team_a)
            if team_b:
                all_group_teams[group_name].add(team_b)

        # Ensure all teams are in standings
        for g, teams in all_group_teams.items():
            if g not in groups:
                groups[g] = {}
            for team in teams:
                if team not in groups[g]:
                    groups[g][team] = {
                        "team": team, "played": 0, "won": 0, "drawn": 0,
                        "lost": 0, "gf": 0, "ga": 0, "pts": 0
                    }

        # Sort standings
        result = {}
        for g in sorted(groups):
            standings = sorted(
                groups[g].values(),
                key=lambda x: (x["pts"], x["gf"] - x["ga"], x["gf"]),
                reverse=True,
            )
            result[g] = standings

        return {"standings": result}

    except Exception:
        # Fallback to JSON-based implementation
        data = load_schedule()
        finished = [m for m in data["matches"] if m["stage"] == "group" and m["status"] == "finished"]

        groups = {}
        for m in finished:
            g = m["group"]
            if g not in groups:
                groups[g] = {}
            for team_key, opp_key, score_key, opp_score_key in [
                ("team_a", "team_b", "score_a", "score_b"),
                ("team_b", "team_a", "score_b", "score_a"),
            ]:
                team = m[team_key]
                if team not in groups[g]:
                    groups[g][team] = {"team": team, "played": 0, "won": 0, "drawn": 0, "lost": 0, "gf": 0, "ga": 0, "pts": 0}
                entry = groups[g][team]
                sa, sb = m[score_key], m[opp_score_key]
                if sa is None or sb is None:
                    continue
                entry["played"] += 1
                entry["gf"] += sa
                entry["ga"] += sb
                if sa > sb:
                    entry["won"] += 1
                    entry["pts"] += 3
                elif sa == sb:
                    entry["drawn"] += 1
                    entry["pts"] += 1
                else:
                    entry["lost"] += 1

        all_group_teams = {}
        for m in data["matches"]:
            if m["stage"] == "group" and m["group"]:
                g = m["group"]
                if g not in all_group_teams:
                    all_group_teams[g] = set()
                if m["team_a"]:
                    all_group_teams[g].add(m["team_a"])
                if m["team_b"]:
                    all_group_teams[g].add(m["team_b"])

        for g, teams in all_group_teams.items():
            if g not in groups:
                groups[g] = {}
            for team in teams:
                if team not in groups[g]:
                    groups[g][team] = {"team": team, "played": 0, "won": 0, "drawn": 0, "lost": 0, "gf": 0, "ga": 0, "pts": 0}

        result = {}
        for g in sorted(groups):
            standings = sorted(
                groups[g].values(),
                key=lambda x: (x["pts"], x["gf"] - x["ga"], x["gf"]),
                reverse=True,
            )
            result[g] = standings

        return {"standings": result}


def save_match_fields(match_id, fields):
    """Persist arbitrary fields (preview, paul_pick, analysis_report) into a match record in database."""
    ALLOWED_FIELDS = {"preview", "paul_pick", "analysis_report"}
    try:
        conn = get_connection()

        set_clauses = []
        for key, value in fields.items():
            if key not in ALLOWED_FIELDS:
                continue
            if key == "preview":
                json_str = json.dumps(value, ensure_ascii=False) if value else ""
                # Escape single quotes for Cypher
                json_str_escaped = json_str.replace("\\", "\\\\").replace("'", "\\'")
                set_clauses.append(f"m.preview = '{json_str_escaped}'")
            elif key in ("paul_pick", "analysis_report"):
                str_val = str(value) if value else ""
                str_val_escaped = str_val.replace("\\", "\\\\").replace("'", "\\'")
                set_clauses.append(f"m.{key} = '{str_val_escaped}'")

        if set_clauses:
            conn.execute(
                f"MATCH (m:Match {{match_id: '{match_id}'}}) "
                f"SET {', '.join(set_clauses)}"
            )
            # Ensure persistence in embedded mode
            conn.execute("CHECKPOINT")
        return
    except Exception as e:
        import sys
        print(f"save_match_fields error: {e}", file=sys.stderr)
        # Fallback: update JSON
        data = load_schedule()
        for m in data["matches"]:
            if m["id"] == match_id:
                m.update(fields)
                save_schedule(data)
                return
        raise ValueError(f"Match {match_id} not found")


def update_result(match_id, score_a, score_b, status="finished"):
    """Update match result in database."""
    try:
        conn = get_connection()
        # Use literal values - NeuG parameterized SET has limitations
        # These values are controlled by the system, not user input
        conn.execute(
            f"MATCH (m:Match {{match_id: '{match_id}'}}) "
            f"SET m.score_a = {int(score_a)}, m.score_b = {int(score_b)}, m.status = '{status}'"
        )

        # Return updated match
        result = conn.execute(
            f"MATCH (m:Match {{match_id: '{match_id}'}}) "
            "OPTIONAL MATCH (ta:Team)-[:PLAYS_IN {side: 'a'}]->(m) "
            "OPTIONAL MATCH (tb:Team)-[:PLAYS_IN {side: 'b'}]->(m) "
            "RETURN m.match_id, m.stage, m.group_name, m.round, m.date, m.time, m.venue, "
            "m.status, m.score_a, m.score_b, m.preview, m.paul_pick, m.analysis_report, "
            "ta.name AS team_a, tb.name AS team_b"
        )
        for row in result:
            teams = {"a": row[13], "b": row[14]}
            match_dict = _match_row_to_dict(row[:13], teams)
            return {"ok": True, "match": match_dict}

        raise ValueError(f"Match {match_id} not found")
    except Exception as e:
        # Fallback: update JSON
        data = load_schedule()
        for m in data["matches"]:
            if m["id"] == match_id:
                m["score_a"] = int(score_a)
                m["score_b"] = int(score_b)
                m["status"] = status
                save_schedule(data)
                return {"ok": True, "match": m}
        raise ValueError(f"Match {match_id} not found")


def get_schedule(date=None, stage=None):
    """Get schedule with optional filtering."""
    try:
        conn = get_connection()

        where_clauses = []
        params = {}

        if date:
            where_clauses.append("m.date = $date")
            params["date"] = date
        if stage:
            where_clauses.append("m.stage = $stage")
            params["stage"] = stage

        where_str = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""

        result = conn.execute(
            f"MATCH (m:Match) {where_str} "
            f"OPTIONAL MATCH (ta:Team)-[:PLAYS_IN {{side: 'a'}}]->(m) "
            f"OPTIONAL MATCH (tb:Team)-[:PLAYS_IN {{side: 'b'}}]->(m) "
            f"RETURN m.match_id, m.stage, m.group_name, m.round, m.date, m.time, m.venue, "
            f"m.status, m.score_a, m.score_b, m.preview, m.paul_pick, m.analysis_report, "
            f"ta.name AS team_a, tb.name AS team_b "
            f"ORDER BY m.date, m.time",
            parameters=params
        )

        matches = []
        for row in result:
            teams = {"a": row[13], "b": row[14]}
            match_dict = _match_row_to_dict(row[:13], teams)
            matches.append(match_dict)

        return {
            "meta": {"updated_at": datetime.now().isoformat() + "Z", "current_stage": stage or "group"},
            "matches": matches
        }
    except Exception:
        # Fallback to JSON
        data = load_schedule()
        matches = data["matches"]
        if date:
            matches = [m for m in matches if m["date"] == date]
        if stage:
            matches = [m for m in matches if m["stage"] == stage]
        return {"meta": data["meta"], "matches": matches}
