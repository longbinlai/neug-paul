"""
Run World Cup 2026 graph analysis queries against NeuG database.

Queries explore club connections between national teams, shared clubs
in group-stage matchups, and talent hub analysis.
"""

import os

import neug

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_DIR = os.path.join(PROJECT_ROOT, "data", "neug_db")


def run_query(conn, title, query):
    """Execute a query and print results in a formatted table."""
    print(f"\n{'='*80}")
    print(f"  {title}")
    print(f"{'='*80}")
    print(f"\nQuery:\n{query}\n")
    print("-" * 80)

    result = conn.execute(query)
    columns = result.column_names()
    rows = list(result)

    if not rows:
        print("(no results)")
        return rows

    # Print header
    print(" | ".join(f"{col:30s}" if isinstance(col, str) else str(col) for col in columns))
    print("-" * 80)

    # Print rows
    for row in rows:
        formatted = []
        for val in row:
            if isinstance(val, list):
                s = str(val)
                if len(s) > 50:
                    s = s[:47] + "..."
                formatted.append(f"{s:30s}")
            elif isinstance(val, str):
                formatted.append(f"{val:30s}")
            else:
                formatted.append(f"{str(val):30s}")
        print(" | ".join(formatted))

    print(f"\n({len(rows)} rows)")
    return rows


def main():
    print(f"Opening NeuG database at {DB_DIR}")
    db = neug.Database(DB_DIR, mode="read")
    conn = db.connect()

    # Query 1: Former Teammates Face Off
    query1 = """
MATCH (p1:Player)-[:REPRESENTS]->(t1:Team)-[:IN_GROUP]->(g:`Group`)<-[:IN_GROUP]-(t2:Team)<-[:REPRESENTS]-(p2:Player),
      (p1)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2)
WHERE t1.name < t2.name
RETURN t1.name, t2.name, count(DISTINCT c) AS shared_clubs, collect(DISTINCT c.name) AS clubs
ORDER BY shared_clubs DESC LIMIT 10
""".strip()

    run_query(conn, "Query 1: Former Teammates Face Off - Group matchups with most shared clubs", query1)

    # Query 2: Transfer chain between star players
    query2 = """
MATCH (p1:Player)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2:Player)
WHERE p1.name <> p2.name
RETURN p1.name, p2.name, c.name
LIMIT 20
""".strip()

    run_query(conn, "Query 2: Players sharing a club (transfer chain links)", query2)

    # Query 3: Club as talent hub
    query3 = """
MATCH (p:Player)-[:PLAYS_FOR]->(c:Club), (p)-[:REPRESENTS]->(t:Team)
RETURN c.name, count(DISTINCT t) AS num_teams, collect(DISTINCT t.name) AS teams
ORDER BY num_teams DESC LIMIT 10
""".strip()

    run_query(conn, "Query 3: Top clubs connecting the most national teams", query3)

    # Query 4: Group analysis - which group has the most club connections
    query4 = """
MATCH (p1:Player)-[:REPRESENTS]->(t1:Team)-[:IN_GROUP]->(g:`Group`)<-[:IN_GROUP]-(t2:Team)<-[:REPRESENTS]-(p2:Player),
      (p1)-[:PLAYS_FOR]->(c:Club)<-[:PLAYS_FOR]-(p2)
WHERE t1.name < t2.name
RETURN g.name AS group_name, count(DISTINCT c) AS shared_clubs
ORDER BY shared_clubs DESC
""".strip()

    run_query(conn, "Query 4: Group analysis - groups ranked by club connections", query4)

    print("\nAll queries completed successfully!")


if __name__ == "__main__":
    main()
