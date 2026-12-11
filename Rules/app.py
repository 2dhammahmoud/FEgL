import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path

st.set_page_config(page_title="FEPL Points & BPS Explorer", layout="wide")

@st.cache_data
def load_and_calculate(csv_path):
    df = pd.read_csv(csv_path)
    df.columns = df.columns.str.strip()

    # Create match_id automatically if missing in the CSV
    if 'match_id' not in df.columns:
        for alt in ['matchId', 'event_id', 'fixture_id', 'game_id']:
            if alt in df.columns:
                df['match_id'] = df[alt]
                break
        else:
            if 'opponent' in df.columns:
                df['match_id'] = (
                    df['gameweek'].astype(str) + "_" +
                    df.apply(lambda r: "_".join(sorted([str(r['team']), str(r['opponent'])])), axis=1)
                )
            else:
                df['match_id'] = df['gameweek'].astype(str) + "_" + df['team'].astype(str)


# --- Streamlit UI ---
st.title("⚽ Fantasy Egyptian Premier League — Points & BPS Explorer")

CSV_FILE = Path(__file__).parent / "All_Gameweeks_1_to_10_CLEAN.csv"
df = load_and_calculate(CSV_FILE)

col1, col2 = st.columns(2)
with col1:
    selected_gw = st.selectbox("Select Gameweek:", sorted(df['gameweek'].unique()))

gw_df = df[df['gameweek'] == selected_gw]
matches = gw_df.groupby('match_id')['team'].unique().apply(lambda x: " vs ".join(x)).to_dict()

with col2:
    selected_match_id = st.selectbox(
        "Select Match:",
        options=list(matches.keys()),
        format_func=lambda x: f"{matches[x]} (ID: {x})"
    )

match_df = gw_df[gw_df['match_id'] == selected_match_id].sort_values(
    by=['bonus_points', 'bps', 'total_points'], ascending=[False, False, False]
)

st.subheader("🏆 Top 3 Bonus Points Performers (BPS)")
top3 = match_df.head(3)
cols = st.columns(3)

for idx, (_, row) in enumerate(top3.iterrows()):
    with cols[idx]:
        st.markdown(f"### #{idx+1} — {row['player_name']} ({row['position']})")
        st.caption(f"Club: {row['team']} | Minutes Played: {int(row['minutes_played'])}'")
        c1, c2, c3 = st.columns(3)
        c1.metric("Total Points", f"{int(row['total_points'])} pts")
        c2.metric("Bonus", f"+{int(row['bonus_points'])} pts")
        c3.metric("BPS Score", int(row['bps']))

        with st.expander("🔍 Points & Stats Breakdown"):
            breakdown = {
                "Minutes Played": int(row['pts_minutes']),
                f"Goals ({int(row['goals'])})": int(row['pts_goals']),
                f"Assists ({int(row['goalAssist'])})": int(row['pts_assists']),
                "Clean Sheet": int(row['pts_cs']),
                f"Saves ({int(row['saves'])})": int(row['pts_saves']),
                f"Penalty Saves ({int(row['penaltySave'])})": int(row['pts_pen_save']),
                f"DC Bonus (Total DC: {int(row['dc'])})": int(row['pts_dc']),
                f"AC Bonus (Total AC: {int(row['ac'])})": int(row['pts_ac']),
                "Goals Conceded Deduction": int(row['pts_conceded']),
                "Cards Deduction": int(row['pts_cards']),
                "Other Deductions (Pen Miss / Own Goal)": int(row['pts_misc_ded']),
                "Bonus Points": int(row['bonus_points']),
            }
            for k, v in breakdown.items():
                if v != 0:
                    st.write(f"- **{k}:** `{v:+d}` pts")

            st.markdown("---")
            st.write(
                f"**Key BPS Stats:** Shots on Target: `{int(row['onTargetScoringAttempt'])}` | "
                f"Key Passes: `{int(row['keyPass'])}` | Big Chances Created: `{int(row['bigChanceCreated'])}` | "
                f"Tackles Won: `{int(row['wonTackle'])}` | Interceptions: `{int(row['interceptionWon'])}` | "
                f"Clearances: `{int(row['totalClearance'])}` | Ball Recoveries: `{int(row['ballRecovery'])}`"
            )

st.markdown("---")
st.subheader("📊 Full Match Player Breakdown")
table_cols = [
    'player_name', 'team', 'position', 'minutes_played', 'goals', 'goalAssist',
    'dc', 'ac', 'pts_dc', 'pts_ac', 'base_points', 'bps', 'bonus_points', 'total_points'
]
st.dataframe(match_df[table_cols].reset_index(drop=True), use_container_width=True)