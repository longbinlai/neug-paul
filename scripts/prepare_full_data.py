#!/usr/bin/env python3
"""Generate enriched import CSVs from full Wikidata + WC squad data.

Reads:
  - data/players.csv          (388K Wikidata players)
  - data/clubs.csv            (26K clubs)
  - data/plays_for.csv        (1.1M transfer records)
  - data/teams.csv            (national team QIDs for filtering)
  - data/wc2026_squads.csv    (1,245 WC squad members)
  - data/wc2026_teams.csv     (48 WC teams)
  - data/wc2026_groups.csv    (12 groups)
  - data/wc_player_mapping.csv (WC player -> Wikidata ID mapping)

Outputs (in data/import/):
  - player.csv        : name, wikidata_id, birth_date, position, jersey_number, is_wc_player
  - club.csv          : name, wikidata_id, country
  - team.csv          : name, group_name, fifa_ranking, confederation
  - group.csv         : name
  - played_for.csv    : player_name, club_name, start_year, end_year
  - plays_for.csv     : player_name, club_name  (current WC club only)
  - represents.csv    : player_name, team_name
  - in_group.csv      : team_name, group_name
"""

import csv
import os
import re
import unicodedata
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
IMPORT_DIR = DATA_DIR / "import"

NATIONAL_TEAM_PATTERNS = re.compile(
    r"national|under-\d|U-?\d|U1[0-9]|U2[0-3]|Olympic|Olympique.*team|"
    r"selection|seleccion|seleção|Auswahl|rappresentativa",
    re.IGNORECASE,
)


def log(msg):
    print(msg, flush=True)


def load_team_qids() -> set[str]:
    """Load Wikidata QIDs for national teams (to filter from plays_for)."""
    qids = set()
    with open(DATA_DIR / "teams.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            qids.add(row["wikidata_id"])
    return qids


def load_clubs() -> dict[str, dict]:
    """Load club data. Returns {qid: {name, country}}."""
    clubs = {}
    with open(DATA_DIR / "clubs.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            qid = row["wikidata_id"]
            name = row["name"]
            if name.startswith("Q") and name == qid:
                continue
            clubs[qid] = {"name": name, "country": row.get("country", "")}
    return clubs


def load_wc_mapping() -> dict[str, dict]:
    """Load WC player -> Wikidata mapping. Returns {wikidata_id: {player_name, team_name}}."""
    mapping = {}
    path = DATA_DIR / "wc_player_mapping.csv"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                mapping[row["wikidata_id"]] = {
                    "player_name": row["player_name"],
                    "team_name": row["team_name"],
                }
    return mapping


def load_wc_squads() -> list[dict]:
    """Load raw WC squad data."""
    squads = []
    with open(DATA_DIR / "wc2026_squads.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            squads.append(row)
    return squads


def is_national_or_youth(club_name: str) -> bool:
    """Check if a club name looks like a national or youth team."""
    return bool(NATIONAL_TEAM_PATTERNS.search(club_name))


def extract_year(date_str: str) -> int:
    """Extract year from a date string like '2018-01-01'. Returns 0 if unparseable."""
    if not date_str:
        return 0
    try:
        return int(date_str[:4])
    except (ValueError, IndexError):
        return 0


MANUAL_CLUB_MAP = {
    # Big clubs where short WC name matches a wrong Wikidata entity
    "Arsenal": "Arsenal F.C.",
    "Barcelona": "Fc Barcelona",
    "Liverpool": "Liverpool F.C.",
    "Juventus": "Juventus FC",
    "Real Madrid": "Real Madrid Club de Fútbol",
    "Anderlecht": "R.S.C. Anderlecht",
    "Slavia Prague": "SK Slavia Prague",
    "RC Strasbourg": "RC Strasbourg Alsace",
    "Botafogo": "Botafogo F.R.",
    "Rosario Central": "Club Atlético Rosario Central",
    "Pumas": "Pumas UNAM",
    "AIK": "AIK Fotboll",
    "Vasco da Gama": "CR Vasco da Gama",
    "Maccabi Haifa": "Maccabi Haifa F.C.",
    "Maccabi Tel Aviv": "Maccabi Tel Aviv F.C.",
    "Slovan Bratislava": "ŠK Slovan Bratislava",
    "Samsunspor": "Samsunspor FC",
    "AEL Limassol": "AEL Limassol FC",
    "Universidad Católica": "Club Deportivo Universidad Católica",
    # Clubs with no exact Wikidata match
    "Bayer Leverkusen": "Bayer 04 Leverkusen",
    "Brighton and Hove Albion": "Brighton & Hove Albion F.C.",
    "Celta Vigo": "RC Celta de Vigo",
    "Red Star Belgrade": "FK Crvena zvezda",
    "TSG Hoffenheim": "TSG 1899 Hoffenheim",
    "Widzew Lodz": "RTS Widzew Łódź",
    "Jagiellonia Bialystok": "Jagiellonia Białystok",
    "Esperance de Tunis": "Espérance Sportive de Tunis",
    "Etoile du Sahel": "Étoile Sportive du Sahel",
    "Raja Casablanca": "Raja Club Athletic",
    "Racing Santander": "Racing de Santander",
    "AZ": "AZ Alkmaar",
    "AEL": "Athlitiki Enosi Larissa F.C.",
    "Bukhara": "FK Buxoro",
    "Estrela Amadora": "C.F. Estrela da Amadora",
    "Pari Nizhny Novgorod": "FC Nizhny Novgorod",
    "Surkhon Termiz": "FC Surkhon Termez",
    "Al-Qadsiah": "Al Qadsiah FC",
    "Al Wahda": "Al-Wahda SC",
    "Al-Zawraa": "Al-Zawra'a SC",
    "Al-Talaba": "Talaba SC",
    "Igdir FK": "Igdirspor",
    "Cultural Leonesa": "Cultural y Deportiva Leonesa B",
    "SJK": "Seinäjoen Jalkapallokerho",
    "Al-Shamal": "Al-Shamal Sports Club",
}


def _normalize_name(s: str) -> str:
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def build_club_name_mapping(
    clubs: dict[str, dict], wc_club_names: set[str]
) -> dict[str, str]:
    """Map WC squad club names to Wikidata canonical club names.

    Returns {wc_name: wikidata_name} for clubs that have a match.
    Clubs with no match are omitted (they keep their WC squad name).
    """
    wd_name_set = set()
    wd_norm_index: dict[str, list[str]] = {}
    for info in clubs.values():
        name = info["name"]
        wd_name_set.add(name)
        n = _normalize_name(name)
        if n not in wd_norm_index:
            wd_norm_index[n] = []
        wd_norm_index[n].append(name)

    mapping = {}

    for wc_name in wc_club_names:
        # 0. Manual mapping takes priority
        if wc_name in MANUAL_CLUB_MAP:
            target = MANUAL_CLUB_MAP[wc_name]
            if target in wd_name_set:
                mapping[wc_name] = target
                continue

        # 1. Exact match — already in Wikidata
        if wc_name in wd_name_set:
            continue

        norm_wc = _normalize_name(wc_name)

        # 2. Accent-normalized exact match
        if norm_wc in wd_norm_index:
            mapping[wc_name] = wd_norm_index[norm_wc][0]
            continue

        # 3. Common prefix/suffix patterns
        prefixes = [f"fc {norm_wc}", f"afc {norm_wc}", f"sc {norm_wc}"]
        suffixes = [f"{norm_wc} fc", f"{norm_wc} f.c.", f"{norm_wc} sc"]
        found = False
        for pattern in prefixes + suffixes:
            np = _normalize_name(pattern)
            if np in wd_norm_index:
                mapping[wc_name] = wd_norm_index[np][0]
                found = True
                break
        if found:
            continue

        # 4. Substring containment — WC name in Wikidata name, pick shortest
        if len(norm_wc) >= 4:
            candidates = []
            for norm_wd, names in wd_norm_index.items():
                if norm_wc in norm_wd:
                    candidates.extend(names)
            if len(candidates) == 1:
                mapping[wc_name] = candidates[0]
            elif len(candidates) > 1:
                candidates.sort(key=len)
                mapping[wc_name] = candidates[0]

    return mapping


def main():
    IMPORT_DIR.mkdir(parents=True, exist_ok=True)

    # --- Load source data ---
    log("Loading source data...")

    team_qids = load_team_qids()
    log(f"  National team QIDs: {len(team_qids)}")

    clubs = load_clubs()
    log(f"  Clubs with names: {len(clubs)}")

    wc_mapping = load_wc_mapping()
    log(f"  WC player mappings: {len(wc_mapping)}")

    wc_squads = load_wc_squads()
    log(f"  WC squad entries: {len(wc_squads)}")

    # --- Normalize WC club names to Wikidata canonical names ---
    wc_club_names = set(sq["club"] for sq in wc_squads)
    club_name_map = build_club_name_mapping(clubs, wc_club_names)
    log(f"  Club name mappings: {len(club_name_map)} of {len(wc_club_names)} WC clubs")
    for sq in wc_squads:
        canonical = club_name_map.get(sq["club"])
        if canonical:
            sq["club"] = canonical

    # Build WC player info by wikidata_id
    wc_squad_by_name = {}
    for sq in wc_squads:
        wc_squad_by_name[sq["player_name"]] = sq

    # Handle player name uniqueness (same logic as original load_data.py)
    player_count = {}
    for sq in wc_squads:
        player_count[sq["player_name"]] = player_count.get(sq["player_name"], 0) + 1

    wc_unique_names = {}
    for sq in wc_squads:
        orig = sq["player_name"]
        if player_count[orig] > 1:
            unique = f"{orig} ({sq['team_name']})"
        else:
            unique = orig
        wc_unique_names[(sq["team_name"], orig)] = unique

    # Build wikidata_id -> unique WC name
    wc_id_to_unique = {}
    for wid, info in wc_mapping.items():
        key = (info["team_name"], info["player_name"])
        if key in wc_unique_names:
            wc_id_to_unique[wid] = wc_unique_names[key]

    # --- Load all Wikidata players ---
    log("\nLoading Wikidata players...")
    wd_players = {}
    with open(DATA_DIR / "players.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            qid = row["wikidata_id"]
            name = row["name"]
            if not name or name.startswith("Q"):
                continue
            wd_players[qid] = row

    log(f"  Wikidata players: {len(wd_players)}")

    # --- Build player name mapping (Wikidata QID -> display name) ---
    # For WC players, use the WC squad name; for others, use Wikidata name
    # Ensure uniqueness
    player_names = {}
    name_seen = {}

    # WC players first (they get priority)
    for wid, unique_name in wc_id_to_unique.items():
        player_names[wid] = unique_name
        name_seen[unique_name] = wid

    # All other Wikidata players
    for qid, info in wd_players.items():
        if qid in player_names:
            continue
        name = info["name"]
        if name in name_seen:
            # Disambiguate with QID suffix
            name = f"{name} [{qid}]"
        player_names[qid] = name
        name_seen[name] = qid

    log(f"  Total player names: {len(player_names)}")

    # --- Write player.csv ---
    log("\nWriting player.csv...")
    wc_ids = set(wc_id_to_unique.keys())

    player_rows = []
    for qid, display_name in player_names.items():
        is_wc = qid in wc_ids
        wd_info = wd_players.get(qid, {})
        birth = wd_info.get("birth_date", "")

        position = ""
        jersey = ""
        if is_wc:
            wc_info = wc_mapping.get(qid, {})
            orig_name = wc_info.get("player_name", "")
            sq = wc_squad_by_name.get(orig_name, {})
            position = sq.get("position", "")
            jersey = sq.get("jersey_number", "")

        player_rows.append([
            display_name, qid, birth, position, jersey,
            "true" if is_wc else "false",
        ])

    # Add unmatched WC players (no Wikidata ID)
    for sq in wc_squads:
        key = (sq["team_name"], sq["player_name"])
        unique = wc_unique_names[key]
        # Check if already added via mapping
        already = any(r[0] == unique for r in player_rows)
        if not already:
            player_rows.append([
                unique, "", "", sq["position"], sq["jersey_number"], "true",
            ])

    with open(IMPORT_DIR / "player.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "wikidata_id", "birth_date", "position", "jersey_number", "is_wc_player"])
        writer.writerows(player_rows)
    log(f"  Players: {len(player_rows)}")

    # --- Write club.csv ---
    log("Writing club.csv...")

    # Collect all club names needed (from plays_for that we'll use + WC squad clubs)
    wc_club_names = set(sq["club"] for sq in wc_squads)

    club_rows = []
    club_name_set = set()
    for qid, info in clubs.items():
        name = info["name"]
        if name not in club_name_set:
            club_rows.append([name, qid, info["country"]])
            club_name_set.add(name)

    # Add WC squad clubs not in Wikidata
    for cn in wc_club_names:
        if cn not in club_name_set:
            club_rows.append([cn, "", ""])
            club_name_set.add(cn)

    with open(IMPORT_DIR / "club.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "wikidata_id", "country"])
        writer.writerows(club_rows)
    log(f"  Clubs: {len(club_rows)}")

    # --- Write team.csv and group.csv (unchanged logic) ---
    log("Writing team.csv and group.csv...")

    teams = []
    with open(DATA_DIR / "wc2026_teams.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            teams.append(row)

    with open(IMPORT_DIR / "team.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "group_name", "fifa_ranking", "confederation"])
        for t in teams:
            writer.writerow([t["team_name"], t["group"], int(t["fifa_ranking"]), t["confederation"]])

    groups = sorted(set(t["group"] for t in teams))
    with open(IMPORT_DIR / "group.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["name"])
        for g in groups:
            writer.writerow([g])

    log(f"  Teams: {len(teams)}, Groups: {len(groups)}")

    # --- Write played_for.csv (historical, filtered) ---
    log("\nWriting played_for.csv (historical transfers, filtered)...")

    played_for_rows = []
    skipped_national = 0
    skipped_no_name = 0
    skipped_youth = 0

    with open(DATA_DIR / "plays_for.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pid = row["player_id"]
            cid = row["club_id"]

            # Skip if player not in our player set
            if pid not in player_names:
                continue

            # Skip national teams
            if cid in team_qids:
                skipped_national += 1
                continue

            # Skip clubs without names
            club_info = clubs.get(cid)
            if not club_info:
                skipped_no_name += 1
                continue

            club_name = club_info["name"]

            # Skip youth/national team-like entries
            if is_national_or_youth(club_name):
                skipped_youth += 1
                continue

            player_display = player_names[pid]
            start_year = extract_year(row.get("start_date", ""))
            end_year = extract_year(row.get("end_date", ""))

            played_for_rows.append([player_display, club_name, start_year, end_year])

    with open(IMPORT_DIR / "played_for.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["player_name", "club_name", "start_year", "end_year"])
        writer.writerows(played_for_rows)

    log(f"  PLAYED_FOR edges: {len(played_for_rows)}")
    log(f"  Skipped: {skipped_national} national teams, {skipped_youth} youth/national-named, {skipped_no_name} unnamed clubs")

    # --- Write plays_for.csv (current WC club only) ---
    log("Writing plays_for.csv (current WC clubs)...")

    pf_rows = []
    for sq in wc_squads:
        key = (sq["team_name"], sq["player_name"])
        unique = wc_unique_names[key]
        pf_rows.append([unique, sq["club"]])

    with open(IMPORT_DIR / "plays_for.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["player_name", "club_name"])
        writer.writerows(pf_rows)
    log(f"  PLAYS_FOR edges: {len(pf_rows)}")

    # --- Write represents.csv ---
    log("Writing represents.csv...")

    rep_rows = []
    for sq in wc_squads:
        key = (sq["team_name"], sq["player_name"])
        unique = wc_unique_names[key]
        rep_rows.append([unique, sq["team_name"]])

    with open(IMPORT_DIR / "represents.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["player_name", "team_name"])
        writer.writerows(rep_rows)
    log(f"  REPRESENTS edges: {len(rep_rows)}")

    # --- Write in_group.csv ---
    log("Writing in_group.csv...")

    ig_rows = []
    for t in teams:
        ig_rows.append([t["team_name"], t["group"]])

    with open(IMPORT_DIR / "in_group.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["team_name", "group_name"])
        writer.writerows(ig_rows)
    log(f"  IN_GROUP edges: {len(ig_rows)}")

    # --- Summary ---
    log("\n" + "=" * 60)
    log("DATA PREPARATION COMPLETE")
    log("=" * 60)
    log(f"  Players:      {len(player_rows):>10}")
    log(f"  Clubs:        {len(club_rows):>10}")
    log(f"  Teams:        {len(teams):>10}")
    log(f"  Groups:       {len(groups):>10}")
    log(f"  PLAYED_FOR:   {len(played_for_rows):>10}")
    log(f"  PLAYS_FOR:    {len(pf_rows):>10}")
    log(f"  REPRESENTS:   {len(rep_rows):>10}")
    log(f"  IN_GROUP:     {len(ig_rows):>10}")
    log(f"\nOutput: {IMPORT_DIR}")


if __name__ == "__main__":
    main()
