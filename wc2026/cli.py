"""CLI for World Cup 2026 graph analysis — No Strangers in the World Cup."""

import argparse
import json
import sys
import time

from . import graph
from .db import close

BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"
BLUE = "\033[34m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
CYAN = "\033[36m"
MAGENTA = "\033[35m"
WHITE = "\033[37m"


def _bar(width, fill=15):
    """Render a simple bar."""
    filled = "█" * fill
    empty = "░" * (width - fill)
    return filled + empty


def _cypher_box(query, elapsed_ms=None):
    """Print a Cypher query in a box."""
    timing = f" ({elapsed_ms}ms)" if elapsed_ms else ""
    print(f"\n  {DIM}┌─ Cypher{timing} ─{'─' * 50}{RESET}")
    for line in query.strip().split("\n"):
        print(f"  {DIM}│{RESET} {CYAN}{line}{RESET}")
    print(f"  {DIM}└{'─' * 62}{RESET}")


# ─── connect ──────────────────────────────────────────────────────────────────

def _print_connect(data):
    if data.get("error"):
        print(f"\n  No connection found between {data['player_a']} and {data['player_b']}.")
        return

    if data["distance"] == 0:
        print(f"\n  Same player: {data['player_a']}")
        return

    pa, pb = data["player_a"], data["player_b"]
    dist = data["distance"]

    print(f"\n  {BOLD}{pa}{RESET}  and  {BOLD}{pb}{RESET}")
    print(f"  are {BOLD}{YELLOW}{dist} degree{'s' if dist != 1 else ''}{RESET} apart.\n")

    # Narrative path
    for i, link in enumerate(data["links"]):
        via = link["via_name"]
        to = link["to"]
        kind = link["via_type"]
        num = f"  {DIM}Step {i+1}.{RESET}"
        if kind == "club":
            print(f"{num} They share a dressing room at {BOLD}{via}{RESET}")
            print(f"          {link['from']} and {to} are club teammates.")
        else:
            print(f"{num} They wear the same shirt for {BOLD}{via}{RESET}")
            print(f"          {link['from']} and {to} are international teammates.")

    print(f"\n  {DIM}In football, nobody is a stranger.{RESET}")

    _cypher_box(
        'MATCH path = (a:Player)-[:PLAYS_FOR|REPRESENTS*1..6]-(b:Player)\n'
        f'WHERE a.name = "{pa}" AND b.name = "{pb}"\n'
        'RETURN path ORDER BY length(path) LIMIT 1'
    )


# ─── predict ──────────────────────────────────────────────────────────────────

def _print_predict(data):
    ta, tb = data["team_a"], data["team_b"]
    winner = data["winner"]
    conf = data["confidence"]
    loser = data["loser"]

    print(f"\n  {BOLD}{ta}  vs  {tb}{RESET}\n")

    # Confidence bar
    ca = data["score_a"] / max(data["score_a"] + data["score_b"], 0.01)
    cb = 1 - ca
    bar_len = 40
    fill_a = max(1, round(ca * bar_len))
    fill_b = bar_len - fill_a
    bar_a = f"{GREEN}{'█' * fill_a}{RESET}"
    bar_b = f"{RED}{'█' * fill_b}{RESET}"
    print(f"  {ta:<20} {bar_a}{bar_b} {tb:>20}")
    conf_a = round(ca * 100)
    conf_b = 100 - conf_a
    print(f"  {conf_a}%{' ' * (38 - len(str(conf_a)) - len(str(conf_b)))}{conf_b}%\n")

    print(f"  {BOLD}Graph verdict: {GREEN}{winner} wins{RESET} ({conf}% confidence)\n")

    # Reasoning
    for r in data["reasons"]:
        factor = r["factor"]
        favors = r["favors"]
        detail = r["detail"]
        icon = {"Network Advantage": "📊", "Squad Chemistry": "🧬",
                "Familiarity": "🤝", "Key Intel": "🔑", "Close Call": "⚖️"}.get(factor, "•")
        color = GREEN if favors == winner else RED
        print(f"  {icon}  {BOLD}{factor}{RESET} → favors {color}{favors}{RESET}")
        print(f"      {DIM}{detail}{RESET}")
        if "cypher" in r:
            print(f"      {DIM}Cypher: {r['cypher'][:80]}...{RESET}")
        print()

    # Power comparison
    pa, pb = data["power_a"], data["power_b"]
    print(f"  {DIM}┌─────────────────────────┬────────────┬────────────┐{RESET}")
    print(f"  {DIM}│{RESET} {'Metric':<23} {DIM}│{RESET} {ta:<10} {DIM}│{RESET} {tb:<10} {DIM}│{RESET}")
    print(f"  {DIM}├─────────────────────────┼────────────┼────────────┤{RESET}")
    print(f"  {DIM}│{RESET} {'FIFA Ranking':<23} {DIM}│{RESET} {'#' + str(pa['fifa_ranking']):<10} {DIM}│{RESET} {'#' + str(pb['fifa_ranking']):<10} {DIM}│{RESET}")
    print(f"  {DIM}│{RESET} {'Graph Power Rank':<23} {DIM}│{RESET} {'#' + str(pa['graph_rank']):<10} {DIM}│{RESET} {'#' + str(pb['graph_rank']):<10} {DIM}│{RESET}")
    print(f"  {DIM}│{RESET} {'Avg Club Reach':<23} {DIM}│{RESET} {pa['avg_club_reach']:<10} {DIM}│{RESET} {pb['avg_club_reach']:<10} {DIM}│{RESET}")
    print(f"  {DIM}│{RESET} {'Squad Cohesion':<23} {DIM}│{RESET} {str(data['cohesion_a'])+'%':<10} {DIM}│{RESET} {str(data['cohesion_b'])+'%':<10} {DIM}│{RESET}")
    print(f"  {DIM}│{RESET} {'Shared Clubs':<23} {DIM}│{RESET} {data['xray_summary']['shared_clubs']:<10} {DIM}│{RESET} {'':<10} {DIM}│{RESET}")
    print(f"  {DIM}└─────────────────────────┴────────────┴────────────┘{RESET}")
    print(f"\n  {DIM}Computed in {data['elapsed_ms']}ms by NeuG graph engine.{RESET}")


# ─── simulate ────────────────────────────────────────────────────────────────

def _print_simulate(data):
    print(f"\n  {BOLD}{'═' * 58}{RESET}")
    print(f"  {BOLD}  🏆  WORLD CUP 2026 — GRAPH SIMULATION  🏆{RESET}")
    print(f"  {BOLD}{'═' * 58}{RESET}")
    print(f"\n  {DIM}The graph has analyzed 1,245 players across 451 clubs.")
    print(f"  Network power, squad chemistry, and club intelligence")
    print(f"  determine who lifts the trophy.{RESET}\n")

    # Group stage
    print(f"  {BOLD}GROUP STAGE{RESET}")
    print(f"  {DIM}{'─' * 55}{RESET}")
    for gname in sorted(data["group_results"]):
        teams = data["group_results"][gname]
        adv = f"{GREEN}✓{RESET}"
        out = f"{RED}✗{RESET}"
        line = f"  Group {BOLD}{gname}{RESET}: "
        for i, t in enumerate(teams):
            marker = adv if i < 2 else f"{YELLOW}?{RESET}" if i == 2 else out
            sep = ", " if i < 3 else ""
            line += f"{marker} {t}{sep}"
        print(line)

        narrative = data["group_narratives"].get(gname, "")
        if narrative:
            print(f"          {DIM}{narrative}{RESET}")

    # Knockout rounds
    for rnd in data["knockout_rounds"]:
        print(f"\n  {BOLD}{rnd['name'].upper()}{RESET}")
        print(f"  {DIM}{'─' * 55}{RESET}")
        for m in rnd["matches"]:
            winner = m["winner"]
            loser = m["team_b"] if winner == m["team_a"] else m["team_a"]
            if rnd["name"] == "Final":
                print(f"  🏟️  {BOLD}{m['team_a']}{RESET}  vs  {BOLD}{m['team_b']}{RESET}")
            else:
                print(f"  {m['team_a']:<20} vs {m['team_b']:<20} → {GREEN}{winner}{RESET}")

    # Champion
    champ = data["champion"]
    profile = data["champion_profile"]
    print(f"\n  {BOLD}{'═' * 58}{RESET}")
    print(f"\n  🏆  {BOLD}{YELLOW}{champ} wins the 2026 FIFA World Cup{RESET}")
    print()
    if profile.get("top_faction"):
        f = profile["top_faction"]
        print(f"  The graph's reasoning:")
        print(f"    FIFA Ranking: #{profile['fifa_ranking']}")
        print(f"    Graph Power Rank: #{profile['graph_rank']}")
        print(f"    Squad Cohesion: {profile['cohesion']}%")
        print(f"    Core: {f['club']} ({f['count']} players)")
    print(f"\n  {DIM}\"The team that knows each other best, wins.\"")
    print(f"  Full simulation computed in {data['elapsed_ms']}ms by NeuG.{RESET}")

    _cypher_box(
        "-- Graph Power: club network reach per team\n"
        "MATCH (p:Player)-[:REPRESENTS]->(t:Team),\n"
        "      (p)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2:Player)-[:REPRESENTS]->(t2:Team)\n"
        "WHERE t <> t2\n"
        "RETURN t.name, count(DISTINCT t2) AS reach ORDER BY reach DESC",
        data["elapsed_ms"],
    )


# ─── xray ─────────────────────────────────────────────────────────────────────

def _print_xray(data):
    ta, tb = data["team_a"], data["team_b"]
    print(f"\n  {BOLD}Match X-Ray: {ta} vs {tb}{RESET}\n")

    if data["num_shared_clubs"] == 0:
        print(f"  These two teams share {BOLD}zero{RESET} club connections.")
        print(f"  They are true strangers. When they step on the pitch,")
        print(f"  neither side knows the other's habits. Pure uncertainty.\n")
        return

    print(f"  {ta} and {tb} are anything but strangers.")
    print(f"  {BOLD}{data['num_shared_clubs']}{RESET} clubs sit in both dressing rooms.")
    print(f"  {BOLD}{data['teammate_pairs']}{RESET} pairs of ex-teammates will face off.\n")

    print(f"  {BOLD}Shared clubs:{RESET} {', '.join(data['shared_clubs'])}\n")

    # Bridge player story
    if data["bridge_player"]:
        bp = data["bridge_player"]
        print(f"  {YELLOW}Key figure:{RESET} {BOLD}{bp['name']}{RESET} ({bp['team']})")
        print(f"  Knows opponents from: {', '.join(bp['via_clubs'])}")
        print(f"  {DIM}He's seen their runs, their weaknesses, their tells.{RESET}\n")

    # Sample matchups as stories
    if data["sample_pairs"]:
        print(f"  {BOLD}On the pitch, they'll remember:{RESET}")
        shown = set()
        for p in data["sample_pairs"][:6]:
            key = (p["player_a"], p["player_b"])
            if key not in shown:
                print(f"    • {p['player_a']} and {p['player_b']} — shared a locker at {p['club']}")
                shown.add(key)
        print()

    print(f"  Familiarity rank: {BOLD}#{data['rank']}{RESET} of {data['total_matchups']} possible matchups")

    _cypher_box(
        f'MATCH (p1:Player)-[:REPRESENTS]->(t1:Team {{name: "{ta}"}}),\n'
        f'      (p2:Player)-[:REPRESENTS]->(t2:Team {{name: "{tb}"}}),\n'
        f'      (p1)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2)\n'
        f'RETURN p1.name, p2.name, c.name'
    )


# ─── dna ──────────────────────────────────────────────────────────────────────

def _print_dna(data):
    team = data["team"]
    print(f"\n  {BOLD}Squad DNA: {team}{RESET}")
    print(f"  {DIM}FIFA #{data['fifa_ranking']} · {data['confederation']} · Group {data['group']}{RESET}")
    print(f"  {data['total_players']} players from {data['num_clubs']} clubs\n")

    if data["factions"]:
        print(f"  {BOLD}Club factions{RESET} (teammates who already know each other):\n")
        for f in data["factions"]:
            pct = round(f["count"] / data["total_players"] * 100)
            bar_len = f["count"]
            bar = f"{GREEN}{'█' * bar_len}{RESET}"
            print(f"    {BOLD}{f['club']}{RESET} ({f['count']} players, {pct}% of squad)")
            print(f"    {bar}  {', '.join(f['players'][:5])}", end="")
            if len(f["players"]) > 5:
                print(f" +{len(f['players'])-5} more")
            else:
                print()
            print()

    print(f"  {BOLD}Lone wolves:{RESET} {data['num_lone_wolves']} players at clubs with no WC teammates")
    print(f"  {BOLD}Squad cohesion:{RESET} {data['cohesion_pct']}%")
    if data["cohesion_pct"] > 60:
        print(f"  {DIM}High cohesion — this squad has built-in chemistry.{RESET}")
    elif data["cohesion_pct"] < 30:
        print(f"  {DIM}Low cohesion — they'll need time to gel on the pitch.{RESET}")

    _cypher_box(
        f'MATCH (p:Player)-[:REPRESENTS]->(t:Team {{name: "{team}"}}),\n'
        f'      (p)-[:PLAYS_FOR]->(c:Club)\n'
        f'WITH c.name AS club, collect(p.name) AS players\n'
        f'WHERE size(players) >= 2\n'
        f'RETURN club, players ORDER BY size(players) DESC'
    )


# ─── darkhorse ────────────────────────────────────────────────────────────────

def _print_darkhorse(data):
    print(f"\n  {BOLD}Dark Horse Detector{RESET}")
    print(f"  {DIM}FIFA ranks teams by history. The graph ranks them by connections.{RESET}")
    print(f"  {DIM}When these two disagree, someone is being underestimated.{RESET}\n")

    print(f"  {BOLD}{YELLOW}DARK HORSES{RESET} (graph says they're better than FIFA thinks):\n")
    for t in data["dark_horses"][:7]:
        gap_bar = f"{GREEN}{'▲' * min(t['gap'] // 5, 10)}{RESET}"
        print(f"    {BOLD}{t['team']:<22}{RESET} FIFA #{t['fifa_ranking']:>2}  →  Graph #{t['graph_rank']:>2}  {gap_bar} +{t['gap']}")
        print(f"    {DIM}Players at clubs reaching {t['avg_club_reach']:.1f} nations on average{RESET}\n")

    if data["overrated"]:
        print(f"  {RED}OVERRATED{RESET} (FIFA is more generous than the graph):\n")
        for t in sorted(data["overrated"], key=lambda x: x["gap"])[:5]:
            print(f"    {t['team']:<22} FIFA #{t['fifa_ranking']:>2}  →  Graph #{abs(t['graph_rank']):>2}  {RED}{'▼' * min(abs(t['gap']) // 5, 10)}{RESET} {t['gap']}")

    _cypher_box(
        "-- Graph Power: weighted sum of each player's club connectivity\n"
        "MATCH (p:Player)-[:REPRESENTS]->(t:Team),\n"
        "      (p)-[:PLAYS_FOR]->(c:Club)\n"
        "WITH t.name AS team, c.name AS club\n"
        "MATCH (p2:Player)-[:PLAYS_FOR]->(c2:Club {name: club}),\n"
        "      (p2)-[:REPRESENTS]->(t2:Team)\n"
        "RETURN team, count(DISTINCT t2) AS graph_power ORDER BY graph_power DESC"
    )


# ─── empire ───────────────────────────────────────────────────────────────────

def _print_empire(data):
    print(f"\n  {BOLD}Club Empires at the 2026 World Cup{RESET}")
    print(f"  {DIM}Which clubs have the most World Cup players — and from the most nations?{RESET}\n")

    for i, c in enumerate(data["rankings"][:12]):
        bar_len = c["num_teams"]
        bar = f"{BLUE}{'█' * bar_len}{RESET}"
        crown = "👑" if i == 0 else f"{DIM}{i+1:>2}.{RESET}"
        print(f"  {crown} {BOLD}{c['club']:<25}{RESET} {bar} {c['num_teams']} nations, {c['num_players']} players")

    if data["surprises"]:
        print(f"\n  {YELLOW}Surprises{RESET} — not the usual suspects:\n")
        for c in data["surprises"][:4]:
            print(f"    {c['club']}: {c['num_teams']} nations, {c['num_players']} players")
            print(f"    {DIM}A club most fans overlook — but the graph sees its influence.{RESET}")

    _cypher_box(
        "MATCH (p:Player)-[:PLAYS_FOR]->(c:Club),\n"
        "      (p)-[:REPRESENTS]->(t:Team)\n"
        "RETURN c.name, count(DISTINCT t) AS nations, count(DISTINCT p) AS players\n"
        "ORDER BY nations DESC, players DESC LIMIT 15"
    )


# ─── stats ────────────────────────────────────────────────────────────────────

def _print_stats(data):
    print(f"\n  {BOLD}The World Cup Graph{RESET}\n")

    nd = data["nodes"]
    print(f"    {BOLD}{data['total_nodes']}{RESET} nodes")
    print(f"      {nd['Player']:>5} Players    {nd['Team']:>3} Teams")
    print(f"      {nd['Club']:>5} Clubs      {nd['Group']:>3} Groups")
    print(f"    {BOLD}{data['total_edges']}{RESET} edges")
    for rel, count in data["edges"].items():
        print(f"      {count:>5} {rel}")

    print(f"\n    Most diverse squad: {BOLD}{data['most_diverse_team']['name']}{RESET} ({data['most_diverse_team']['num_clubs']} different clubs)")
    if data["avg_player_distance"] is not None:
        print(f"    Avg distance between any two players: {BOLD}{data['avg_player_distance']}{RESET} hops")
        print(f"    Max distance found: {BOLD}{data['max_player_distance']}{RESET} hops")
        print(f"    {DIM}(sampled {data['sample_size']} random pairs){RESET}")
    print(f"\n  {DIM}\"In this graph, 1,245 players are never more than a few")
    print(f"  handshakes apart. The World Cup has no strangers.\"{RESET}")


# ─── betrayal ────────────────────────────────────────────────────────────────

def _print_betrayal(data):
    ta, tb = data["team_a"], data["team_b"]
    print(f"\n  {BOLD}🗡️  Betrayal Report: {ta} vs {tb}{RESET}\n")

    if data["total_betrayals"] == 0:
        print(f"  No shared club history between these squads.")
        print(f"  {DIM}When they meet on the pitch, it's a meeting of true strangers.{RESET}")
        return

    print(f"  {BOLD}{data['unique_pairs']}{RESET} pairs of ex-club-mates will face off.")
    print(f"  {BOLD}{data['current_teammate_pairs']}{RESET} are {RED}current{RESET} teammates at the same club.")
    print(f"  {BOLD}{data['overlapping_pairs']}{RESET} were historically at the same club at the same time.")
    print(f"  Betrayal index: {BOLD}{YELLOW}{data['betrayal_index']}/10{RESET}\n")

    for b in data["betrayals"][:8]:
        if b["type"] == "current_teammates":
            icon = f"{RED}⚔️{RESET}"
            detail = f"Currently together at {BOLD}{b['club']}{RESET}"
        elif b["type"] == "historical_teammates":
            icon = f"{YELLOW}🗡️{RESET}"
            detail = f"Overlapped at {BOLD}{b['club']}{RESET} ({b.get('period_a', '')})"
        else:
            icon = f"{DIM}👥{RESET}"
            detail = f"Both played for {b['club']} (different eras)"

        print(f"  {icon}  {BOLD}{b['player_a']}{RESET} ({ta}) vs {BOLD}{b['player_b']}{RESET} ({tb})")
        print(f"      {DIM}{detail}{RESET}")
        if b.get("years_together") and b["years_together"] != "now" and b["years_together"] > 0:
            print(f"      {DIM}{b['years_together']} years sharing a dressing room — he knows every weakness.{RESET}")
        print()

    _cypher_box(
        f'MATCH (p1:Player)-[:REPRESENTS]->(t1:Team {{name: "{ta}"}}),\n'
        f'      (p2:Player)-[:REPRESENTS]->(t2:Team {{name: "{tb}"}}),\n'
        f'      (p1)-[r1:PLAYED_FOR]->(c:Club)<-[r2:PLAYED_FOR]-(p2)\n'
        f'WHERE r1.start_year <= r2.end_year AND r2.start_year <= r1.end_year\n'
        f'RETURN p1.name, p2.name, c.name, r1.start_year, r2.end_year',
        data["elapsed_ms"],
    )


# ─── injury ──────────────────────────────────────────────────────────────────

def _print_injury(data):
    player = data["player"]
    team = data["team"]
    print(f"\n  {BOLD}🏥  Injury Impact: {player}{RESET}")
    print(f"  {DIM}{team} · {data['current_club']}{RESET}\n")

    # Career history
    if data["historical_clubs"]:
        print(f"  {BOLD}Career path:{RESET}")
        for c in data["historical_clubs"][:6]:
            end = c["end"] if c["end"] else "now"
            print(f"    {DIM}{c['start'] or '?'}-{end}{RESET}  {c['club']}")
        print()

    # Impact visualization
    cw = data["cohesion_with"]
    cwo = data["cohesion_without"]
    drop = data["cohesion_drop"]

    bar_with = max(1, round(cw / 100 * 30))
    bar_without = max(1, round(cwo / 100 * 30))

    print(f"  {BOLD}Squad cohesion:{RESET}")
    print(f"    With:    {GREEN}{'█' * bar_with}{RESET} {cw}%")
    print(f"    Without: {RED}{'█' * bar_without}{RESET} {cwo}%")

    if drop > 5:
        print(f"    {RED}↓ {drop}% drop — significant structural damage{RESET}")
    elif drop > 0:
        print(f"    {YELLOW}↓ {drop}% drop — noticeable but manageable{RESET}")
    else:
        print(f"    {GREEN}No cohesion change — squad structure holds{RESET}")

    print()
    conn_pct = data["connectivity_pct"]
    print(f"  {BOLD}Connectivity:{RESET} knows {data['total_connected_teammates']}/{data['total_teammates']} teammates through clubs")
    print(f"    Current club connections: {data['current_club_teammates']}")
    print(f"    Historical club connections: {data['historical_club_teammates']}")

    if data["is_structural_pillar"]:
        print(f"\n  {YELLOW}⚠  STRUCTURAL PILLAR{RESET} — {player} is a hub connecting >30% of the squad")
        print(f"  {DIM}Losing this player doesn't just lose goals — it breaks the squad's{RESET}")
        print(f"  {DIM}information network. Teammates lose club-level intelligence.{RESET}")
    else:
        print(f"\n  {DIM}Not a structural hub — the squad's network survives this loss.{RESET}")

    _cypher_box(
        f'-- Remove {player}, re-measure squad connectivity\n'
        f'MATCH (p:Player)-[:REPRESENTS]->(t:Team {{name: "{team}"}}),\n'
        f'      (p)-[:PLAYS_FOR]->(c:Club)\n'
        f'WHERE p.name <> "{player}"\n'
        f'WITH c.name AS club, collect(p.name) AS players\n'
        f'WHERE size(players) >= 2\n'
        f'RETURN club, players',
        data["elapsed_ms"],
    )


# ─── civilwar ────────────────────────────────────────────────────────────────

def _print_civilwar(data):
    print(f"\n  {BOLD}🏟️  Club Civil War Rankings{RESET}")
    print(f"  {DIM}When club teammates become national team rivals.{RESET}")
    print(f"  {DIM}{data['total_clubs_with_wars']} clubs have players on opposing WC teams.{RESET}\n")

    for i, c in enumerate(data["clubs"][:10]):
        crown = "👑" if i == 0 else f"{DIM}{i+1:>2}.{RESET}"
        bar = f"{RED}{'█' * c['num_nations']}{RESET}"
        print(f"  {crown} {BOLD}{c['club']:<25}{RESET} {bar} {c['num_nations']} nations, {c['num_players']} players")
        print(f"      {c['num_wars']} potential war matchups", end="")
        if c['group_stage_wars'] > 0:
            print(f" ({RED}{c['group_stage_wars']} in group stage!{RESET})")
        else:
            print()

        for w in c["top_wars"][:2]:
            gs = f" {RED}[GROUP]{RESET}" if w["group_stage"] else ""
            print(f"      {DIM}⚔ {w['player_a']} ({w['team_a']}) vs {w['player_b']} ({w['team_b']}){gs}{RESET}")
        print()

    _cypher_box(
        "MATCH (p:Player)-[:PLAYS_FOR]->(c:Club), (p)-[:REPRESENTS]->(t:Team)\n"
        "WITH c.name AS club, collect({player: p.name, team: t.name}) AS squad\n"
        "WHERE size(squad) >= 2\n"
        "RETURN club, size(squad) AS players,\n"
        "       size([x IN squad | x.team]) AS nations\n"
        "ORDER BY nations DESC",
        data["elapsed_ms"],
    )


# ─── alumni ──────────────────────────────────────────────────────────────────

def _print_alumni(data):
    club = data["club"]
    print(f"\n  {BOLD}🎓  {club} — World Cup Alumni{RESET}")
    print(f"  {BOLD}{data['total_wc_alumni']}{RESET} World Cup players have worn this shirt.")
    print(f"  Representing {BOLD}{data['num_nations']}{RESET} different nations.")
    if data["current_wc_players"] > 0:
        print(f"  {GREEN}{data['current_wc_players']}{RESET} are currently at the club.\n")
    else:
        print()

    for t in data["teams"]:
        count = t["num_players"]
        bar = f"{BLUE}{'█' * count}{RESET}"
        print(f"  {bar} {BOLD}{t['team']}{RESET} ({count})")
        for p in t["players"][:5]:
            stints = p.get("stints", [])
            if stints:
                s = stints[0]
                end = s["end"] if s["end"] else "now"
                period = f" ({s['start'] or '?'}-{end})"
            else:
                period = " (current)"
            marker = f"{GREEN}●{RESET}" if p["type"] == "current" else f"{DIM}○{RESET}"
            print(f"    {marker} {p['player']}{DIM}{period}{RESET}")
        if len(t["players"]) > 5:
            print(f"    {DIM}... +{len(t['players']) - 5} more{RESET}")
        print()

    _cypher_box(
        f'MATCH (p:Player)-[r:PLAYED_FOR]->(c:Club {{name: "{club}"}}),\n'
        f'      (p)-[:REPRESENTS]->(t:Team)\n'
        f'RETURN t.name, p.name, r.start_year, r.end_year\n'
        f'ORDER BY t.name, r.start_year DESC',
        data["elapsed_ms"],
    )


# ─── stats (updated) ────────────────────────────────────────────────────────

def _print_stats(data):
    print(f"\n  {BOLD}The World Cup Graph{RESET}\n")

    nd = data["nodes"]
    print(f"    {BOLD}{data['total_nodes']:,}{RESET} nodes")
    print(f"      {nd['Player']:>7,} Players ({data['wc_players']:,} WC squad members)")
    print(f"      {nd['Club']:>7,} Clubs       {nd['Team']:>3} Teams    {nd['Group']:>3} Groups")
    print(f"    {BOLD}{data['total_edges']:,}{RESET} edges")
    for rel, count in data["edges"].items():
        print(f"      {count:>7,} {rel}")

    print(f"\n    Most diverse squad: {BOLD}{data['most_diverse_team']['name']}{RESET} ({data['most_diverse_team']['num_clubs']} different clubs)")

    if data["avg_player_distance"] is not None:
        print(f"    Avg WC player distance: {BOLD}{data['avg_player_distance']}{RESET} hops")
        print(f"    {DIM}(sampled {data['sample_size']} random pairs){RESET}")

    if data.get("most_traveled_player"):
        mt = data["most_traveled_player"]
        print(f"    Most traveled: {BOLD}{mt['name']}{RESET} ({mt['num_clubs']} clubs in career)")

    print(f"    Avg historical clubs per WC player: {BOLD}{data['avg_historical_clubs_per_wc_player']}{RESET}")

    print(f"\n  {DIM}\"375,000 players. 971,000 transfers. 1,245 World Cup dreams.")
    print(f"  The graph remembers every dressing room, every handshake.\"{RESET}")


# ─── command registry ────────────────────────────────────────────────────────

COMMANDS = {
    "connect": {
        "help": "Find the shortest connection between two players",
        "func": lambda args: graph.find_connection(args.player_a, args.player_b, args.db),
        "print": _print_connect,
    },
    "predict": {
        "help": "Predict a match outcome using graph analysis",
        "func": lambda args: graph.predict_match(args.team_a, args.team_b, args.db),
        "print": _print_predict,
    },
    "simulate": {
        "help": "Simulate the entire World Cup tournament",
        "func": lambda args: graph.simulate_tournament(args.db),
        "print": _print_simulate,
    },
    "xray": {
        "help": "Pre-match intelligence report between two teams",
        "func": lambda args: graph.match_xray(args.team_a, args.team_b, args.db),
        "print": _print_xray,
    },
    "dna": {
        "help": "Analyze club faction structure within a team's squad",
        "func": lambda args: graph.team_dna(args.team, args.db),
        "print": _print_dna,
    },
    "darkhorse": {
        "help": "Find underrated teams using graph network analysis",
        "func": lambda args: graph.find_dark_horses(args.db),
        "print": _print_darkhorse,
    },
    "empire": {
        "help": "Rank clubs by World Cup influence",
        "func": lambda args: graph.club_empires(args.db),
        "print": _print_empire,
    },
    "stats": {
        "help": "Overview of the World Cup graph",
        "func": lambda args: graph.graph_stats(args.db),
        "print": _print_stats,
    },
    "betrayal": {
        "help": "Find ex-teammates who face off as rivals",
        "func": lambda args: graph.betrayal(args.team_a, args.team_b, args.db),
        "print": _print_betrayal,
    },
    "injury": {
        "help": "Simulate impact of a player injury on squad connectivity",
        "func": lambda args: graph.injury_impact(args.player, args.db),
        "print": _print_injury,
    },
    "civilwar": {
        "help": "Rank clubs by civil war potential — teammates on rival nations",
        "func": lambda args: graph.civilwar(args.db),
        "print": _print_civilwar,
    },
    "alumni": {
        "help": "Find all WC players who ever played for a club",
        "func": lambda args: graph.alumni(args.club, args.db),
        "print": _print_alumni,
    },
}


def main():
    parser = argparse.ArgumentParser(
        prog="wc2026",
        description="World Cup 2026 Graph Analysis — No Strangers in the World Cup",
    )
    parser.add_argument("--db", default=None, help="Path to NeuG database")
    parser.add_argument("--json", action="store_true", help="Output JSON (for LLM consumption)")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("connect", help=COMMANDS["connect"]["help"])
    p.add_argument("player_a", help="First player name")
    p.add_argument("player_b", help="Second player name")

    p = sub.add_parser("predict", help=COMMANDS["predict"]["help"])
    p.add_argument("team_a", help="First team name")
    p.add_argument("team_b", help="Second team name")

    sub.add_parser("simulate", help=COMMANDS["simulate"]["help"])

    p = sub.add_parser("xray", help=COMMANDS["xray"]["help"])
    p.add_argument("team_a", help="First team name")
    p.add_argument("team_b", help="Second team name")

    p = sub.add_parser("dna", help=COMMANDS["dna"]["help"])
    p.add_argument("team", help="Team name")

    sub.add_parser("darkhorse", help=COMMANDS["darkhorse"]["help"])
    sub.add_parser("empire", help=COMMANDS["empire"]["help"])
    sub.add_parser("stats", help=COMMANDS["stats"]["help"])

    p = sub.add_parser("betrayal", help=COMMANDS["betrayal"]["help"])
    p.add_argument("team_a", help="First team name")
    p.add_argument("team_b", help="Second team name")

    p = sub.add_parser("injury", help=COMMANDS["injury"]["help"])
    p.add_argument("player", help="Player name")

    sub.add_parser("civilwar", help=COMMANDS["civilwar"]["help"])

    p = sub.add_parser("alumni", help=COMMANDS["alumni"]["help"])
    p.add_argument("club", help="Club name")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    cmd = COMMANDS[args.command]

    try:
        result = cmd["func"](args)
    except ValueError as e:
        if args.json:
            print(json.dumps({"error": str(e)}))
        else:
            print(f"\n  Error: {e}")
        sys.exit(1)
    except Exception as e:
        if args.json:
            print(json.dumps({"error": str(e)}))
        else:
            print(f"\n  Error: {e}")
            import traceback
            traceback.print_exc()
        sys.exit(1)
    finally:
        close()

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        cmd["print"](result)
        print()


if __name__ == "__main__":
    main()
