import os
import requests
import pandas as pd
import json
import time

BASE = "https://api.sleeper.app/v1"
DATA_DIR = "draft_data"


def _get(url):
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    return r.json()


def get_league_drafts(league_id: str):
    return _get(f"{BASE}/league/{league_id}/drafts")


def get_draft_picks(draft_id: str):
    return _get(f"{BASE}/draft/{draft_id}/picks")


def get_traded_picks(league_id: str):
    return _get(f"{BASE}/league/{league_id}/traded_picks")


def get_users(league_id: str):
    return _get(f"{BASE}/league/{league_id}/users")


def get_rosters(league_id: str):
    return _get(f"{BASE}/league/{league_id}/rosters")


def get_players(ttl_hours=24):
    """Fetch player metadata with 24h local cache."""
    os.makedirs(DATA_DIR, exist_ok=True)
    cache_path = os.path.join(DATA_DIR, "players_nfl.json")

    if os.path.exists(cache_path):
        mtime = time.time() - os.path.getmtime(cache_path)
        if mtime < ttl_hours * 3600:
            with open(cache_path, "r") as f:
                return json.load(f)

    print("Fetching fresh player data from Sleeper API...")
    data = _get(f"{BASE}/players/nfl")
    with open(cache_path, "w") as f:
        json.dump(data, f)
    return data


def build_draft_df(league_id: str, output_dir="draft_data"):
    os.makedirs(output_dir, exist_ok=True)

    drafts = get_league_drafts(league_id)
    if not drafts:
        raise RuntimeError("No drafts found for this league.")

    draft = sorted(drafts, key=lambda d: d.get("season", 0))[-1]
    draft_id = draft["draft_id"]

    picks = get_draft_picks(draft_id)
    users = get_users(league_id)
    rosters = get_rosters(league_id)
    players = get_players()

    user_name = {u["user_id"]: u.get("display_name", f"user_{u['user_id']}") for u in users}
    roster_owner = {r["roster_id"]: user_name.get(r["owner_id"], "Unknown") for r in rosters}

    def pfield(pid, key, default=""):
        try:
            return players[pid].get(key, default)
        except Exception:
            return default

    rows = []
    teams_in_round = (
        draft.get("settings", {}).get("teams")
        or len({p.get("roster_id") for p in picks if p.get("roster_id")})
    )

    for p in picks:
        # Sleeper’s overall pick number
        overall = p.get("pick_no") or p.get("pick") or p.get("overall")

        # Compute pick within round (1..teams)
        if overall and teams_in_round:
            pick_in_round = ((int(overall) - 1) % int(teams_in_round)) + 1
        else:
            pick_in_round = None

        rows.append({
            "Round": p.get("round"),
            "Pick": pick_in_round,             
            "Overall": overall,                
            "Roster ID": p.get("roster_id"),
            "Team": roster_owner.get(p.get("roster_id"), "Unknown"),
            "Player ID": p.get("player_id"),
            "Player": (
                pfield(p.get("player_id"), "full_name")
                or f"{p.get('metadata', {}).get('first_name', '')} {p.get('metadata', {}).get('last_name', '')}".strip()
            ),
            "Pos": pfield(p.get("player_id"), "position"),
            "NFL": pfield(p.get("player_id"), "team"),
            "Keeper": bool(p.get("is_keeper", False)),
        })


    df = pd.DataFrame(rows).sort_values(["Round", "Pick"]).reset_index(drop=True)

    traded = pd.DataFrame(get_traded_picks(league_id))
    if not traded.empty:
        traded = traded.rename(columns={
            "roster_id": "to_roster_id",
            "previous_owner_id": "from_roster_id"
        })
        traded["From Team"] = traded["from_roster_id"].map(roster_owner)
        traded["To Team"] = traded["to_roster_id"].map(roster_owner)

    draft_csv = os.path.join(output_dir, f"{draft_id}_draft_picks.csv")
    df.to_csv(draft_csv, index=False)
    if not traded.empty:
        traded_csv = os.path.join(output_dir, f"{draft_id}_traded_picks.csv")
        traded.to_csv(traded_csv, index=False)

    print(f"\n✅ Draft picks saved to {draft_csv}")
    if not traded.empty:
        print(f"✅ Traded picks saved to {traded_csv}")

    return draft, df, traded


if __name__ == "__main__":
    LEAGUE_ID = "1253206000861712385"  # your league ID
    draft, draft_df, traded_df = build_draft_df(LEAGUE_ID)

    print("\nDraft:", draft.get("season"), draft.get("type"), draft.get("status"))
    print(draft_df.head())

    if not traded_df.empty:
        print("\n🔁 Traded Picks:")
        print(traded_df.head())
