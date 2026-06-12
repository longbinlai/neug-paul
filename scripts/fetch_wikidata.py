#!/usr/bin/env python3
"""
Fetch football (soccer) data from Wikidata SPARQL endpoint and save as CSV files.

Outputs (in data/):
  - players.csv        : wikidata_id, name, birth_date, nationality_id
  - clubs.csv          : wikidata_id, name, country
  - teams.csv          : wikidata_id, name, country_code, fifa_ranking
  - plays_for.csv      : player_id, club_id, start_date, end_date
  - nationality.csv    : player_id, country_id

Usage:
  python3 fetch_wikidata.py           # full extraction (~388k players)
  python3 fetch_wikidata.py --test    # test mode: 10k players max

Strategy:
  Wikidata SPARQL has a ~60s timeout. ORDER BY on large result sets causes
  timeouts. Our approach:
    1) Fetch bulk IDs/relationships in single queries (no ORDER BY -- fast)
    2) Fetch labels + details using VALUES-based batches (~1000 IDs per query)
    3) Checkpoints saved after each step for resumability
"""

import csv
import json
import sys
import time
from pathlib import Path

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CHECKPOINT_DIR = DATA_DIR / ".checkpoints"

VALUES_BATCH_SIZE = 1000  # IDs per VALUES query for label/detail fetching
REQUEST_TIMEOUT = 120
MAX_RETRIES = 5
RETRY_BACKOFF = 10
INTER_BATCH_DELAY = 2  # seconds between batches

USER_AGENT = (
    "NeuGWorldCup2026DataBot/1.0 "
    "(https://github.com/example/neug-worldcup-2026; bot@example.com) "
    "Python/requests"
)

HEADERS = {
    "Accept": "application/sparql-results+json",
    "User-Agent": USER_AGENT,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def log(msg: str):
    """Print and flush immediately for progress visibility."""
    print(msg, flush=True)


def sparql_query(query: str) -> list[dict]:
    """Execute a SPARQL query via POST and return the bindings list."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(
                SPARQL_ENDPOINT,
                data={"query": query},
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
            if resp.status_code == 429:
                wait = RETRY_BACKOFF * attempt * 3
                log(f"  Rate limited (429). Waiting {wait}s ...")
                time.sleep(wait)
                continue
            if resp.status_code in (502, 503, 504):
                wait = RETRY_BACKOFF * attempt
                log(f"  Server error {resp.status_code} on attempt {attempt}/{MAX_RETRIES}. Retrying in {wait}s ...")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()["results"]["bindings"]
        except requests.exceptions.ReadTimeout:
            wait = RETRY_BACKOFF * attempt
            log(f"  Timeout on attempt {attempt}/{MAX_RETRIES}. Retrying in {wait}s ...")
            time.sleep(wait)
        except requests.exceptions.RequestException as exc:
            wait = RETRY_BACKOFF * attempt
            log(f"  Error on attempt {attempt}/{MAX_RETRIES}: {exc}. Retrying in {wait}s ...")
            time.sleep(wait)
    raise RuntimeError(f"SPARQL query failed after {MAX_RETRIES} attempts")


def qid(uri: str) -> str:
    """Extract QID from a Wikidata entity URI."""
    if uri.startswith("http://www.wikidata.org/entity/"):
        return uri[len("http://www.wikidata.org/entity/"):]
    return uri


def val(binding: dict, key: str, default: str = "") -> str:
    """Safely extract a value from a SPARQL binding, stripping entity URI prefix."""
    if key in binding:
        return qid(binding[key]["value"])
    return default


def save_checkpoint(name: str, data):
    """Save checkpoint data to disk."""
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    with open(CHECKPOINT_DIR / f"{name}.json", "w") as f:
        json.dump(data, f)


def load_checkpoint(name: str):
    """Load checkpoint data if it exists."""
    path = CHECKPOINT_DIR / f"{name}.json"
    if path.exists():
        try:
            with open(path) as f:
                return json.load(f)
        except (json.JSONDecodeError, KeyError):
            log(f"  Corrupt checkpoint for {name}, starting fresh")
    return None


def write_csv(filename: str, headers: list[str], rows: list[list]) -> int:
    """Write rows to CSV in DATA_DIR. Returns row count."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    filepath = DATA_DIR / filename
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)
    log(f"  Wrote {len(rows)} rows to {filepath}")
    return len(rows)


def fetch_labels_and_birth(
    entity_ids: list[str],
    checkpoint_name: str,
    batch_size: int = VALUES_BATCH_SIZE,
) -> dict[str, dict]:
    """
    Fetch labels and birth dates for a list of entity IDs using VALUES batches.
    Returns {qid: {"label": str, "birthDate": str}}.
    """
    ckpt = load_checkpoint(checkpoint_name)
    results = ckpt if ckpt else {}
    already_done = set(results.keys())
    remaining = [eid for eid in entity_ids if eid not in already_done]

    if remaining:
        log(f"  Fetching labels for {len(remaining)} entities ({len(already_done)} cached) ...")

    for i in range(0, len(remaining), batch_size):
        batch = remaining[i : i + batch_size]
        values_str = " ".join(f"wd:{eid}" for eid in batch)
        query = f"""
SELECT ?entity ?entityLabel ?birthDate WHERE {{
  VALUES ?entity {{ {values_str} }}
  OPTIONAL {{ ?entity wdt:P569 ?birthDate . }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en" . }}
}}"""
        log(f"  Labels batch {i // batch_size + 1}/{(len(remaining) + batch_size - 1) // batch_size} ({len(batch)} IDs) ...")
        t0 = time.time()
        bindings = sparql_query(query)
        elapsed = time.time() - t0
        log(f"    Got {len(bindings)} rows in {elapsed:.1f}s")

        for b in bindings:
            eid = val(b, "entity")
            if eid:
                bd = val(b, "birthDate")
                results[eid] = {
                    "label": val(b, "entityLabel"),
                    "birthDate": bd[:10] if bd else "",
                }

        save_checkpoint(checkpoint_name, results)

        if i + batch_size < len(remaining):
            time.sleep(INTER_BATCH_DELAY)

    return results


def fetch_entity_labels(
    entity_ids: list[str],
    checkpoint_name: str,
    extra_props: str = "",
    extra_select: str = "",
    batch_size: int = VALUES_BATCH_SIZE,
) -> dict[str, dict]:
    """
    Fetch labels (and optional extra properties) for entities using VALUES batches.
    Returns {qid: {"label": str, ...extra fields}}.
    """
    ckpt = load_checkpoint(checkpoint_name)
    results = ckpt if ckpt else {}
    already_done = set(results.keys())
    remaining = [eid for eid in entity_ids if eid not in already_done]

    if remaining:
        log(f"  Fetching details for {len(remaining)} entities ({len(already_done)} cached) ...")

    for i in range(0, len(remaining), batch_size):
        batch = remaining[i : i + batch_size]
        values_str = " ".join(f"wd:{eid}" for eid in batch)
        query = f"""
SELECT ?entity ?entityLabel {extra_select} WHERE {{
  VALUES ?entity {{ {values_str} }}
  {extra_props}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en" . }}
}}"""
        batch_num = i // batch_size + 1
        total_batches = (len(remaining) + batch_size - 1) // batch_size
        log(f"  Details batch {batch_num}/{total_batches} ({len(batch)} IDs) ...")
        t0 = time.time()
        bindings = sparql_query(query)
        elapsed = time.time() - t0
        log(f"    Got {len(bindings)} rows in {elapsed:.1f}s")

        for b in bindings:
            eid = val(b, "entity")
            if eid:
                entry = {"label": val(b, "entityLabel")}
                # Extract any extra bound variables from the select
                for var in extra_select.split():
                    var_name = var.lstrip("?")
                    if var_name and var_name in b:
                        entry[var_name] = val(b, var_name)
                results[eid] = entry

        save_checkpoint(checkpoint_name, results)

        if i + batch_size < len(remaining):
            time.sleep(INTER_BATCH_DELAY)

    return results


# ---------------------------------------------------------------------------
# Extraction functions
# ---------------------------------------------------------------------------


def fetch_teams() -> int:
    """Fetch national football teams. Small dataset, single query works."""
    log("\n=== Fetching national teams ===")

    ckpt = load_checkpoint("teams_raw")
    if ckpt:
        bindings = ckpt
        log(f"  Using cached teams data ({len(bindings)} rows)")
    else:
        query = """
SELECT ?team ?teamLabel ?countryCode ?fifaRanking WHERE {
  ?team wdt:P31 wd:Q6979593 .
  OPTIONAL { ?team wdt:P298 ?countryCode . }
  OPTIONAL { ?team wdt:P1352 ?fifaRanking . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en" . }
}"""
        log("  Fetching all national teams ...")
        t0 = time.time()
        bindings = sparql_query(query)
        log(f"  Got {len(bindings)} rows in {time.time() - t0:.1f}s")
        save_checkpoint("teams_raw", bindings)

    # Deduplicate
    seen = {}
    for b in bindings:
        tid = val(b, "team")
        if tid and tid.startswith("Q") and tid not in seen:
            seen[tid] = b

    rows = []
    for tid, b in seen.items():
        rows.append([
            tid,
            val(b, "teamLabel"),
            val(b, "countryCode"),
            val(b, "fifaRanking"),
        ])

    return write_csv("teams.csv", ["wikidata_id", "name", "country_code", "fifa_ranking"], rows)


def fetch_player_ids(max_rows: int = 0) -> list[str]:
    """Fetch all association football player IDs (fast bulk query, no ORDER BY)."""
    log("\n=== Fetching player IDs ===")

    ckpt = load_checkpoint("player_ids")
    if ckpt:
        player_ids = ckpt
        log(f"  Using cached player IDs ({len(player_ids)} IDs)")
    else:
        query = "SELECT ?player WHERE { ?player wdt:P106 wd:Q937857 . }"
        log("  Fetching all player IDs ...")
        t0 = time.time()
        bindings = sparql_query(query)
        elapsed = time.time() - t0
        log(f"  Got {len(bindings)} player IDs in {elapsed:.1f}s")

        player_ids = list({qid(b["player"]["value"]) for b in bindings if "player" in b})
        player_ids.sort()  # Sort locally (fast) for determinism
        save_checkpoint("player_ids", player_ids)

    if max_rows > 0:
        player_ids = player_ids[:max_rows]
        log(f"  Limited to {len(player_ids)} players (--test mode)")

    return player_ids


def fetch_players(player_ids: list[str]) -> int:
    """Fetch player details (labels, birth dates) and write players.csv."""
    log("\n=== Fetching player details ===")

    details = fetch_labels_and_birth(player_ids, "player_details")

    rows = []
    for pid in player_ids:
        info = details.get(pid, {})
        rows.append([
            pid,
            info.get("label", ""),
            info.get("birthDate", ""),
            "",  # nationality_id filled later
        ])

    return write_csv("players.csv", ["wikidata_id", "name", "birth_date", "nationality_id"], rows)


def fetch_nationality(max_rows: int = 0) -> int:
    """Fetch player-nationality relationships."""
    log("\n=== Fetching nationality ===")

    ckpt = load_checkpoint("nationality_raw")
    if ckpt:
        bindings = ckpt
        log(f"  Using cached nationality data ({len(bindings)} rows)")
    else:
        query = """
SELECT ?player ?country WHERE {
  ?player wdt:P106 wd:Q937857 ;
          wdt:P27 ?country .
}"""
        log("  Fetching all nationality relationships ...")
        t0 = time.time()
        bindings = sparql_query(query)
        log(f"  Got {len(bindings)} rows in {time.time() - t0:.1f}s")
        save_checkpoint("nationality_raw", bindings)

    rows = []
    for b in bindings:
        pid = val(b, "player")
        cid = val(b, "country")
        if pid and cid:
            rows.append([pid, cid])

    if max_rows > 0:
        # Filter to only include players we care about
        rows = rows[:max_rows]

    return write_csv("nationality.csv", ["player_id", "country_id"], rows)


def fetch_plays_for(max_rows: int = 0) -> int:
    """Fetch player-club relationships with dates."""
    log("\n=== Fetching plays_for ===")

    ckpt = load_checkpoint("plays_for_raw")
    if ckpt:
        bindings = ckpt
        log(f"  Using cached plays_for data ({len(bindings)} rows)")
    else:
        query = """
SELECT ?player ?club ?startDate ?endDate WHERE {
  ?player wdt:P106 wd:Q937857 ;
          p:P54 ?stmt .
  ?stmt ps:P54 ?club .
  OPTIONAL { ?stmt pq:P580 ?startDate . }
  OPTIONAL { ?stmt pq:P582 ?endDate . }
}"""
        log("  Fetching all plays_for relationships ...")
        t0 = time.time()
        bindings = sparql_query(query)
        log(f"  Got {len(bindings)} rows in {time.time() - t0:.1f}s")
        save_checkpoint("plays_for_raw", bindings)

    rows = []
    for b in bindings:
        pid = val(b, "player")
        cid = val(b, "club")
        if pid and cid:
            sd = val(b, "startDate")
            ed = val(b, "endDate")
            rows.append([
                pid,
                cid,
                sd[:10] if sd else "",
                ed[:10] if ed else "",
            ])

    if max_rows > 0:
        rows = rows[:max_rows]

    return write_csv("plays_for.csv", ["player_id", "club_id", "start_date", "end_date"], rows)


def fetch_clubs() -> int:
    """Derive club IDs from plays_for.csv, then fetch labels."""
    log("\n=== Fetching clubs ===")

    # Get unique club IDs from plays_for.csv
    plays_for_file = DATA_DIR / "plays_for.csv"
    club_ids = set()
    if plays_for_file.exists():
        with open(plays_for_file, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                cid = row["club_id"]
                if cid and cid.startswith("Q"):
                    club_ids.add(cid)
    log(f"  Found {len(club_ids)} unique clubs from plays_for.csv")

    if not club_ids:
        # Fallback: query directly
        log("  Fetching club IDs from Wikidata ...")
        query = "SELECT DISTINCT ?club WHERE { ?player wdt:P106 wd:Q937857 ; wdt:P54 ?club . }"
        bindings = sparql_query(query)
        club_ids = {qid(b["club"]["value"]) for b in bindings if "club" in b}
        log(f"  Got {len(club_ids)} club IDs")

    club_ids_sorted = sorted(club_ids)

    # Fetch labels and country for clubs
    details = fetch_entity_labels(
        club_ids_sorted,
        "club_details",
        extra_props="OPTIONAL { ?entity wdt:P17 ?country . }",
        extra_select="?country",
    )

    rows = []
    for cid in club_ids_sorted:
        info = details.get(cid, {})
        rows.append([
            cid,
            info.get("label", ""),
            info.get("country", ""),
        ])

    return write_csv("clubs.csv", ["wikidata_id", "name", "country"], rows)


def backfill_player_nationality():
    """Update players.csv nationality_id from nationality.csv."""
    players_file = DATA_DIR / "players.csv"
    nat_file = DATA_DIR / "nationality.csv"
    if not players_file.exists() or not nat_file.exists():
        return

    # Build player -> first nationality mapping
    nat_map = {}
    with open(nat_file, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pid = row["player_id"]
            if pid not in nat_map:
                nat_map[pid] = row["country_id"]

    # Read and update players
    rows = []
    with open(players_file, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["nationality_id"] = nat_map.get(row["wikidata_id"], "")
            rows.append(row)

    with open(players_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["wikidata_id", "name", "birth_date", "nationality_id"])
        writer.writeheader()
        writer.writerows(rows)

    filled = sum(1 for r in rows if r["nationality_id"])
    log(f"  Backfilled nationality for {filled}/{len(rows)} players")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    test_mode = "--test" in sys.argv
    max_rows = 10000 if test_mode else 0  # 0 = unlimited

    if test_mode:
        log("*** TEST MODE: max 10,000 rows per entity ***\n")
    else:
        log("Full extraction mode\n")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    counts = {}
    t_start = time.time()

    # 1. Teams (small, single query)
    counts["teams"] = fetch_teams()

    # 2. Player IDs (bulk, fast)
    player_ids = fetch_player_ids(max_rows)

    # 3. Player details (labels + birth dates via VALUES batches)
    counts["players"] = fetch_players(player_ids)

    # 4. Nationality (bulk, fast)
    counts["nationality"] = fetch_nationality(max_rows)

    # 5. Plays_for (bulk, fast)
    counts["plays_for"] = fetch_plays_for(max_rows)

    # 6. Clubs (derived from plays_for, then labels via VALUES)
    counts["clubs"] = fetch_clubs()

    # 7. Backfill nationality into players.csv
    log("\n=== Backfilling player nationalities ===")
    backfill_player_nationality()

    elapsed = time.time() - t_start

    # Report
    log("\n" + "=" * 60)
    log("EXTRACTION COMPLETE")
    log("=" * 60)
    log(f"Total time: {elapsed:.0f}s ({elapsed / 60:.1f} min)\n")

    log(f"{'File':<25} {'Rows':>10} {'Size':>12}")
    log("-" * 50)
    total_size = 0
    for name in ["players.csv", "clubs.csv", "teams.csv", "plays_for.csv", "nationality.csv"]:
        fp = DATA_DIR / name
        if fp.exists():
            sz = fp.stat().st_size
            total_size += sz
            key = name.replace(".csv", "")
            log(f"{name:<25} {counts.get(key, '?'):>10} {sz / 1024 / 1024:>10.2f} MB")
    log("-" * 50)
    log(f"{'TOTAL':<25} {sum(counts.values()):>10} {total_size / 1024 / 1024:>10.2f} MB")

    # Data quality checks
    log("\n=== Data Quality Notes ===")

    # Check for players without names
    players_file = DATA_DIR / "players.csv"
    if players_file.exists():
        with open(players_file, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        no_name = sum(1 for r in rows if not r["name"] or r["name"].startswith("Q"))
        no_birth = sum(1 for r in rows if not r["birth_date"])
        no_nat = sum(1 for r in rows if not r["nationality_id"])
        log(f"  Players without English name: {no_name}/{len(rows)} ({100*no_name/max(len(rows),1):.1f}%)")
        log(f"  Players without birth date: {no_birth}/{len(rows)} ({100*no_birth/max(len(rows),1):.1f}%)")
        log(f"  Players without nationality: {no_nat}/{len(rows)} ({100*no_nat/max(len(rows),1):.1f}%)")

    # Check plays_for date coverage
    pf_file = DATA_DIR / "plays_for.csv"
    if pf_file.exists():
        with open(pf_file, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            pf_rows = list(reader)
        no_start = sum(1 for r in pf_rows if not r["start_date"])
        no_end = sum(1 for r in pf_rows if not r["end_date"])
        log(f"  Plays_for without start_date: {no_start}/{len(pf_rows)} ({100*no_start/max(len(pf_rows),1):.1f}%)")
        log(f"  Plays_for without end_date: {no_end}/{len(pf_rows)} ({100*no_end/max(len(pf_rows),1):.1f}%)")

    # Check clubs without country
    clubs_file = DATA_DIR / "clubs.csv"
    if clubs_file.exists():
        with open(clubs_file, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            club_rows = list(reader)
        no_country = sum(1 for r in club_rows if not r["country"])
        log(f"  Clubs without country: {no_country}/{len(club_rows)} ({100*no_country/max(len(club_rows),1):.1f}%)")

    # Clean up checkpoints on success
    if CHECKPOINT_DIR.exists():
        import shutil
        shutil.rmtree(CHECKPOINT_DIR)
        log("\nCheckpoints cleaned up.")

    log("\nDone!")


if __name__ == "__main__":
    main()
