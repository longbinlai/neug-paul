"""Demo seed script for 3-day World Cup opening storyline.

Requires the server to be running: python -m wc2026.api

Usage:
    python scripts/demo_seed.py reset      # Reset all matches to upcoming
    python scripts/demo_seed.py day1       # Compute Day 1 predictions + mark results
    python scripts/demo_seed.py day2       # Compute Day 2 predictions + mark results
    python scripts/demo_seed.py day3       # Compute Day 3 predictions + mark results
    python scripts/demo_seed.py all        # Run day1 + day2 + day3

Demo viewing path (the intended operational flow):

    1. python scripts/demo_seed.py reset
    2. Open http://localhost:8000/#home/2026-06-11
       -> Graph predictions for opening day. Paul = graph's pick.
    3. python scripts/demo_seed.py day1
    4. Refresh browser
       -> Results in! Paul's record: see which predictions hit/missed.
       -> Navigate to #home/2026-06-12: yesterday's results + today's predictions.
    5. python scripts/demo_seed.py day2
    6. Refresh -> Day 2 results, Paul's running record updates.
       -> Navigate to #home/2026-06-13.
    7. python scripts/demo_seed.py day3
    8. Refresh -> All 3 days complete. Full standings visible.

Paul the Octopus = graph prediction. No manual overrides. Paul's picks
are whatever predict_match() computes from the graph. The tension comes
from whether graph intelligence can foresee the scripted upsets.

Seeded results:
  Day 1 (Jun 11): Morocco 2-1 Brazil (UPSET), Scotland 3-0 Haiti
  Day 2 (Jun 12): Japan 2-1 Netherlands (UPSET), USA 1-0 Turkey
  Day 3 (Jun 13): Spain 2-2 Uruguay (civil war draw), Norway 3-0 Iraq
"""

import json
import os
import sys
import urllib.request

SCHEDULE_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "schedule.json")
API_BASE = "http://localhost:8000"

DAY1_RESULTS = {
    "G-A1": (2, 1),   # Mexico 2-1 Czech Republic
    "G-A2": (1, 0),   # South Korea 1-0 South Africa
    "G-B1": (3, 1),   # Canada 3-1 Bosnia and Herzegovina
    "G-B2": (0, 2),   # Qatar 0-2 Switzerland
    "G-C1": (1, 2),   # Brazil 1-2 Morocco (UPSET!)
    "G-C2": (3, 0),   # Scotland 3-0 Haiti
}

DAY2_RESULTS = {
    "G-D1": (1, 0),   # United States 1-0 Turkey
    "G-D2": (1, 1),   # Australia 1-1 Paraguay (draw)
    "G-E1": (3, 1),   # Germany 3-1 Ecuador
    "G-E2": (2, 0),   # Ivory Coast 2-0 Curacao
    "G-F1": (1, 2),   # Netherlands 1-2 Japan (UPSET!)
    "G-F2": (1, 0),   # Sweden 1-0 Tunisia
}

DAY3_RESULTS = {
    "G-G1": (2, 0),   # Belgium 2-0 Iran
    "G-G2": (3, 1),   # Egypt 3-1 New Zealand
    "G-H1": (2, 2),   # Spain 2-2 Uruguay (CIVIL WAR DRAW!)
    "G-H2": (1, 0),   # Saudi Arabia 1-0 Cape Verde
    "G-I1": (2, 1),   # France 2-1 Senegal
    "G-I2": (3, 0),   # Norway 3-0 Iraq (Haaland hat trick)
}


def load_schedule():
    with open(SCHEDULE_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_schedule(data):
    with open(SCHEDULE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def reset():
    data = load_schedule()
    for m in data["matches"]:
        m["status"] = "upcoming"
        m["score_a"] = None
        m["score_b"] = None
        for key in ("preview", "paul_pick"):
            if key in m:
                del m[key]
    save_schedule(data)
    print("Reset: all matches back to upcoming, predictions cleared")


def compute_previews(date_str):
    """Call /api/today to trigger graph prediction + Paul pick persistence."""
    url = f"{API_BASE}/api/today?date={date_str}"
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read())
            n = len(data["matches"])
            paul_picks = [(m["id"], m.get("paul_pick", "?")) for m in data["matches"] if m.get("paul_pick")]
            print(f"  Computed graph predictions for {n} matches on {date_str}")
            for mid, pick in paul_picks:
                print(f"    {mid}: Paul (graph) picks {pick}")
            return data
    except Exception as e:
        print(f"  ERROR: Could not compute predictions for {date_str}: {e}")
        print(f"  Is the server running on {API_BASE}?")
        return None


def mark_results(results, day_label):
    data = load_schedule()
    match_map = {m["id"]: m for m in data["matches"]}
    for mid, (sa, sb) in results.items():
        m = match_map.get(mid)
        if m:
            m["score_a"] = sa
            m["score_b"] = sb
            m["status"] = "finished"
            winner = m["team_a"] if sa > sb else (m["team_b"] if sb > sa else "Draw")
            paul = m.get("paul_pick", "?")
            hit = "HIT" if paul == winner else ("DRAW" if winner == "Draw" else "MISS")
            print(f"  {mid}: {m['team_a']} {sa}-{sb} {m['team_b']}  Paul: {paul} -> {hit}")
    save_schedule(data)
    print(f"{day_label}: {len(results)} results recorded")


def day1():
    print("\n=== Day 1: Opening Day (June 11) ===")
    print("Computing graph predictions...")
    compute_previews("2026-06-11")
    print("\nMarking results:")
    mark_results(DAY1_RESULTS, "Day 1")
    print("\nComputing Day 2 predictions (for tomorrow preview)...")
    compute_previews("2026-06-12")


def day2():
    print("\n=== Day 2: The Hosts Rise (June 12) ===")
    print("Computing graph predictions...")
    compute_previews("2026-06-12")
    print("\nMarking results:")
    mark_results(DAY2_RESULTS, "Day 2")
    print("\nComputing Day 3 predictions...")
    compute_previews("2026-06-13")


def day3():
    print("\n=== Day 3: The Civil War (June 13) ===")
    print("Computing graph predictions...")
    compute_previews("2026-06-13")
    print("\nMarking results:")
    mark_results(DAY3_RESULTS, "Day 3")


def run_all():
    day1()
    day2()
    day3()
    data = load_schedule()
    correct = total = 0
    for m in data["matches"]:
        if m["status"] == "finished" and m.get("paul_pick") and m.get("score_a") is not None:
            total += 1
            sa, sb = m["score_a"], m["score_b"]
            if sa == sb:
                continue
            actual = m["team_a"] if sa > sb else m["team_b"]
            if m["paul_pick"] == actual:
                correct += 1
    print(f"\n=== All 3 days seeded ===")
    print(f"Paul (graph) record: {correct}/{total}")
    print(f"Visit: http://localhost:8000/#home/2026-06-12")
    print(f"  to see Day 1 results + Day 2 predictions (best demo view)")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    cmd = sys.argv[1].lower()
    commands = {
        "reset": reset,
        "day1": day1,
        "day2": day2,
        "day3": day3,
        "all": run_all,
    }

    if cmd in commands:
        commands[cmd]()
    else:
        print(f"Unknown command: {cmd}")
        print("Available: reset, day1, day2, day3, all")


if __name__ == "__main__":
    main()
