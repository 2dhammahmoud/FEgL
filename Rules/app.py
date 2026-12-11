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

    req_cols = [
        'minutes_played', 'goals', 'goalAssist', 'clean_sheet', 'penaltyWon',
        'red_card', 'yellow_card', 'ownGoals', 'penaltyMiss', 'errorLeadToAGoal',
        'penaltyConceded', 'errorLeadToAShot', 'fouls', 'goals_conceded',
        'penaltySave', 'saves', 'keyPass', 'goodHighClaim', 'accurateKeeperSweeper',
        'clearanceOffLine', 'outfielderBlock', 'interceptionWon', 'wonTackle',
        'totalTackle', 'duelWon', 'wonContest', 'totalClearance', 'bigChanceMissed',
        'shotOffTarget', 'onTargetScoringAttempt', 'wasFouled', 'bigChanceCreated',
        'ballRecovery', 'totalPass', 'accuratePass'
    ]
    for col in req_cols:
        if col not in df.columns:
            df[col] = 0
    df[req_cols] = df[req_cols].fillna(0)

    # 1. Calculate DC and AC
    df['dc'] = df[['interceptionWon', 'totalTackle', 'outfielderBlock', 'duelWon', 'totalClearance']].sum(axis=1)
    df['ac'] = df[['wonContest', 'keyPass']].sum(axis=1)

    played = df['minutes_played'] > 0
    is_starter = df['minutes_played'] >= 60
    is_sub = played & (~is_starter)
    is_gk = df['position'] == 'G'
    is_def = df['position'] == 'D'
    is_mid = df['position'] == 'M'
    is_fwd = df['position'] == 'F'
    is_gk_def = df['position'].isin(['G', 'D'])
    is_mid_fwd = df['position'].isin(['M', 'F'])

    df['valid_cs'] = np.where((df['clean_sheet'] == 1) & is_starter & df['position'].isin(['G', 'D', 'M']), 1, 0)
    effective_yellow = np.where(df['red_card'] > 0, 0, df['yellow_card'])

    # 2. Base Points Breakdown
    df['pts_minutes'] = np.where(is_starter, 2, np.where(played, 1, 0))
    df['pts_goals'] = df['goals'] * df['position'].map({'G': 6, 'D': 6, 'M': 5, 'F': 4}).fillna(0)
    df['pts_assists'] = df['goalAssist'] * 3
    df['pts_cs'] = np.where(df['valid_cs'] == 1, df['position'].map({'G': 4, 'D': 4, 'M': 1, 'F': 0}).fillna(0), 0)
    df['pts_saves'] = np.where(is_gk, df['saves'] // 3, 0)
    df['pts_pen_save'] = np.where(is_gk, df['penaltySave'] * 5, 0)

    df['pts_dc'] = np.select(
        [is_def & (df['dc'] >= 15), is_mid & (df['dc'] >= 12), is_fwd & (df['dc'] >= 10)],
        [2, 2, 2], default=0
    )
    df['pts_ac'] = np.select(
        [is_def & (df['ac'] >= 2), is_mid & (df['ac'] >= 3), is_fwd & (df['ac'] >= 3)],
        [2, 2, 2], default=0
    )

    df['pts_conceded'] = np.where(is_gk_def, -(df['goals_conceded'] // 2), 0)
    df['pts_cards'] = -(effective_yellow * 1) - (df['red_card'] * 3)
    df['pts_misc_ded'] = -(df['penaltyMiss'] * 2) - (df['ownGoals'] * 2)

    df['base_points'] = (
        df['pts_minutes'] + df['pts_goals'] + df['pts_assists'] + df['pts_cs'] +
        df['pts_saves'] + df['pts_pen_save'] + df['pts_dc'] + df['pts_ac'] +
        df['pts_conceded'] + df['pts_cards'] + df['pts_misc_ded']
    )

    # 3. Calculate BPS
    df['bps'] = np.where(played, np.where(is_starter, 6, 3), 0)
    df['bps'] += df['goals'] * df['position'].map({'G': 12, 'D': 12, 'M': 18, 'F': 24}).fillna(0)
    df['bps'] += df['goalAssist'] * 9
    df['bps'] += np.where(is_starter & is_gk_def & (df['valid_cs'] == 1), 12, 0)
    df['bps'] += df['onTargetScoringAttempt'] * 2
    df['bps'] += df['wonContest'] * 1
    df['bps'] += df['wasFouled'] * 1
    df['bps'] += df['penaltyWon'] * 6

    pass_acc = np.where(df['totalPass'] >= 30, (df['accuratePass'] / df['totalPass'].replace(0, np.nan)) * 100, 0)
    df['bps'] += np.select([pass_acc >= 90, pass_acc >= 80, pass_acc >= 70], [6, 4, 2], default=0)

    df['bps'] += np.where(is_gk, df['saves'] * 2 + df['penaltySave'] * 15 + df['goodHighClaim'] * 1 + df['accurateKeeperSweeper'] * 1, 0)
    df['bps'] += df['clearanceOffLine'] * np.where(is_gk_def, 8, 6)
    df['bps'] += df['wonTackle'] * 2
    df['bps'] += (df['interceptionWon'] // 2) * 1
    df['bps'] += np.where(is_gk_def, (df['totalClearance'] // 2) * 1, (df['totalClearance'] // 3) * 1)
    df['bps'] += df['outfielderBlock'] * np.where(is_def, 2, 1)
    df['bps'] += (df['ballRecovery'] // 3) * 1
    df['bps'] += np.where(is_mid_fwd, (df['keyPass'] // 3) * 1, 0)
    df['bps'] += df['bigChanceCreated'] * 3

    sub_contrib = df['goals'] + df['goalAssist']
    df['bps'] += np.where(is_sub & (sub_contrib > 0), np.minimum(sub_contrib * 2, 4), 0)

    df['bps'] -= df['red_card'] * 9
    df['bps'] -= effective_yellow * 3
    df['bps'] -= df['ownGoals'] * 6
    df['bps'] -= df['penaltyMiss'] * 6
    df['bps'] -= df['penaltyConceded'] * 3
    df['bps'] -= df['errorLeadToAGoal'] * 3
    df['bps'] -= df['errorLeadToAShot'] * 1
    df['bps'] -= np.where(is_gk_def & (df['valid_cs'] == 0), df['goals_conceded'] * 4, 0)
    df['bps'] -= df['bigChanceMissed'] * 2
    df['bps'] -= df['shotOffTarget'] * 1
    df['bps'] -= df['fouls'] * 1

    df['bps'] = np.where(played, df['bps'].astype(int), 0)
    df['tackle_plus_inter'] = df['wonTackle'] + df['interceptionWon']

    # 4. Assign Bonus Points per Match
    def assign_bonus(m):
        tie_cols = ['bps', 'goals', 'goalAssist', 'keyPass', 'tackle_plus_inter', 'saves', 'minutes_played']
        m = m.sort_values(by=tie_cols, ascending=False).copy()
        m['bonus_points'] = 0
        tier_points = [3, 2, 1]
        i = 0
        while i < len(m) and i < 3:
            same_mask = (m[tie_cols].values == m[tie_cols].iloc[i].values).all(axis=1)
            tied_indices = m.index[same_mask]
            k = len(tied_indices)
            available_pts = sum(tier_points[i : min(i + k, 3)])
            m.loc[tied_indices, 'bonus_points'] = available_pts // k
            i += k
        return m

    df = df.groupby('match_id', group_keys=False).apply(assign_bonus)
    df['total_points'] = df['base_points'] + df['bonus_points']
    return df

# --- Streamlit UI ---
st.title("⚽ Fantasy Egyptian Premier League — Points & BPS Explorer")

CSV_FILE = Path(__file__).parent / "All_Gameweeks_1_to_10_CLEAN.csv"
df = load_and_calculate(CSV_FILE)

col1, col2 = st.columns(2)
with col1:
    selected_gw = st.selectbox("Select Gameweek:", sorted(df['gameweek'].dropna().unique()))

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