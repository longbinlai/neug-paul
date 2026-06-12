"""Core graph analysis functions for World Cup 2026.

Uses the full Wikidata dataset (375K players, 971K historical transfer edges)
plus the 1,245 WC squad members with current club and team relationships.
"""

import csv
import math
import os
import random
import time
import unicodedata
from collections import defaultdict, deque

from .db import get_connection

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GROUPS_CSV = os.path.join(_PROJECT_ROOT, "data", "wc2026_groups.csv")


def _load_groups():
    groups = {}
    if not os.path.exists(GROUPS_CSV):
        return groups
    with open(GROUPS_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            teams = [row["team1"], row["team2"], row["team3"], row["team4"]]
            groups[row["group_name"]] = teams
    return groups


def _normalize(s):
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def _resolve_player(conn, name):
    # Exact match among WC players first
    result = conn.execute(
        'MATCH (p:Player) WHERE p.name = $name AND p.is_wc_player = true RETURN p.name',
        parameters={"name": name},
    )
    rows = list(result)
    if rows:
        return rows[0][0]

    # Fuzzy match among WC players (before trying non-WC exact match)
    norm = _normalize(name)
    result = conn.execute("MATCH (p:Player) WHERE p.is_wc_player = true RETURN p.name")
    candidates = []
    for row in result:
        if norm in _normalize(row[0]):
            candidates.append(row[0])
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        exact = [c for c in candidates if _normalize(c) == norm]
        if len(exact) == 1:
            return exact[0]
        raise ValueError(f"Ambiguous name '{name}'. Matches: {candidates[:10]}")

    # Fall back to exact match among all players
    result = conn.execute(
        'MATCH (p:Player) WHERE p.name = $name RETURN p.name',
        parameters={"name": name},
    )
    rows = list(result)
    if rows:
        return rows[0][0]

    raise ValueError(f"Player '{name}' not found.")


def _resolve_team(conn, name):
    result = conn.execute(
        'MATCH (t:Team) WHERE t.name = $name RETURN t.name',
        parameters={"name": name},
    )
    rows = list(result)
    if rows:
        return rows[0][0]

    norm = _normalize(name)
    result = conn.execute("MATCH (t:Team) RETURN t.name")
    candidates = []
    for row in result:
        if norm in _normalize(row[0]):
            candidates.append(row[0])
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        raise ValueError(f"Ambiguous team '{name}'. Matches: {candidates[:10]}")
    raise ValueError(f"Team '{name}' not found.")


_CLUB_ALIASES = {
    "arsenal": "Arsenal F.C.",
    "barcelona": "Fc Barcelona",
    "liverpool": "Liverpool F.C.",
    "juventus": "Juventus FC",
    "real madrid": "Real Madrid Club de Fútbol",
    "anderlecht": "R.S.C. Anderlecht",
    "slavia prague": "SK Slavia Prague",
    "rc strasbourg": "RC Strasbourg Alsace",
    "botafogo": "Botafogo F.R.",
    "bayer leverkusen": "Bayer 04 Leverkusen",
    "brighton": "Brighton & Hove Albion F.C.",
    "celta vigo": "RC Celta de Vigo",
    "hoffenheim": "TSG 1899 Hoffenheim",
    "red star belgrade": "FK Crvena zvezda",
    "man city": "Manchester City",
    "man united": "Manchester United",
    "psg": "Paris Saint-Germain FC",
    "bayern": "FC Bayern Munich",
    "dortmund": "Borussia Dortmund",
    "atletico madrid": "Atlético de Madrid",
    "inter milan": "Inter Milan",
}


def _resolve_club(conn, name):
    alias = _CLUB_ALIASES.get(_normalize(name))
    if alias:
        result = conn.execute(
            'MATCH (c:Club) WHERE c.name = $name RETURN c.name',
            parameters={"name": alias},
        )
        rows = list(result)
        if rows:
            return rows[0][0]

    result = conn.execute(
        'MATCH (c:Club) WHERE c.name = $name RETURN c.name',
        parameters={"name": name},
    )
    rows = list(result)
    if rows:
        return rows[0][0]

    norm = _normalize(name)
    result = conn.execute("MATCH (c:Club) RETURN c.name LIMIT 5000")
    candidates = []
    for row in result:
        if norm in _normalize(row[0]):
            candidates.append(row[0])
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        exact = [c for c in candidates if _normalize(c) == norm]
        if len(exact) == 1:
            return exact[0]
        raise ValueError(f"Ambiguous club '{name}'. Matches: {candidates[:10]}")
    raise ValueError(f"Club '{name}' not found.")


# ---------------------------------------------------------------------------
# Connection graph (WC players only, via current + historical clubs + teams)
# ---------------------------------------------------------------------------

def _build_connection_graph(conn):
    """Build WC player neighbor graph via current clubs, historical clubs, and teams.

    Two WC players are neighbors if they share any club (current or historical)
    or the same national team.
    """
    neighbors = defaultdict(list)

    # Current club connections (PLAYS_FOR)
    result = conn.execute(
        "MATCH (p:Player)-[:PLAYS_FOR]->(c:Club) "
        "WHERE p.is_wc_player = true RETURN p.name, c.name"
    )
    club_to_players = defaultdict(list)
    for row in result:
        club_to_players[row[1]].append(row[0])

    for club, players in club_to_players.items():
        for i, p1 in enumerate(players):
            for p2 in players[i + 1:]:
                neighbors[p1].append((p2, "club", club))
                neighbors[p2].append((p1, "club", club))

    # Historical club connections (PLAYED_FOR) — only between WC players
    result = conn.execute(
        "MATCH (p:Player)-[:PLAYED_FOR]->(c:Club) "
        "WHERE p.is_wc_player = true RETURN p.name, c.name"
    )
    hist_club_to_players = defaultdict(list)
    for row in result:
        hist_club_to_players[row[1]].append(row[0])

    for club, players in hist_club_to_players.items():
        if len(players) < 2:
            continue
        for i, p1 in enumerate(players):
            for p2 in players[i + 1:]:
                neighbors[p1].append((p2, "club", club))
                neighbors[p2].append((p1, "club", club))

    # Team connections
    result = conn.execute(
        "MATCH (p:Player)-[:REPRESENTS]->(t:Team) RETURN p.name, t.name"
    )
    team_to_players = defaultdict(list)
    for row in result:
        team_to_players[row[1]].append(row[0])

    for team, players in team_to_players.items():
        for i, p1 in enumerate(players):
            for p2 in players[i + 1:]:
                neighbors[p1].append((p2, "team", team))
                neighbors[p2].append((p1, "team", team))

    return neighbors


def _bfs_connect(start, end, neighbors):
    visited = {start}
    queue = deque([(start, [])])

    while queue:
        current, links = queue.popleft()
        for neighbor, link_type, link_name in neighbors.get(current, []):
            if neighbor in visited:
                continue
            visited.add(neighbor)
            new_links = links + [{
                "from": current,
                "via_type": link_type,
                "via_name": link_name,
                "to": neighbor,
            }]
            if neighbor == end:
                path = [{"player": start}]
                for link in new_links:
                    path.append({link["via_type"]: link["via_name"]})
                    path.append({"player": link["to"]})
                return {
                    "player_a": start, "player_b": end,
                    "distance": len(new_links), "path": path, "links": new_links,
                }
            queue.append((neighbor, new_links))

    return {
        "player_a": start, "player_b": end,
        "distance": -1, "path": [], "links": [], "error": "No connection found",
    }


def find_connection(player_a, player_b, db_path=None):
    conn = get_connection(db_path)
    player_a = _resolve_player(conn, player_a)
    player_b = _resolve_player(conn, player_b)

    if player_a == player_b:
        return {
            "player_a": player_a, "player_b": player_b,
            "distance": 0, "path": [{"player": player_a}], "links": [],
        }

    neighbors = _build_connection_graph(conn)
    return _bfs_connect(player_a, player_b, neighbors)


# ---------------------------------------------------------------------------
# Match X-Ray (updated with historical pairs)
# ---------------------------------------------------------------------------

def match_xray(team_a, team_b, db_path=None):
    conn = get_connection(db_path)
    team_a = _resolve_team(conn, team_a)
    team_b = _resolve_team(conn, team_b)

    # Current shared clubs
    result = conn.execute(
        'MATCH (p1:Player)-[:REPRESENTS]->(t1:Team {name: $team_a}), '
        '      (p2:Player)-[:REPRESENTS]->(t2:Team {name: $team_b}), '
        '      (p1)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2) '
        'RETURN p1.name, p2.name, c.name',
        parameters={"team_a": team_a, "team_b": team_b},
    )

    current_clubs = set()
    current_pairs = []
    for row in result:
        current_clubs.add(row[2])
        current_pairs.append({"player_a": row[0], "player_b": row[1], "club": row[2], "type": "current"})

    # Historical shared clubs (via PLAYED_FOR)
    result = conn.execute(
        'MATCH (p1:Player)-[:REPRESENTS]->(t1:Team {name: $team_a}), '
        '      (p2:Player)-[:REPRESENTS]->(t2:Team {name: $team_b}), '
        '      (p1)-[r1:PLAYED_FOR]->(c:Club)<-[r2:PLAYED_FOR]-(p2) '
        'RETURN p1.name, p2.name, c.name, r1.start_year, r1.end_year, r2.start_year, r2.end_year',
        parameters={"team_a": team_a, "team_b": team_b},
    )

    hist_clubs = set()
    hist_pairs = []
    seen_pairs = set()
    for row in result:
        p1, p2, club = row[0], row[1], row[2]
        s1, e1, s2, e2 = row[3], row[4], row[5], row[6]
        hist_clubs.add(club)
        key = (p1, p2, club)
        if key in seen_pairs:
            continue
        seen_pairs.add(key)

        overlap_start = max(s1 or 0, s2 or 0)
        overlap_end = min(e1 or 2026, e2 or 2026)
        overlapped = overlap_start > 0 and overlap_start <= overlap_end

        hist_pairs.append({
            "player_a": p1, "player_b": p2, "club": club,
            "type": "historical",
            "years_a": f"{s1 or '?'}-{e1 or 'now'}",
            "years_b": f"{s2 or '?'}-{e2 or 'now'}",
            "overlapped": overlapped,
            "overlap_years": max(0, overlap_end - overlap_start) if overlapped else 0,
        })

    all_clubs = current_clubs | hist_clubs
    all_pairs = current_pairs + hist_pairs
    overlapping_pairs = [p for p in hist_pairs if p.get("overlapped")]

    # Bridge player
    player_connections = defaultdict(int)
    for p in all_pairs:
        player_connections[p["player_a"]] += 1
        player_connections[p["player_b"]] += 1

    bridge = None
    if player_connections:
        bridge_name = max(player_connections, key=player_connections.get)
        bridge_clubs = set()
        bridge_team = None
        for p in all_pairs:
            if p["player_a"] == bridge_name:
                bridge_clubs.add(p["club"])
            elif p["player_b"] == bridge_name:
                bridge_clubs.add(p["club"])

        result = conn.execute(
            'MATCH (p:Player {name: $bridge_name})-[:REPRESENTS]->(t:Team) RETURN t.name',
            parameters={"bridge_name": bridge_name},
        )
        rows = list(result)
        bridge_team = rows[0][0] if rows else None

        bridge = {
            "name": bridge_name, "team": bridge_team,
            "connections": player_connections[bridge_name],
            "via_clubs": sorted(bridge_clubs),
        }

    # Familiarity
    result_a = conn.execute(
        'MATCH (p:Player)-[:REPRESENTS]->(t:Team {name: $team_a}), '
        '      (p)-[:PLAYS_FOR]->(c:Club) RETURN count(DISTINCT c)',
        parameters={"team_a": team_a},
    )
    total_clubs_a = list(result_a)[0][0]
    result_b = conn.execute(
        'MATCH (p:Player)-[:REPRESENTS]->(t:Team {name: $team_b}), '
        '      (p)-[:PLAYS_FOR]->(c:Club) RETURN count(DISTINCT c)',
        parameters={"team_b": team_b},
    )
    total_clubs_b = list(result_b)[0][0]
    max_possible = min(total_clubs_a, total_clubs_b)
    familiarity = min(round(len(all_clubs) / max(max_possible, 1) * 10, 1), 10.0)

    # Rank
    result_all = conn.execute(
        'MATCH (p1:Player)-[:REPRESENTS]->(t1:Team), '
        '      (p2:Player)-[:REPRESENTS]->(t2:Team), '
        '      (p1)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2) '
        'WHERE t1.name < t2.name '
        'RETURN t1.name, t2.name, count(DISTINCT c) AS shared ORDER BY shared DESC'
    )
    all_matchups = list(result_all)
    rank = 1
    for row in all_matchups:
        if (row[0] == team_a and row[1] == team_b) or (row[0] == team_b and row[1] == team_a):
            break
        rank += 1

    return {
        "team_a": team_a, "team_b": team_b,
        "shared_clubs": sorted(all_clubs),
        "num_shared_clubs": len(all_clubs),
        "num_current_clubs": len(current_clubs),
        "num_historical_clubs": len(hist_clubs),
        "teammate_pairs": len(all_pairs),
        "current_pairs": len(current_pairs),
        "historical_pairs": len(hist_pairs),
        "overlapping_pairs": len(overlapping_pairs),
        "familiarity_index": familiarity,
        "rank": rank, "total_matchups": len(all_matchups),
        "bridge_player": bridge,
        "sample_pairs": all_pairs[:10],
        "sample_overlapping": overlapping_pairs[:10],
    }


# ---------------------------------------------------------------------------
# Team DNA
# ---------------------------------------------------------------------------

def team_dna(team_name, db_path=None):
    conn = get_connection(db_path)
    team_name = _resolve_team(conn, team_name)

    result = conn.execute(
        'MATCH (p:Player)-[:REPRESENTS]->(t:Team {name: $team_name}), '
        '      (p)-[:PLAYS_FOR]->(c:Club) '
        'RETURN p.name, p.position, c.name ORDER BY c.name, p.name',
        parameters={"team_name": team_name},
    )

    club_players = defaultdict(list)
    player_info = {}
    for row in result:
        club_players[row[2]].append(row[0])
        player_info[row[0]] = {"position": row[1], "club": row[2]}

    factions = []
    lone_wolves = []
    faction_players = set()
    for club, players in sorted(club_players.items(), key=lambda x: -len(x[1])):
        if len(players) >= 2:
            factions.append({"club": club, "players": players, "count": len(players)})
            faction_players.update(players)
        else:
            lone_wolves.extend(players)

    total = len(player_info)
    cohesion = round(len(faction_players) / max(total, 1) * 100, 1)

    result = conn.execute(
        'MATCH (t:Team {name: $team_name}) '
        'RETURN t.fifa_ranking, t.confederation, t.group_name',
        parameters={"team_name": team_name},
    )
    meta = list(result)

    return {
        "team": team_name,
        "fifa_ranking": meta[0][0] if meta else None,
        "confederation": meta[0][1] if meta else None,
        "group": meta[0][2] if meta else None,
        "total_players": total,
        "factions": factions,
        "lone_wolves": lone_wolves,
        "num_lone_wolves": len(lone_wolves),
        "cohesion_pct": cohesion,
        "num_clubs": len(club_players),
    }


# ---------------------------------------------------------------------------
# Dark Horses
# ---------------------------------------------------------------------------

def find_dark_horses(db_path=None):
    conn = get_connection(db_path)

    result = conn.execute(
        'MATCH (p:Player)-[:PLAYS_FOR]->(c:Club), (p)-[:REPRESENTS]->(t:Team) '
        'RETURN c.name, count(DISTINCT t) AS num_teams'
    )
    club_power = {}
    for row in result:
        club_power[row[0]] = row[1]

    result = conn.execute(
        'MATCH (p:Player)-[:REPRESENTS]->(t:Team), (p)-[:PLAYS_FOR]->(c:Club) '
        'RETURN t.name, t.fifa_ranking, t.confederation, c.name'
    )
    team_data = defaultdict(lambda: {"clubs": [], "ranking": 0, "conf": ""})
    for row in result:
        team_data[row[0]]["clubs"].append(row[3])
        team_data[row[0]]["ranking"] = row[1]
        team_data[row[0]]["conf"] = row[2]

    teams = []
    for tname, data in team_data.items():
        power = sum(club_power.get(c, 1) for c in data["clubs"])
        avg = round(power / max(len(data["clubs"]), 1), 2)
        teams.append({
            "team": tname, "fifa_ranking": data["ranking"],
            "confederation": data["conf"], "graph_power": power,
            "avg_club_reach": avg, "num_clubs": len(set(data["clubs"])),
        })

    teams.sort(key=lambda x: -x["graph_power"])
    for i, t in enumerate(teams):
        t["graph_rank"] = i + 1
        t["gap"] = t["fifa_ranking"] - t["graph_rank"]

    dark_horses = sorted(teams, key=lambda x: -x["gap"])
    return {
        "teams": teams,
        "dark_horses": [t for t in dark_horses if t["gap"] > 0][:10],
        "overrated": [t for t in dark_horses if t["gap"] < 0][-5:],
    }


# ---------------------------------------------------------------------------
# Club Empires
# ---------------------------------------------------------------------------

def club_empires(db_path=None):
    conn = get_connection(db_path)

    result = conn.execute(
        'MATCH (p:Player)-[:PLAYS_FOR]->(c:Club), (p)-[:REPRESENTS]->(t:Team) '
        'RETURN c.name, count(DISTINCT t) AS num_teams, count(DISTINCT p) AS num_players '
        'ORDER BY num_teams DESC, num_players DESC'
    )

    clubs = []
    for row in result:
        score = round(row[1] * math.sqrt(row[2]), 1)
        clubs.append({
            "club": row[0], "num_teams": row[1],
            "num_players": row[2], "empire_score": score,
        })

    clubs.sort(key=lambda x: -x["empire_score"])

    big_clubs = {
        "Manchester City", "Real Madrid", "Barcelona", "Bayern Munich",
        "Paris Saint-Germain", "Liverpool", "Chelsea", "Arsenal",
        "Manchester United", "Juventus", "Inter Milan", "AC Milan",
        "Atletico Madrid", "Borussia Dortmund", "Tottenham Hotspur",
    }
    surprises = [c for c in clubs if c["num_teams"] >= 4 and c["club"] not in big_clubs]

    return {"rankings": clubs[:20], "surprises": surprises[:5], "total_clubs": len(clubs)}


# ---------------------------------------------------------------------------
# Graph Stats (updated for full data)
# ---------------------------------------------------------------------------

def graph_stats(db_path=None):
    conn = get_connection(db_path)

    counts = {}
    for label in ["Player", "Team", "Club", "`Group`"]:
        result = conn.execute(f"MATCH (n:{label}) RETURN count(n)")
        counts[label.strip("`")] = list(result)[0][0]

    edge_counts = {}
    for rel in ["PLAYED_FOR", "PLAYS_FOR", "REPRESENTS", "IN_GROUP"]:
        result = conn.execute(f"MATCH ()-[r:{rel}]->() RETURN count(r)")
        edge_counts[rel] = list(result)[0][0]

    # WC player count
    result = conn.execute("MATCH (p:Player) WHERE p.is_wc_player = true RETURN count(p)")
    wc_count = list(result)[0][0]

    # Most diverse team
    result = conn.execute(
        'MATCH (p:Player)-[:REPRESENTS]->(t:Team), (p)-[:PLAYS_FOR]->(c:Club) '
        'RETURN t.name, count(DISTINCT c) AS num_clubs ORDER BY num_clubs DESC'
    )
    team_clubs = list(result)
    max_clubs_team = team_clubs[0] if team_clubs else None

    # Sample shortest path distances (WC players only)
    import random
    neighbors = _build_connection_graph(conn)
    all_players = list(neighbors.keys())
    distances = []
    sample_size = min(50, len(all_players))
    sampled = random.sample(all_players, sample_size)
    for p in sampled:
        target = random.choice(all_players)
        if target == p:
            continue
        r = _bfs_connect(p, target, neighbors)
        if r["distance"] > 0:
            distances.append(r["distance"])

    avg_distance = round(sum(distances) / max(len(distances), 1), 2) if distances else None

    # Historical richness: avg clubs per WC player
    result = conn.execute(
        "MATCH (p:Player)-[:PLAYED_FOR]->(c:Club) "
        "WHERE p.is_wc_player = true "
        "RETURN p.name, count(DISTINCT c) AS num_clubs ORDER BY num_clubs DESC"
    )
    player_hist = list(result)
    avg_hist_clubs = round(sum(r[1] for r in player_hist) / max(len(player_hist), 1), 1) if player_hist else 0
    max_hist_player = player_hist[0] if player_hist else None

    return {
        "nodes": counts,
        "edges": edge_counts,
        "total_nodes": sum(counts.values()),
        "total_edges": sum(edge_counts.values()),
        "wc_players": wc_count,
        "most_diverse_team": {
            "name": max_clubs_team[0], "num_clubs": max_clubs_team[1],
        } if max_clubs_team else None,
        "avg_player_distance": avg_distance,
        "max_player_distance": max(distances) if distances else None,
        "sample_size": len(distances),
        "avg_historical_clubs_per_wc_player": avg_hist_clubs,
        "most_traveled_player": {
            "name": max_hist_player[0], "num_clubs": max_hist_player[1],
        } if max_hist_player else None,
    }


# ---------------------------------------------------------------------------
# Team Graph Power
# ---------------------------------------------------------------------------

def _team_graph_power(conn):
    result = conn.execute(
        'MATCH (p:Player)-[:PLAYS_FOR]->(c:Club), (p)-[:REPRESENTS]->(t:Team) '
        'RETURN c.name, count(DISTINCT t) AS num_teams'
    )
    club_reach = {}
    for row in result:
        club_reach[row[0]] = row[1]

    result = conn.execute(
        'MATCH (p:Player)-[:REPRESENTS]->(t:Team), (p)-[:PLAYS_FOR]->(c:Club) '
        'RETURN t.name, t.fifa_ranking, t.confederation, t.group_name, c.name'
    )
    teams = defaultdict(lambda: {"clubs": [], "ranking": 0, "conf": "", "group": ""})
    for row in result:
        teams[row[0]]["clubs"].append(row[4])
        teams[row[0]]["ranking"] = row[1]
        teams[row[0]]["conf"] = row[2]
        teams[row[0]]["group"] = row[3]

    power_list = []
    for tname, data in teams.items():
        power = sum(club_reach.get(c, 1) for c in data["clubs"])
        unique = len(set(data["clubs"]))
        power_list.append({
            "team": tname, "graph_power": power, "fifa_ranking": data["ranking"],
            "confederation": data["conf"], "group": data["group"],
            "num_clubs": unique,
            "avg_club_reach": round(power / max(unique, 1), 2),
        })

    power_list.sort(key=lambda x: -x["graph_power"])
    for i, t in enumerate(power_list):
        t["graph_rank"] = i + 1

    return {t["team"]: t for t in power_list}


# ---------------------------------------------------------------------------
# Predict Match
# ---------------------------------------------------------------------------

def predict_match(team_a, team_b, db_path=None):
    conn = get_connection(db_path)
    team_a = _resolve_team(conn, team_a)
    team_b = _resolve_team(conn, team_b)
    t0 = time.time()

    power = _team_graph_power(conn)
    pa, pb = power[team_a], power[team_b]
    dna_a, dna_b = team_dna(team_a), team_dna(team_b)
    xray = match_xray(team_a, team_b)

    max_power = max(pa["graph_power"], pb["graph_power"], 1)
    power_score_a = pa["graph_power"] / max_power
    power_score_b = pb["graph_power"] / max_power

    max_rank = max(pa["fifa_ranking"], pb["fifa_ranking"], 1)
    fifa_score_a = 1 - (pa["fifa_ranking"] - 1) / max(max_rank, 1)
    fifa_score_b = 1 - (pb["fifa_ranking"] - 1) / max(max_rank, 1)

    cohesion_a = dna_a["cohesion_pct"] / 100
    cohesion_b = dna_b["cohesion_pct"] / 100

    familiarity_boost = xray["familiarity_index"] / 10 * 0.1

    score_a = (power_score_a * 0.35 + fifa_score_a * 0.35 + cohesion_a * 0.2
               + familiarity_boost * (1 if pa["graph_power"] > pb["graph_power"] else -1) * 0.1)
    score_b = (power_score_b * 0.35 + fifa_score_b * 0.35 + cohesion_b * 0.2
               + familiarity_boost * (1 if pb["graph_power"] > pa["graph_power"] else -1) * 0.1)

    total = score_a + score_b
    conf_a = round(score_a / max(total, 0.01) * 100)
    conf_b = 100 - conf_a

    # Determine prediction: win/loss/draw
    # If confidence difference is small (< 5%), predict draw
    diff = abs(conf_a - conf_b)
    if diff <= 5:
        winner = "draw"
        loser = None
        confidence = 50  # Draw prediction has neutral confidence
    else:
        winner = team_a if conf_a > conf_b else team_b
        loser = team_b if winner == team_a else team_a
        confidence = max(conf_a, conf_b)
    elapsed = round((time.time() - t0) * 1000, 1)

    reasons = []
    if abs(pa["graph_power"] - pb["graph_power"]) > pa["graph_power"] * 0.15:
        stronger = team_a if pa["graph_power"] > pb["graph_power"] else team_b
        reasons.append({
            "factor": "Network Advantage", "favors": stronger,
            "detail": f"{team_a} players at clubs connecting {pa['avg_club_reach']:.1f} nations avg vs {team_b}'s {pb['avg_club_reach']:.1f}",
            "cypher": "MATCH (p)-[:REPRESENTS]->(t:Team), (p)-[:PLAYS_FOR]->(c)<-[:PLAYS_FOR]-(p2)-[:REPRESENTS]->(t2) WHERE t<>t2 RETURN t.name, count(DISTINCT t2) AS reach",
        })
    if abs(dna_a["cohesion_pct"] - dna_b["cohesion_pct"]) > 10:
        stronger = team_a if dna_a["cohesion_pct"] > dna_b["cohesion_pct"] else team_b
        weaker = team_b if stronger == team_a else team_a
        coh_s = dna_a["cohesion_pct"] if stronger == team_a else dna_b["cohesion_pct"]
        coh_w = dna_b["cohesion_pct"] if stronger == team_a else dna_a["cohesion_pct"]
        reasons.append({
            "factor": "Squad Chemistry", "favors": stronger,
            "detail": f"{stronger} cohesion {coh_s:.0f}% vs {weaker}'s {coh_w:.0f}%",
        })
    if xray["num_shared_clubs"] >= 3:
        reasons.append({
            "factor": "Familiarity", "favors": winner,
            "detail": f"{xray['num_shared_clubs']} shared clubs ({xray['num_current_clubs']} current + {xray['num_historical_clubs']} historical), {xray['overlapping_pairs']} pairs were actually teammates at the same time",
        })
    if xray["bridge_player"]:
        bp = xray["bridge_player"]
        reasons.append({
            "factor": "Key Intel", "favors": bp["team"],
            "detail": f'{bp["name"]} knows opponents from {", ".join(bp["via_clubs"][:3])}',
        })
    if not reasons:
        reasons.append({
            "factor": "Close Call", "favors": winner,
            "detail": "Graph metrics are nearly equal — could go either way",
        })

    return {
        "team_a": team_a, "team_b": team_b,
        "winner": winner, "loser": loser, "confidence": confidence,
        "score_a": round(score_a, 3), "score_b": round(score_b, 3),
        "power_a": pa, "power_b": pb,
        "cohesion_a": dna_a["cohesion_pct"], "cohesion_b": dna_b["cohesion_pct"],
        "xray_summary": {
            "shared_clubs": xray["num_shared_clubs"],
            "teammate_pairs": xray["teammate_pairs"],
            "familiarity": xray["familiarity_index"],
        },
        "reasons": reasons, "elapsed_ms": elapsed,
    }


# ---------------------------------------------------------------------------
# Simulate Tournament
# ---------------------------------------------------------------------------

def simulate_tournament(db_path=None, temperature=0.3):
    conn = get_connection(db_path)
    t0 = time.time()
    power = _team_graph_power(conn)
    groups = _load_groups()
    temperature = max(0.0, min(1.0, float(temperature)))

    all_dna = {}
    for tname in power:
        all_dna[tname] = team_dna(tname)

    def _team_score(tname):
        p = power[tname]
        d = all_dna[tname]
        return p["graph_power"] * 0.6 + (100 - p["fifa_ranking"]) * 0.3 + d["cohesion_pct"] * 0.1

    def _pick_winner(a, b):
        sa, sb = _team_score(a), _team_score(b)
        if temperature <= 0:
            return a if sa >= sb else b
        total = sa + sb
        if total == 0:
            return a if random.random() < 0.5 else b
        base_prob = sa / total
        prob_a = base_prob * (1 - temperature) + 0.5 * temperature
        return a if random.random() < prob_a else b

    def _group_rank(teams):
        if temperature <= 0:
            return sorted(teams, key=_team_score, reverse=True)
        scores = {t: _team_score(t) for t in teams}
        total = sum(scores.values()) or 1
        result = []
        remaining = list(teams)
        for _ in range(len(teams)):
            weights = []
            for t in remaining:
                base = scores[t] / total
                w = base * (1 - temperature) + (1 / len(remaining)) * temperature
                weights.append(w)
            r = random.random() * sum(weights)
            cumulative = 0
            for i, t in enumerate(remaining):
                cumulative += weights[i]
                if r <= cumulative:
                    result.append(t)
                    remaining.remove(t)
                    break
        return result

    group_results = {}
    group_narratives = {}
    for gname in sorted(groups):
        teams = groups[gname]
        ranked = _group_rank(teams)
        group_results[gname] = ranked
        best_xray, best_shared = None, -1
        for i, t1 in enumerate(teams):
            for t2 in teams[i + 1:]:
                xr = match_xray(t1, t2)
                if xr["num_shared_clubs"] > best_shared:
                    best_shared = xr["num_shared_clubs"]
                    best_xray = xr
        narrative = ""
        if best_xray and best_xray["num_shared_clubs"] > 0:
            narrative = (
                f'{best_xray["team_a"]} and {best_xray["team_b"]} share '
                f'{best_xray["num_shared_clubs"]} club(s) ({best_xray["overlapping_pairs"]} ex-teammates overlapped)'
            )
        group_narratives[gname] = narrative

    qualified = []
    third_place = []
    for gname in sorted(group_results):
        ranked = group_results[gname]
        qualified.append({"team": ranked[0], "group": gname, "position": 1})
        qualified.append({"team": ranked[1], "group": gname, "position": 2})
        third_place.append({"team": ranked[2], "group": gname, "score": _team_score(ranked[2])})

    third_place.sort(key=lambda x: -x["score"])
    for t in third_place[:8]:
        qualified.append({"team": t["team"], "group": t["group"], "position": 3})

    r32_teams = [q["team"] for q in qualified]
    r32_teams.sort(key=_team_score, reverse=True)

    knockout_rounds = []
    current_round = []
    half = len(r32_teams) // 2
    for i in range(half):
        a, b = r32_teams[i], r32_teams[-(i + 1)]
        current_round.append({"team_a": a, "team_b": b, "winner": _pick_winner(a, b)})
    knockout_rounds.append({"name": "Round of 32", "matches": current_round})

    for rname in ["Round of 16", "Quarter-finals", "Semi-finals", "Final"]:
        winners = [m["winner"] for m in current_round]
        if len(winners) < 2:
            break
        current_round = []
        for i in range(0, len(winners), 2):
            if i + 1 < len(winners):
                a, b = winners[i], winners[i + 1]
                current_round.append({"team_a": a, "team_b": b, "winner": _pick_winner(a, b)})
        knockout_rounds.append({"name": rname, "matches": current_round})

    champion = knockout_rounds[-1]["matches"][0]["winner"]
    champion_power = power.get(champion, {})
    champion_dna = all_dna.get(champion, {})
    elapsed = round((time.time() - t0) * 1000, 1)

    return {
        "group_results": dict(group_results),
        "group_narratives": group_narratives,
        "knockout_rounds": knockout_rounds,
        "champion": champion,
        "finalist": knockout_rounds[-1]["matches"][0],
        "champion_profile": {
            "graph_rank": champion_power.get("graph_rank"),
            "fifa_ranking": champion_power.get("fifa_ranking"),
            "cohesion": champion_dna.get("cohesion_pct"),
            "top_faction": champion_dna.get("factions", [{}])[0] if champion_dna.get("factions") else None,
        },
        "temperature": temperature,
        "elapsed_ms": elapsed,
    }


# ---------------------------------------------------------------------------
# NEW: Betrayal Index
# ---------------------------------------------------------------------------

def betrayal(team_a, team_b, db_path=None):
    """Find all pairs of players from opposing teams who shared a historical club.

    Ranks by 'betrayal intensity' = years of overlap at the same club.
    """
    conn = get_connection(db_path)
    team_a = _resolve_team(conn, team_a)
    team_b = _resolve_team(conn, team_b)
    t0 = time.time()

    # Current teammates facing off
    result = conn.execute(
        'MATCH (p1:Player)-[:REPRESENTS]->(t1:Team {name: $team_a}), '
        '      (p2:Player)-[:REPRESENTS]->(t2:Team {name: $team_b}), '
        '      (p1)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2) '
        'RETURN p1.name, p2.name, c.name',
        parameters={"team_a": team_a, "team_b": team_b},
    )
    current_betrayals = []
    for row in result:
        current_betrayals.append({
            "player_a": row[0], "player_b": row[1], "club": row[2],
            "type": "current_teammates",
            "years_together": "now",
            "intensity": 10,
        })

    # Historical teammates
    result = conn.execute(
        'MATCH (p1:Player)-[:REPRESENTS]->(t1:Team {name: $team_a}), '
        '      (p2:Player)-[:REPRESENTS]->(t2:Team {name: $team_b}), '
        '      (p1)-[r1:PLAYED_FOR]->(c:Club)<-[r2:PLAYED_FOR]-(p2) '
        'RETURN p1.name, p2.name, c.name, r1.start_year, r1.end_year, r2.start_year, r2.end_year',
        parameters={"team_a": team_a, "team_b": team_b},
    )

    hist_betrayals = []
    seen = set()
    for row in result:
        p1, p2, club = row[0], row[1], row[2]
        s1, e1, s2, e2 = row[3], row[4], row[5], row[6]
        key = (p1, p2, club)
        if key in seen:
            continue
        seen.add(key)

        overlap_start = max(s1 or 0, s2 or 0)
        overlap_end = min(e1 or 2026, e2 or 2026)
        overlapped = overlap_start > 0 and overlap_start <= overlap_end
        years = max(0, overlap_end - overlap_start) if overlapped else 0

        hist_betrayals.append({
            "player_a": p1, "player_b": p2, "club": club,
            "type": "historical_teammates" if overlapped else "alumni",
            "period_a": f"{s1 or '?'}-{e1 or 'now'}",
            "period_b": f"{s2 or '?'}-{e2 or 'now'}",
            "years_together": years if overlapped else 0,
            "intensity": years * 2 if overlapped else 1,
        })

    all_betrayals = current_betrayals + hist_betrayals
    all_betrayals.sort(key=lambda x: -x["intensity"])

    # Unique player pairs
    unique_pairs = set()
    for b in all_betrayals:
        unique_pairs.add((min(b["player_a"], b["player_b"]), max(b["player_a"], b["player_b"])))

    # Top betrayal: the pair with most shared history
    top = all_betrayals[0] if all_betrayals else None

    elapsed = round((time.time() - t0) * 1000, 1)

    return {
        "team_a": team_a, "team_b": team_b,
        "total_betrayals": len(all_betrayals),
        "unique_pairs": len(unique_pairs),
        "current_teammate_pairs": len(current_betrayals),
        "historical_pairs": len(hist_betrayals),
        "overlapping_pairs": len([b for b in hist_betrayals if b["type"] == "historical_teammates"]),
        "betrayals": all_betrayals[:20],
        "top_betrayal": top,
        "betrayal_index": min(round(len(unique_pairs) / 5, 1), 10.0),
        "elapsed_ms": elapsed,
    }


# ---------------------------------------------------------------------------
# NEW: Injury Impact
# ---------------------------------------------------------------------------

def injury_impact(player_name, db_path=None):
    """Simulate the impact of a player's injury on their team's graph metrics.

    Computes metrics with and without the player, showing connectivity change.
    """
    conn = get_connection(db_path)
    player_name = _resolve_player(conn, player_name)
    t0 = time.time()

    # Get the player's team
    result = conn.execute(
        'MATCH (p:Player {name: $player_name})-[:REPRESENTS]->(t:Team) RETURN t.name',
        parameters={"player_name": player_name},
    )
    rows = list(result)
    if not rows:
        raise ValueError(f"{player_name} is not on any WC team")
    team_name = rows[0][0]

    # Get player's current club
    result = conn.execute(
        'MATCH (p:Player {name: $player_name})-[:PLAYS_FOR]->(c:Club) RETURN c.name',
        parameters={"player_name": player_name},
    )
    rows = list(result)
    current_club = rows[0][0] if rows else "Unknown"

    # Get player's historical clubs
    result = conn.execute(
        'MATCH (p:Player {name: $player_name})-[r:PLAYED_FOR]->(c:Club) '
        'RETURN c.name, r.start_year, r.end_year ORDER BY r.start_year DESC',
        parameters={"player_name": player_name},
    )
    hist_clubs = [{"club": row[0], "start": row[1], "end": row[2]} for row in result]

    # Compute team DNA with player
    dna_with = team_dna(team_name)

    # Get all teammates and their club connections
    result = conn.execute(
        'MATCH (p:Player)-[:REPRESENTS]->(t:Team {name: $team_name}), '
        '      (p)-[:PLAYS_FOR]->(c:Club) '
        'RETURN p.name, c.name',
        parameters={"team_name": team_name},
    )
    teammate_clubs = defaultdict(set)
    for row in result:
        teammate_clubs[row[0]].add(row[1])

    # Connections this player provides: how many teammates share a club with this player?
    player_clubs = teammate_clubs.get(player_name, set())
    connected_teammates = set()
    for mate, clubs in teammate_clubs.items():
        if mate != player_name and clubs & player_clubs:
            connected_teammates.add(mate)

    # Historical connections: teammates who shared a historical club
    result = conn.execute(
        'MATCH (p1:Player {name: $player_name})-[:PLAYED_FOR]->(c:Club)<-[:PLAYED_FOR]-(p2:Player), '
        '      (p2)-[:REPRESENTS]->(t:Team {name: $team_name}) '
        'RETURN DISTINCT p2.name, c.name',
        parameters={"player_name": player_name, "team_name": team_name},
    )
    hist_connected = defaultdict(set)
    for row in result:
        hist_connected[row[0]].add(row[1])

    all_connected = connected_teammates | set(hist_connected.keys())

    # Compute cohesion without this player
    remaining = {m: c for m, c in teammate_clubs.items() if m != player_name}
    club_counts = defaultdict(int)
    for mate, clubs in remaining.items():
        for c in clubs:
            club_counts[c] += 1
    in_faction_without = sum(1 for mate in remaining if any(club_counts[c] >= 2 for c in remaining[mate]))
    cohesion_without = round(in_faction_without / max(len(remaining), 1) * 100, 1)

    # Most affected teammate: teammate who loses the most connections
    most_affected = None
    max_loss = 0
    for mate in connected_teammates:
        other_connections = sum(1 for m, c in teammate_clubs.items()
                               if m != player_name and m != mate and c & teammate_clubs[mate])
        if other_connections == 0:
            if max_loss == 0 or True:
                most_affected = mate
                max_loss = 1

    elapsed = round((time.time() - t0) * 1000, 1)

    return {
        "player": player_name,
        "team": team_name,
        "current_club": current_club,
        "historical_clubs": hist_clubs[:10],
        "cohesion_with": dna_with["cohesion_pct"],
        "cohesion_without": cohesion_without,
        "cohesion_drop": round(dna_with["cohesion_pct"] - cohesion_without, 1),
        "current_club_teammates": len(connected_teammates),
        "historical_club_teammates": len(hist_connected),
        "total_connected_teammates": len(all_connected),
        "total_teammates": dna_with["total_players"] - 1,
        "connectivity_pct": round(len(all_connected) / max(dna_with["total_players"] - 1, 1) * 100, 1),
        "most_affected_teammate": most_affected,
        "is_structural_pillar": len(all_connected) > dna_with["total_players"] * 0.3,
        "elapsed_ms": elapsed,
    }


# ---------------------------------------------------------------------------
# NEW: Club Civil War
# ---------------------------------------------------------------------------

def civilwar(db_path=None):
    """Find clubs whose current WC players represent the most different nations.

    These clubs have the most 'civil war' potential — teammates who will
    face each other in the World Cup.
    """
    conn = get_connection(db_path)
    t0 = time.time()

    result = conn.execute(
        'MATCH (p:Player)-[:PLAYS_FOR]->(c:Club), (p)-[:REPRESENTS]->(t:Team) '
        'RETURN c.name, p.name, t.name ORDER BY c.name'
    )

    club_data = defaultdict(list)
    for row in result:
        club_data[row[0]].append({"player": row[1], "team": row[2]})

    # Load groups for matchup calculation
    groups = _load_groups()
    group_matchups = set()
    for gname, teams in groups.items():
        for i, t1 in enumerate(teams):
            for t2 in teams[i + 1:]:
                group_matchups.add((min(t1, t2), max(t1, t2)))

    clubs = []
    for club_name, players in club_data.items():
        teams = set(p["team"] for p in players)
        if len(teams) < 2:
            continue

        # Count civil war matchups (pairs of players from different teams)
        wars = []
        for i, p1 in enumerate(players):
            for p2 in players[i + 1:]:
                if p1["team"] != p2["team"]:
                    matchup_key = (min(p1["team"], p2["team"]), max(p1["team"], p2["team"]))
                    is_group_match = matchup_key in group_matchups
                    wars.append({
                        "player_a": p1["player"], "team_a": p1["team"],
                        "player_b": p2["player"], "team_b": p2["team"],
                        "group_stage": is_group_match,
                    })

        clubs.append({
            "club": club_name,
            "num_nations": len(teams),
            "num_players": len(players),
            "num_wars": len(wars),
            "group_stage_wars": len([w for w in wars if w["group_stage"]]),
            "players": players,
            "top_wars": sorted(wars, key=lambda w: -w["group_stage"])[:5],
        })

    clubs.sort(key=lambda x: (-x["num_nations"], -x["num_wars"]))

    elapsed = round((time.time() - t0) * 1000, 1)

    return {
        "clubs": clubs[:15],
        "total_clubs_with_wars": len(clubs),
        "elapsed_ms": elapsed,
    }


# ---------------------------------------------------------------------------
# NEW: Club Alumni at the World Cup
# ---------------------------------------------------------------------------

def alumni(club_name, db_path=None):
    """Find all WC players who ever played for a given club (historically).

    Groups by national team, shows timeline of each player's stint.
    """
    conn = get_connection(db_path)
    club_name = _resolve_club(conn, club_name)
    t0 = time.time()

    # Current WC players at this club
    result = conn.execute(
        'MATCH (p:Player)-[:PLAYS_FOR]->(c:Club {name: $club_name}), '
        '      (p)-[:REPRESENTS]->(t:Team) '
        'RETURN p.name, t.name, "current" AS type',
        parameters={"club_name": club_name},
    )
    current = [{"player": row[0], "team": row[1], "type": "current"} for row in result]

    # Historical WC players at this club
    result = conn.execute(
        'MATCH (p:Player)-[r:PLAYED_FOR]->(c:Club {name: $club_name}), '
        '      (p)-[:REPRESENTS]->(t:Team) '
        'RETURN p.name, t.name, r.start_year, r.end_year',
        parameters={"club_name": club_name},
    )
    historical = []
    seen = set()
    for row in result:
        key = (row[0], row[1])
        if key in seen:
            continue
        seen.add(key)
        is_current = any(c["player"] == row[0] for c in current)
        historical.append({
            "player": row[0], "team": row[1],
            "start_year": row[2], "end_year": row[3],
            "type": "current" if is_current else "alumni",
        })

    # Combine and deduplicate
    all_players = {}
    for p in current:
        all_players[p["player"]] = {"player": p["player"], "team": p["team"], "type": "current", "stints": []}
    for p in historical:
        if p["player"] not in all_players:
            all_players[p["player"]] = {"player": p["player"], "team": p["team"], "type": "alumni", "stints": []}
        all_players[p["player"]]["stints"].append({
            "start": p["start_year"], "end": p["end_year"],
        })

    # Group by team
    by_team = defaultdict(list)
    for pdata in all_players.values():
        by_team[pdata["team"]].append(pdata)

    # Sort teams by player count
    team_list = []
    for team, players in sorted(by_team.items(), key=lambda x: -len(x[1])):
        team_list.append({
            "team": team,
            "num_players": len(players),
            "players": sorted(players, key=lambda p: -(p["stints"][0]["start"] if p["stints"] else 2026)),
        })

    elapsed = round((time.time() - t0) * 1000, 1)

    return {
        "club": club_name,
        "total_wc_alumni": len(all_players),
        "num_nations": len(by_team),
        "current_wc_players": len(current),
        "teams": team_list,
        "elapsed_ms": elapsed,
    }
