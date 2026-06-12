"""
Export team-club bipartite graph as JSON for vis-network frontend visualization.

Creates a bipartite graph with all 48 World Cup teams and the clubs that have
players from 2+ different national teams. Edge width/title shows the number
of shared players between each team and club.

Output: site/js/graph_data.json
"""

import json
import os

import neug

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_DIR = os.path.join(PROJECT_ROOT, "data", "neug_db")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "site", "js")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "graph_data.json")

# Confederation colors for teams
CONFEDERATION_COLORS = {
    "UEFA": "#003399",
    "CONMEBOL": "#00AA55",
    "CONCACAF": "#CC6600",
    "CAF": "#CC0000",
    "AFC": "#FF6600",
    "OFC": "#0099CC",
}


def main():
    print(f"Opening NeuG database at {DB_DIR}")
    db = neug.Database(DB_DIR, mode="read")
    conn = db.connect()

    # Get all teams with their groups and confederations
    result = conn.execute(
        "MATCH (t:Team) RETURN t.name, t.group_name, t.confederation ORDER BY t.name"
    )
    teams = []
    for row in result:
        teams.append({"name": row[0], "group": row[1], "confederation": row[2]})

    print(f"Found {len(teams)} teams")

    # Find clubs with players from 2+ different WC teams, along with counts
    # Query per-club per-team player counts
    result = conn.execute("""
        MATCH (p:Player)-[:PLAYS_FOR]->(c:Club), (p)-[:REPRESENTS]->(t:Team)
        RETURN c.name, t.name, count(p) AS num_players
        ORDER BY c.name, t.name
    """)

    # Aggregate in Python: group by club, filter clubs with 2+ teams
    from collections import defaultdict
    club_data = defaultdict(list)
    for row in result:
        club_name, team_name, player_count = row[0], row[1], row[2]
        club_data[club_name].append((team_name, player_count))

    clubs = []
    for club_name, team_list in club_data.items():
        if len(team_list) >= 2:
            clubs.append({
                "name": club_name,
                "teams": [t[0] for t in team_list],
                "player_counts": [t[1] for t in team_list],
            })

    # Sort by number of connected teams descending
    clubs.sort(key=lambda x: len(x["teams"]), reverse=True)

    print(f"Found {len(clubs)} clubs connecting 2+ teams")

    # Build nodes and edges
    nodes = []
    edges = []
    node_id = 1
    team_id_map = {}
    club_id_map = {}

    # Add team nodes
    for t in teams:
        color = CONFEDERATION_COLORS.get(t["confederation"], "#999999")
        nodes.append({
            "id": node_id,
            "label": t["name"],
            "group": "team",
            "confederation": t["confederation"],
            "title": f"{t['name']} (Group {t['group']}, {t['confederation']})",
            "color": color,
            "shape": "dot",
            "size": 20,
            "font": {"size": 12},
        })
        team_id_map[t["name"]] = node_id
        node_id += 1

    # Add club nodes and edges
    for club in clubs:
        club_id = node_id
        total_players = sum(club["player_counts"])
        num_teams = len(club["teams"])

        nodes.append({
            "id": club_id,
            "label": club["name"],
            "group": "club",
            "teamCount": num_teams,
            "title": f"{club['name']}: {total_players} WC players from {num_teams} teams",
            "color": "#FFD700",
            "shape": "diamond",
            "size": 8 + num_teams * 2,
            "font": {"size": 10, "color": "#666666"},
        })
        club_id_map[club["name"]] = club_id
        node_id += 1

        # Add edges from each team to this club
        for team_name, player_count in zip(club["teams"], club["player_counts"]):
            if team_name in team_id_map:
                edges.append({
                    "from": team_id_map[team_name],
                    "to": club_id,
                    "title": f"{player_count} player{'s' if player_count > 1 else ''}",
                    "width": max(1, player_count),
                    "color": {"color": "#cccccc", "opacity": 0.6},
                })

    graph_data = {
        "nodes": nodes,
        "edges": edges,
        "metadata": {
            "total_teams": len(teams),
            "total_clubs": len(clubs),
            "total_edges": len(edges),
            "description": "Team-Club bipartite graph for FIFA World Cup 2026. "
                           "Teams (circles) colored by confederation, "
                           "Clubs (diamonds) that connect 2+ national teams.",
            "confederations": CONFEDERATION_COLORS,
        },
    }

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(graph_data, f, indent=2, ensure_ascii=False)

    print(f"\nExported graph data to {OUTPUT_FILE}")
    print(f"  Team nodes:  {len(teams)}")
    print(f"  Club nodes:  {len(clubs)}")
    print(f"  Edges:       {len(edges)}")

    # Print top 10 clubs by team connections
    print("\nTop 10 clubs by number of connected teams:")
    for club in clubs[:10]:
        print(f"  {club['name']}: {len(club['teams'])} teams, "
              f"{sum(club['player_counts'])} players")


if __name__ == "__main__":
    main()
