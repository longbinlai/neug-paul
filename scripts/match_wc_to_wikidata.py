#!/usr/bin/env python3
"""Match World Cup 2026 squad players to Wikidata player IDs.

Strategy:
  1. Exact name match
  2. Accent-normalized fuzzy match (strip diacritics, case-insensitive)
  3. Report unmatched for manual review

Output: data/wc_player_mapping.csv
"""

import csv
import unicodedata
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def normalize(s: str) -> str:
    """Strip accents and lowercase for fuzzy matching."""
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def load_wikidata_players() -> dict[str, list[dict]]:
    """Load Wikidata players, indexed by normalized name.

    Returns {normalized_name: [{wikidata_id, name, birth_date, nationality_id}, ...]}
    """
    by_norm = {}
    with open(DATA_DIR / "players.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = row["name"]
            if not name or name.startswith("Q"):
                continue
            norm = normalize(name)
            if norm not in by_norm:
                by_norm[norm] = []
            by_norm[norm].append(row)
    return by_norm


def load_wc_squads() -> list[dict]:
    """Load WC squad data."""
    squads = []
    with open(DATA_DIR / "wc2026_squads.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            squads.append(row)
    return squads


def load_nationality_map() -> dict[str, set[str]]:
    """Load player_id -> set of country_ids from nationality.csv."""
    nat = {}
    with open(DATA_DIR / "nationality.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pid = row["player_id"]
            if pid not in nat:
                nat[pid] = set()
            nat[pid].add(row["country_id"])
    return nat


def load_team_country_map() -> dict[str, str]:
    """Load team_name -> country wikidata_id from teams.csv + wc2026_teams.csv."""
    # wc2026_teams has confederation but not wikidata country IDs
    # teams.csv has wikidata country codes
    # We need to map team names to country QIDs for nationality-based disambiguation
    team_country = {}
    with open(DATA_DIR / "teams.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            team_country[row["name"]] = row["wikidata_id"]
    return team_country


def match_players(squads, wd_players, nationality_map):
    """Match WC players to Wikidata IDs."""
    results = []
    unmatched = []

    for sq in squads:
        wc_name = sq["player_name"]
        wc_team = sq["team_name"]
        norm_name = normalize(wc_name)

        # Strategy 1: Exact name match
        candidates = wd_players.get(normalize(wc_name), [])

        if len(candidates) == 1:
            results.append({
                "player_name": wc_name,
                "team_name": wc_team,
                "wikidata_id": candidates[0]["wikidata_id"],
                "wikidata_name": candidates[0]["name"],
                "match_method": "exact",
            })
            continue

        if len(candidates) > 1:
            # Disambiguate by birth date or nationality
            best = _disambiguate(candidates, sq, nationality_map)
            if best:
                results.append({
                    "player_name": wc_name,
                    "team_name": wc_team,
                    "wikidata_id": best["wikidata_id"],
                    "wikidata_name": best["name"],
                    "match_method": "exact_disambiguated",
                })
                continue

        # Strategy 2: Substring match on normalized name
        # Try matching where normalized WC name is contained in or contains a Wikidata name
        substr_candidates = []
        for norm_wd, entries in wd_players.items():
            if len(norm_name) >= 4 and (norm_name in norm_wd or norm_wd in norm_name):
                for e in entries:
                    substr_candidates.append(e)

        if len(substr_candidates) == 1:
            results.append({
                "player_name": wc_name,
                "team_name": wc_team,
                "wikidata_id": substr_candidates[0]["wikidata_id"],
                "wikidata_name": substr_candidates[0]["name"],
                "match_method": "fuzzy_substring",
            })
            continue

        if len(substr_candidates) > 1:
            best = _disambiguate(substr_candidates, sq, nationality_map)
            if best:
                results.append({
                    "player_name": wc_name,
                    "team_name": wc_team,
                    "wikidata_id": best["wikidata_id"],
                    "wikidata_name": best["name"],
                    "match_method": "fuzzy_disambiguated",
                })
                continue

        # Strategy 3: Try last-name-only match for common name variations
        parts = norm_name.split()
        if len(parts) >= 2:
            last = parts[-1]
            if len(last) >= 4:
                last_candidates = []
                for norm_wd, entries in wd_players.items():
                    wd_parts = norm_wd.split()
                    if wd_parts and wd_parts[-1] == last:
                        for e in entries:
                            last_candidates.append(e)
                if len(last_candidates) >= 1:
                    best = _disambiguate(last_candidates, sq, nationality_map)
                    if best:
                        results.append({
                            "player_name": wc_name,
                            "team_name": wc_team,
                            "wikidata_id": best["wikidata_id"],
                            "wikidata_name": best["name"],
                            "match_method": "lastname_disambiguated",
                        })
                        continue

        unmatched.append(sq)

    return results, unmatched


# Map WC team names to Wikidata country QIDs for nationality filtering
TEAM_TO_COUNTRY = {
    "Argentina": "Q414", "Australia": "Q408", "Austria": "Q40",
    "Belgium": "Q31", "Bosnia and Herzegovina": "Q225", "Brazil": "Q155",
    "Canada": "Q16", "Cape Verde": "Q1011", "Colombia": "Q739",
    "Croatia": "Q224", "Curacao": "Q25279", "Czech Republic": "Q213",
    "DR Congo": "Q974", "Ecuador": "Q736", "Egypt": "Q79",
    "England": "Q21", "France": "Q142", "Germany": "Q183",
    "Ghana": "Q117", "Haiti": "Q790", "Iran": "Q794",
    "Iraq": "Q796", "Ivory Coast": "Q1008", "Japan": "Q17",
    "Jordan": "Q810", "Mexico": "Q96", "Morocco": "Q1028",
    "Netherlands": "Q55", "New Zealand": "Q664", "Norway": "Q20",
    "Panama": "Q804", "Paraguay": "Q733", "Portugal": "Q45",
    "Qatar": "Q846", "Saudi Arabia": "Q851", "Scotland": "Q22",
    "Senegal": "Q1041", "South Africa": "Q258", "South Korea": "Q884",
    "Spain": "Q29", "Sweden": "Q34", "Switzerland": "Q39",
    "Tunisia": "Q948", "Turkey": "Q43", "United States": "Q30",
    "Uruguay": "Q77", "Uzbekistan": "Q265",
    "Algeria": "Q262",
}


def _disambiguate(candidates, squad_row, nationality_map):
    """Pick the best candidate using nationality matching."""
    team = squad_row["team_name"]
    country_qid = TEAM_TO_COUNTRY.get(team, "")

    if not country_qid:
        return candidates[0] if candidates else None

    for c in candidates:
        pid = c["wikidata_id"]
        nats = nationality_map.get(pid, set())
        if country_qid in nats:
            return c

    # If no nationality match, prefer the one with a birth date (more complete entry)
    with_birth = [c for c in candidates if c.get("birth_date")]
    if with_birth:
        return with_birth[0]

    return candidates[0] if candidates else None


def main():
    print("Loading Wikidata players...")
    wd_players = load_wikidata_players()
    print(f"  {sum(len(v) for v in wd_players.values())} players, {len(wd_players)} unique normalized names")

    print("Loading WC squads...")
    squads = load_wc_squads()
    print(f"  {len(squads)} squad entries")

    print("Loading nationality data...")
    nat_map = load_nationality_map()
    print(f"  {len(nat_map)} players with nationality")

    print("\nMatching...")
    results, unmatched = match_players(squads, wd_players, nat_map)

    # Write results
    out_path = DATA_DIR / "wc_player_mapping.csv"
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "player_name", "team_name", "wikidata_id", "wikidata_name", "match_method",
        ])
        writer.writeheader()
        writer.writerows(results)

    # Stats
    by_method = {}
    for r in results:
        m = r["match_method"]
        by_method[m] = by_method.get(m, 0) + 1

    print(f"\nResults: {len(results)} matched, {len(unmatched)} unmatched")
    print(f"  Match rate: {len(results)/len(squads)*100:.1f}%")
    for method, count in sorted(by_method.items()):
        print(f"  {method}: {count}")

    if unmatched:
        print(f"\nUnmatched players ({len(unmatched)}):")
        for u in sorted(unmatched, key=lambda x: x["team_name"]):
            print(f"  {u['team_name']:<25} {u['player_name']}")

    print(f"\nOutput: {out_path}")


if __name__ == "__main__":
    main()
