import pandas as pd
from sleeper_api import get_league, get_users, get_rosters, get_matchups
import os

# === CONFIGURATION ===
LEAGUE_ID = "1253206000861712385"
OUTPUT_DIR = "data"

# === HELPER FUNCTIONS ===

def fetch_week_data(league_id, week):
    """Fetch all league data for a given week."""
    league = get_league(league_id)
    users = get_users(league_id)
    rosters = get_rosters(league_id)
    matchups = get_matchups(league_id, week)
    return league, users, rosters, matchups


def make_dataframe(league, users, rosters, matchups):
    """Combine user, roster, and matchup data into a DataFrame."""
    user_map = {u["user_id"]: u["display_name"] for u in users}
    roster_map = {r["roster_id"]: user_map.get(r["owner_id"], "Unknown") for r in rosters}

    df = pd.DataFrame(matchups)
    df["owner_name"] = df["roster_id"].map(roster_map)
    df = df[["roster_id", "owner_name", "points"]].sort_values("points", ascending=False)
    return df


def save_results(df, league, week):
    """Save results to CSV and Excel, and print summary."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    csv_path = os.path.join(OUTPUT_DIR, f"week_{week}_results.csv")
    excel_path = os.path.join(OUTPUT_DIR, f"week_{week}_results.xlsx")

    df.to_csv(csv_path, index=False)
    df.to_excel(excel_path, index=False)

    print(f"\n🏈 WEEK {week} RESULTS - {league['name']}")
    print(df.to_string(index=False))
    print(f"\n✅ Saved to:\n  • {csv_path}\n  • {excel_path}")


# === MAIN SCRIPT ===
if __name__ == "__main__":
    # Choose whether to pull one week or multiple
    START_WEEK = 1
    END_WEEK = 9  # adjust this as the season progresses

    for week in range(START_WEEK, END_WEEK + 1):
        league, users, rosters, matchups = fetch_week_data(LEAGUE_ID, week)

        if not matchups:
            print(f"\n⚠️ No matchup data found for week {week}")
            continue

        df = make_dataframe(league, users, rosters, matchups)
        save_results(df, league, week)

    print("\n🎯 All weeks processed successfully!")
