"""Schedule management for World Cup 2026.

Loads match schedule from data/schedule.json, computes standings,
and provides today/yesterday/tomorrow match views.
"""

import json
import os
from datetime import datetime, timedelta

_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
_SCHEDULE_PATH = os.path.join(_DATA_DIR, "schedule.json")

_cache = None
_cache_mtime = 0


def _load():
    global _cache, _cache_mtime
    mtime = os.path.getmtime(_SCHEDULE_PATH)
    if _cache and mtime == _cache_mtime:
        return _cache
    with open(_SCHEDULE_PATH, encoding="utf-8") as f:
        _cache = json.load(f)
    _cache_mtime = mtime
    return _cache


def load_schedule():
    return _load()


def save_schedule(data):
    global _cache, _cache_mtime
    with open(_SCHEDULE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    _cache = data
    _cache_mtime = os.path.getmtime(_SCHEDULE_PATH)


def get_matches_by_date(date_str):
    data = _load()
    return [m for m in data["matches"] if m["date"] == date_str]


def get_today_matches(date_str=None):
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    yesterday = (dt - timedelta(days=1)).strftime("%Y-%m-%d")
    tomorrow = (dt + timedelta(days=1)).strftime("%Y-%m-%d")

    data = _load()
    today = [m for m in data["matches"] if m["date"] == date_str]
    yest = [m for m in data["matches"] if m["date"] == yesterday]
    tmrw = [m for m in data["matches"] if m["date"] == tomorrow]

    stage = data["meta"].get("current_stage", "group")

    next_match_date = None
    if not today:
        future = sorted(set(
            m["date"] for m in data["matches"]
            if m["date"] > date_str and m["status"] == "upcoming"
        ))
        if future:
            next_match_date = future[0]

    return {
        "date": date_str,
        "stage": stage,
        "matches": today,
        "yesterday": yest,
        "tomorrow": tmrw,
        "next_match_date": next_match_date,
    }


def get_standings():
    data = _load()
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

    all_groups_data = _load()
    all_group_teams = {}
    for m in all_groups_data["matches"]:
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
    """Persist arbitrary fields (preview, paul_pick) into a match record."""
    data = _load()
    for m in data["matches"]:
        if m["id"] == match_id:
            m.update(fields)
            save_schedule(data)
            return
    raise ValueError(f"Match {match_id} not found")


def update_result(match_id, score_a, score_b):
    data = _load()
    for m in data["matches"]:
        if m["id"] == match_id:
            m["score_a"] = int(score_a)
            m["score_b"] = int(score_b)
            m["status"] = "finished"
            save_schedule(data)
            return {"ok": True, "match": m}
    raise ValueError(f"Match {match_id} not found")


def get_schedule(date=None, stage=None):
    data = _load()
    matches = data["matches"]
    if date:
        matches = [m for m in matches if m["date"] == date]
    if stage:
        matches = [m for m in matches if m["stage"] == stage]
    return {"meta": data["meta"], "matches": matches}
