import streamlit as st
import plotly.express as px
import pandas as pd
import os
import time
import numpy as np
import plotly.graph_objects as go

from draft import build_draft_df

# === CONFIG ===
st.set_page_config(page_title="Fantasy League Dashboard", layout="wide")
DATA_FOLDER = "data"
DATA_DIR = "draft_data"
LEAGUE_ID = "1253206000861712385"
LATEST_WEEK = 9  # change this as new weeks get added



# === HELPER ===


# === load all weeks CSVs ===
def load_all_weeks():
    """Load all weekly CSVs from the data folder into one DataFrame."""
    csv_files = sorted(
        [f for f in os.listdir(DATA_FOLDER) if f.endswith(".csv")],
        key=lambda f: int(f.split("_")[1])  # assumes filenames like week_9_results.csv
    )

    if not csv_files:
        st.warning("No CSV files found in the data folder.")
        return None

    dfs = []
    for file in csv_files:
        week_num = int(file.split("_")[1])
        df = pd.read_csv(os.path.join(DATA_FOLDER, file))

        # Clean and standardize each week’s data
        df = df.drop(columns=["team_id", "roster_id"], errors="ignore")
        df = df.rename(columns={
            "owner_name": "Team",
            "points": "Points"
        })
        df["week"] = week_num

        dfs.append(df) 

    # Combine all weeks after the loop
    all_weeks = pd.concat(dfs, ignore_index=True)
    all_weeks["Rank"] = all_weeks.groupby("week")["Points"].rank(ascending=False).astype(int)

    return all_weeks

# Podium Style for tables
def podium_styles(df):
    """
    Adds a 🥇🥈🥉 medal column and highlights the top 3 rows.
    Returns the styled DataFrame ready for st.dataframe().
    """
    df = df.copy()

    # --- Add medal column ---
    medals = ["🥇", "🥈", "🥉"] + [""] * max(0, len(df) - 3)
    df.insert(0, " ", medals)  # adds medal column at far left

    # --- Build style frame ---
    styles = pd.DataFrame("", index=df.index, columns=df.columns)
    if len(df) > 0:
        styles.iloc[0, :] = "background-color: #FFD700; font-weight: 600"  # gold
    if len(df) > 1:
        styles.iloc[1, :] = "background-color: #C0C0C0; font-weight: 600"  # silver
    if len(df) > 2:
        styles.iloc[2, :] = "background-color: #CD7F32; font-weight: 600"  # bronze

    # --- Apply styles & formatting ---
    styled = (
        df.style
        .apply(lambda _: styles, axis=None)
        .format({"Points": "{:.2f}"})
        .set_properties(subset=["Record"], **{"text-align": "center"})
    )
    return styled

#All-play helper
import numpy as np

import numpy as np

def add_all_play(week_df):
    """
    Calculates 'All-Play' record (W-L-T) and Win% for each team in a single week.
    Expects columns: 'Team' and 'Points'
    """
    # safety check
    if not {"Team", "Points"}.issubset(week_df.columns):
        raise KeyError("Expected columns 'Team' and 'Points' in week_df.")

    df = week_df[["Team", "Points"]].reset_index(drop=True).copy()
    pts = df["Points"].to_numpy(dtype=float)
    n = len(pts)

    # compare every team to every other team
    cmp = pts[:, None] - pts[None, :]
    wins  = (cmp > 0).sum(axis=1)
    ties  = (cmp == 0).sum(axis=1) - 1
    losses = (n - 1) - wins - ties
    win_pct = (wins + 0.5 * ties) / np.maximum(n - 1, 1)

    df["All-Play"] = [f"{w}-{l}-{t}" for w, l, t in zip(wins, losses, ties)]
    df["AP Win%"] = win_pct.round(3)

    return df

def format_df(df):
    """Return a styled DataFrame with consistent 2-decimal formatting."""
    return df.style.format(precision=2)
    


# === trend line for points per week ===
def show_trend_chart(df):

    st.subheader("📈 Team Performance Over Time")

    # Build long-form data once
    trend_df = (
        df.pivot_table(index="week", columns="Team", values="Points", aggfunc="sum")
          .reset_index()
          .melt(id_vars="week", var_name="Team", value_name="Points")
    )

    all_teams = sorted(df["Team"].unique())
    keys = {team: f"chk_{team}" for team in all_teams}

    # --- Initialize checkbox state on first load ---
    for team, key in keys.items():
        if key not in st.session_state:
            st.session_state[key] = True  # default: all selected

    # --- Buttons that actually flip the checkbox states ---
    c1, c2 = st.columns([1, 1])
    with c1:
        if st.button("Toggle None"):
            for key in keys.values():
                st.session_state[key] = False
            st.rerun()  # ensure the UI reflects the new states immediately
    with c2:
        if st.button("Toggle All"):
            for key in keys.values():
                st.session_state[key] = True
            st.rerun()

    # --- Checkbox grid ---
    cols = st.columns(3)  # change to 2/4 if you prefer
    selected = []
    for i, team in enumerate(all_teams):
        with cols[i % 3]:
            if st.checkbox(team, key=keys[team]):
                selected.append(team)

    if not selected:
        st.warning("No teams selected.")
        return

    # --- Filter and plot ---
    filtered = trend_df[trend_df["Team"].isin(selected)]
    fig = px.line(
        filtered,
        x="week",
        y="Points",
        color="Team",
        markers=True,
        hover_name="Team",
        labels={"week": "Week", "Points": "Points"},
    )
    fig.update_layout(template="plotly_white", hovermode="x unified", height=500)
    st.plotly_chart(fig, use_container_width=True)

def add_weekly_variance(df):
    """
    Calculates weekly variance stats for each team across all weeks.
    Expects full season DataFrame with columns: Team, Points, week
    """
    import pandas as pd
    stats = (
        df.groupby("Team", as_index=False)
          .agg(
              avg_points=("Points", "mean"),
              std_dev=("Points", "std"),
              min_points=("Points", "min"),
              max_points=("Points", "max"),
              weeks_played=("week", "nunique"),
          )
    )

    # Compute 20-point swings relative to their own average
    results = []
    for _, row in stats.iterrows():
        team = row["Team"]
        team_weeks = df[df["Team"] == team]["Points"]
        avg = row["avg_points"]

        explosions = (team_weeks > avg + 20).sum()
        busts      = (team_weeks < avg - 20).sum()
        total      = len(team_weeks)

        results.append({
            "Team": team,
            "Average": round(avg, 2),
            "Std Dev": round(row["std_dev"], 2),
            "Min": round(row["min_points"], 2),
            "Max": round(row["max_points"], 2),
            "Explosions (+20)": explosions,
            "Busts (-20)": busts,
            "Expl%": round(explosions / total, 2),
            "Bust%": round(busts / total, 2)
        })

    return pd.DataFrame(results).sort_values("Std Dev", ascending=False)





# === UI ===
st.title("🏈 Fantasy Football League Dashboard")
st.markdown("Live view of all weekly results and season averages.")

refresh_interval = st.sidebar.slider("Auto-refresh every (seconds)", 5, 60, 10)
view_option = st.sidebar.radio(
    "View:",
    ["Weekly Leaderboard", "Season Summary", "Performance Trends", "Weekly Variance", "Draft Board"]
)

placeholder = st.empty()

while True:
    df = load_all_weeks()
    if df is not None:
        with placeholder.container():
            if view_option == "Weekly Leaderboard":
                week_selected = st.selectbox(
                    "Select Week",
                    sorted(df["week"].unique()),
                    index=len(df["week"].unique()) - 1
                )

                week_df = (
                    df[df["week"] == week_selected]
                    .sort_values("Points", ascending=False)
                    .drop(columns=["team_id", "roster_id", "week"], errors="ignore")
                    .loc[:, ["Team", "Points"]]
                    .copy()
                    )

                st.subheader(f"🏆 Week {week_selected} Leaderboard")

                ap = add_all_play(week_df)

                week_df = week_df.merge(ap[["Team", "All-Play", "AP Win%"]], on="Team", how="left")


                # 🧹 Clean up columns before displaying
                display_week = (
                    week_df
                    .drop(columns=["team_id", "roster_id", "week"], errors="ignore")
                    .rename(columns={"All-Play": "Record"})
                    .loc[:, ["Team", "Points", "Record"]]
                )

                # 🧾 Show the cleaned table
                st.dataframe(podium_styles(display_week), hide_index=True)

                # 🏅 Show top scorer metric (uses the cleaned dataframe)
                top_scorer = display_week.iloc[0]
                st.metric(
                    "Top Scorer",
                    f"{top_scorer['Team']}",
                    f"{top_scorer['Points']:.2f} pts"
                )

            elif view_option == "Season Summary":
                season_df = (
                    df.groupby("Team", as_index=False)
                      .agg(total_points=("Points", "sum"),
                           avg_points=("Points", "mean"))
                      .sort_values("total_points", ascending=False)
                )
                st.subheader("📊 Season Summary")
                st.dataframe(season_df.style.background_gradient(cmap="YlOrBr"))
                st.bar_chart(season_df.set_index("Team")["total_points"])
            
            elif view_option == "Performance Trends":
                    show_trend_chart(df)

            elif view_option == "Weekly Variance":
                st.subheader("📈 Weekly Variance & Volatility")

                variance_df = add_weekly_variance(df)

                st.dataframe(
                    variance_df.style.background_gradient(cmap="YlOrRd", subset=["Std Dev"]),
                    hide_index=True
                )

                st.caption("Higher standard deviation = more week-to-week volatility.")

            elif view_option == "Draft Board":
                
                with st.spinner("Loading draft..."):
                    draft, draft_df, traded_df = build_draft_df(LEAGUE_ID, output_dir="draft_data")

                st.subheader(f"🧾 Draft Board — Season {draft.get('season')} ({draft.get('type','draft')})")
                # Pretty columns
                board = draft_df.loc[:, ["Round", "Pick", "Overall", "Team", "Player", "Pos", "NFL"]]
                st.dataframe(board.style.format(precision=2), hide_index=True)
                board = board.rename(columns={
                    "round":"Round","pick_in_round":"Pick","overall":"Overall"
                })

                if traded_df is not None and not traded_df.empty:
                    st.markdown("**🔁 Traded Picks (season-level)**")
                    trades = traded_df.loc[:, ["season","round","draft_slot","from_team","to_team"]].rename(columns={
                        "season":"Season","round":"Round","draft_slot":"Original Slot",
                        "from_team":"From","to_team":"To"
                    })
                    st.dataframe(trades, hide_index=True)

            elif view_option == "Draft Board v2":
                

                # Define colors by position
                pos_colors = {
                    "QB": "#FFC300",
                    "RB": "#28B463",
                    "WR": "#1F77B4",
                    "TE": "#AF7AC5",
                    "DEF": "#7DCEA0",
                    "K": "#F1948A",
                }

                # Build same board pivot
                draft_df["Display"] = draft_df["Player"] + "<br>(" + draft_df["Pos"].fillna("") + ")"
                board = draft_df.pivot(index="Round", columns="Team", values="Display").fillna("")

                # Color matrix by position
                color_grid = draft_df.pivot(index="Round", columns="Team", values="Pos").fillna("")
                colors = color_grid.applymap(lambda pos: pos_colors.get(pos, "#F2F3F4")).values.tolist()

                fig = go.Figure(
                    data=go.Table(
                        header=dict(
                            values=["Round"] + list(board.columns),
                            fill_color="#D6EAF8",
                            align="center"
                        ),
                        cells=dict(
                            values=[board.index.tolist()] + [board[col].tolist() for col in board.columns],
                            fill_color=[["#F9F9F9"] + colors[i] for i in range(len(board.index))],
                            align="center",
                            height=25
                        )
                    )
                )

                fig.update_layout(width=1200, height=600)
                st.plotly_chart(fig, use_container_width=True)


    time.sleep(refresh_interval)
    st.rerun()

