"""Generate the real 2026 FIFA World Cup group stage schedule.json.

Based on the official FIFA schedule from Wikipedia.
All times are local venue times (stored as HH:MM without timezone).
"""

import json
import os

SCHEDULE_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "schedule.json")

# All 72 group stage matches from the official FIFA schedule
# (match_num, group, date, time_local, team_a, team_b, venue)
MATCHES = [
    # === June 11 (Day 1) ===
    (1,  "A", "2026-06-11", "13:00", "Mexico", "South Africa", "Estadio Azteca, Mexico City"),
    (2,  "A", "2026-06-11", "20:00", "South Korea", "Czech Republic", "Estadio Akron, Zapopan"),

    # === June 12 (Day 2) ===
    (3,  "B", "2026-06-12", "15:00", "Canada", "Bosnia and Herzegovina", "BMO Field, Toronto"),
    (4,  "D", "2026-06-12", "18:00", "United States", "Paraguay", "SoFi Stadium, Inglewood"),

    # === June 13 (Day 3) ===
    (5,  "C", "2026-06-13", "13:00", "Haiti", "Scotland", "Gillette Stadium, Foxborough"),
    (6,  "C", "2026-06-13", "18:00", "Brazil", "Morocco", "MetLife Stadium, East Rutherford"),
    (7,  "D", "2026-06-13", "21:00", "Australia", "Turkey", "BC Place, Vancouver"),
    (8,  "B", "2026-06-13", "12:00", "Qatar", "Switzerland", "Levi's Stadium, Santa Clara"),

    # === June 14 (Day 4) ===
    (9,  "E", "2026-06-14", "19:00", "Ivory Coast", "Ecuador", "Lincoln Financial Field, Philadelphia"),
    (10, "E", "2026-06-14", "12:00", "Germany", "Curacao", "NRG Stadium, Houston"),
    (11, "F", "2026-06-14", "15:00", "Netherlands", "Japan", "AT&T Stadium, Arlington"),
    (12, "F", "2026-06-14", "20:00", "Sweden", "Tunisia", "Estadio BBVA, Guadalupe"),

    # === June 15 (Day 5) ===
    (13, "H", "2026-06-15", "18:00", "Saudi Arabia", "Uruguay", "Hard Rock Stadium, Miami Gardens"),
    (14, "H", "2026-06-15", "12:00", "Spain", "Cape Verde", "Mercedes-Benz Stadium, Atlanta"),
    (15, "G", "2026-06-15", "18:00", "Iran", "New Zealand", "SoFi Stadium, Inglewood"),
    (16, "G", "2026-06-15", "12:00", "Belgium", "Egypt", "Lumen Field, Seattle"),

    # === June 16 (Day 6) ===
    (17, "I", "2026-06-16", "15:00", "France", "Senegal", "MetLife Stadium, East Rutherford"),
    (18, "I", "2026-06-16", "18:00", "Iraq", "Norway", "Gillette Stadium, Foxborough"),
    (19, "J", "2026-06-16", "20:00", "Argentina", "Algeria", "Arrowhead Stadium, Kansas City"),
    (20, "J", "2026-06-16", "21:00", "Austria", "Jordan", "Levi's Stadium, Santa Clara"),

    # === June 17 (Day 7) ===
    (21, "L", "2026-06-17", "19:00", "Ghana", "Panama", "BMO Field, Toronto"),
    (22, "L", "2026-06-17", "15:00", "England", "Croatia", "AT&T Stadium, Arlington"),
    (23, "K", "2026-06-17", "12:00", "Portugal", "DR Congo", "NRG Stadium, Houston"),
    (24, "K", "2026-06-17", "20:00", "Uzbekistan", "Colombia", "Estadio Azteca, Mexico City"),

    # === Round 2 ===
    # === June 18 ===
    (25, "A", "2026-06-18", "12:00", "Czech Republic", "South Africa", "Mercedes-Benz Stadium, Atlanta"),
    (26, "B", "2026-06-18", "12:00", "Switzerland", "Bosnia and Herzegovina", "SoFi Stadium, Inglewood"),
    (27, "B", "2026-06-18", "15:00", "Canada", "Qatar", "BC Place, Vancouver"),
    (28, "A", "2026-06-18", "19:00", "Mexico", "South Korea", "Estadio Akron, Zapopan"),
    (29, "C", "2026-06-19", "20:30", "Brazil", "Haiti", "Lincoln Financial Field, Philadelphia"),
    (30, "C", "2026-06-19", "18:00", "Scotland", "Morocco", "Gillette Stadium, Foxborough"),
    (31, "D", "2026-06-19", "20:00", "Turkey", "Paraguay", "Levi's Stadium, Santa Clara"),
    (32, "D", "2026-06-19", "12:00", "United States", "Australia", "Lumen Field, Seattle"),

    # === June 20 ===
    (33, "E", "2026-06-20", "16:00", "Germany", "Ivory Coast", "BMO Field, Toronto"),
    (34, "E", "2026-06-20", "19:00", "Ecuador", "Curacao", "Arrowhead Stadium, Kansas City"),
    (35, "F", "2026-06-20", "12:00", "Netherlands", "Sweden", "NRG Stadium, Houston"),
    (36, "F", "2026-06-20", "22:00", "Tunisia", "Japan", "Estadio BBVA, Guadalupe"),

    # === June 21 ===
    (37, "H", "2026-06-21", "18:00", "Uruguay", "Cape Verde", "Hard Rock Stadium, Miami Gardens"),
    (38, "H", "2026-06-21", "12:00", "Spain", "Saudi Arabia", "Mercedes-Benz Stadium, Atlanta"),
    (39, "G", "2026-06-21", "12:00", "Belgium", "Iran", "SoFi Stadium, Inglewood"),
    (40, "G", "2026-06-21", "18:00", "New Zealand", "Egypt", "BC Place, Vancouver"),

    # === June 22 ===
    (41, "I", "2026-06-22", "20:00", "Norway", "Senegal", "MetLife Stadium, East Rutherford"),
    (42, "I", "2026-06-22", "17:00", "France", "Iraq", "Lincoln Financial Field, Philadelphia"),
    (43, "J", "2026-06-22", "12:00", "Argentina", "Austria", "AT&T Stadium, Arlington"),
    (44, "J", "2026-06-22", "20:00", "Jordan", "Algeria", "Levi's Stadium, Santa Clara"),

    # === June 23 ===
    (45, "L", "2026-06-23", "16:00", "England", "Ghana", "Gillette Stadium, Foxborough"),
    (46, "L", "2026-06-23", "19:00", "Panama", "Croatia", "BMO Field, Toronto"),
    (47, "K", "2026-06-23", "12:00", "Portugal", "Uzbekistan", "NRG Stadium, Houston"),
    (48, "K", "2026-06-23", "20:00", "Colombia", "DR Congo", "Estadio Akron, Zapopan"),

    # === Round 3 ===
    # === June 24 ===
    (49, "C", "2026-06-24", "18:00", "Scotland", "Brazil", "Hard Rock Stadium, Miami Gardens"),
    (50, "C", "2026-06-24", "18:00", "Morocco", "Haiti", "Mercedes-Benz Stadium, Atlanta"),
    (51, "B", "2026-06-24", "12:00", "Switzerland", "Canada", "BC Place, Vancouver"),
    (52, "B", "2026-06-24", "12:00", "Bosnia and Herzegovina", "Qatar", "Lumen Field, Seattle"),
    (53, "A", "2026-06-24", "19:00", "Czech Republic", "Mexico", "Estadio Azteca, Mexico City"),
    (54, "A", "2026-06-24", "19:00", "South Africa", "South Korea", "Estadio BBVA, Guadalupe"),

    # === June 25 ===
    (55, "E", "2026-06-25", "16:00", "Curacao", "Ivory Coast", "Lincoln Financial Field, Philadelphia"),
    (56, "E", "2026-06-25", "16:00", "Ecuador", "Germany", "MetLife Stadium, East Rutherford"),
    (57, "F", "2026-06-25", "18:00", "Japan", "Sweden", "AT&T Stadium, Arlington"),
    (58, "F", "2026-06-25", "18:00", "Tunisia", "Netherlands", "Arrowhead Stadium, Kansas City"),
    (59, "D", "2026-06-25", "19:00", "Turkey", "United States", "SoFi Stadium, Inglewood"),
    (60, "D", "2026-06-25", "19:00", "Paraguay", "Australia", "Levi's Stadium, Santa Clara"),

    # === June 26 ===
    (61, "I", "2026-06-26", "15:00", "Norway", "France", "Gillette Stadium, Foxborough"),
    (62, "I", "2026-06-26", "15:00", "Senegal", "Iraq", "BMO Field, Toronto"),
    (63, "G", "2026-06-26", "20:00", "Egypt", "Iran", "Lumen Field, Seattle"),
    (64, "G", "2026-06-26", "20:00", "New Zealand", "Belgium", "BC Place, Vancouver"),
    (65, "H", "2026-06-26", "19:00", "Cape Verde", "Saudi Arabia", "NRG Stadium, Houston"),
    (66, "H", "2026-06-26", "18:00", "Uruguay", "Spain", "Estadio Akron, Zapopan"),

    # === June 27 ===
    (67, "L", "2026-06-27", "17:00", "Panama", "England", "MetLife Stadium, East Rutherford"),
    (68, "L", "2026-06-27", "17:00", "Croatia", "Ghana", "Lincoln Financial Field, Philadelphia"),
    (69, "J", "2026-06-27", "21:00", "Algeria", "Austria", "Arrowhead Stadium, Kansas City"),
    (70, "J", "2026-06-27", "21:00", "Jordan", "Argentina", "AT&T Stadium, Arlington"),
    (71, "K", "2026-06-27", "19:30", "Colombia", "Portugal", "Hard Rock Stadium, Miami Gardens"),
    (72, "K", "2026-06-27", "19:30", "DR Congo", "Uzbekistan", "Mercedes-Benz Stadium, Atlanta"),
]

# Real results for completed/in-progress matches
RESULTS = {
    1: (2, 0, "finished"),    # Mexico 2-0 South Africa
    2: (2, 1, "finished"),    # South Korea 2-1 Czech Republic
    3: (1, 1, "finished"),    # Canada 1-1 Bosnia and Herzegovina
    4: (4, 1, "finished"),    # United States 4-1 Paraguay
    8: (1, 1, "finished"),    # Qatar 1-1 Switzerland
    5: (0, 1, "finished"),    # Haiti 0-1 Scotland
    6: (1, 1, "finished"),    # Brazil 1-1 Morocco
    7: (2, 0, "finished"),    # Australia 2-0 Turkey
}


def generate():
    matches = []
    for num, group, date, time, team_a, team_b, venue in MATCHES:
        match_id = f"M-{num}"
        m = {
            "id": match_id,
            "stage": "group",
            "group": group,
            "round": 1 if num <= 24 else (2 if num <= 48 else 3),
            "date": date,
            "time": time,
            "team_a": team_a,
            "team_b": team_b,
            "venue": venue,
            "status": "upcoming",
            "score_a": None,
            "score_b": None,
        }
        # Apply real results
        if num in RESULTS:
            sa, sb, status = RESULTS[num]
            m["score_a"] = sa
            m["score_b"] = sb
            m["status"] = status

        matches.append(m)

    schedule = {
        "meta": {
            "updated_at": "2026-06-14T14:16:56Z",
            "current_stage": "group",
        },
        "matches": matches,
    }

    out_path = os.path.abspath(SCHEDULE_PATH)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(schedule, f, indent=2, ensure_ascii=False)

    print(f"Generated {len(matches)} matches -> {out_path}")

    # Summary by date
    from collections import Counter
    dates = Counter(m["date"] for m in matches)
    for d in sorted(dates):
        played = sum(1 for m in matches if m["date"] == d and m["status"] == "finished")
        print(f"  {d}: {dates[d]} matches ({played} finished)")

    # Show results
    for m in matches:
        if m["status"] == "finished":
            print(f"  ✅ {m['id']}: {m['team_a']} {m['score_a']}-{m['score_b']} {m['team_b']}")


if __name__ == "__main__":
    generate()
