import os
import pandas as pd
import streamlit as st

# 1. Page configuration
st.set_page_config(page_title="FEPL 4-3-3 Squads & Pricing Viewer", layout="wide")

# Resolve path relative to this script's folder (works both locally and on Streamlit Cloud)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(BASE_DIR, 'FEPL_Players_Initial_Pricing.csv')

@st.cache_data
def load_data():
    return pd.read_csv(CSV_FILE)

# Load data into session state so live edits persist
if "df" not in st.session_state:
    st.session_state.df = load_data()

df = st.session_state.df

# 2. Sidebar: Team Selector & Budget Overview
st.sidebar.title("FEPL Squad Viewer (4-3-3)")
teams = sorted(df["team"].dropna().unique().tolist())
selected_team = st.sidebar.selectbox("Select Team (20 Teams):", teams)

team_df = df[df["team"] == selected_team].copy()
team_df = team_df.sort_values(by=["total_minutes", "total_points"], ascending=False)

# Enforce strict 4-3-3 formation based on most minutes played per position
starting_gk = team_df[team_df["position"] == "G"].head(1)
starting_def = team_df[team_df["position"] == "D"].head(4)
starting_mid = team_df[team_df["position"] == "M"].head(3)
starting_fwd = team_df[team_df["position"] == "F"].head(3)

starting_xi = pd.concat([starting_gk, starting_def, starting_mid, starting_fwd])

# Remaining players go to the Bench
bench_df = team_df[~team_df["player_id"].isin(starting_xi["player_id"])].copy()
bench_df = bench_df.sort_values(by=["price", "total_minutes"], ascending=False)

# Sidebar metrics
st.sidebar.markdown("---")
st.sidebar.metric("Total Squad Players", len(team_df))
st.sidebar.metric("Starting XI (4-3-3) Cost", f"{starting_xi['price'].sum():.1f} M")
st.sidebar.metric("Bench Players", len(bench_df))
st.sidebar.metric("Average Team Price", f"{team_df['price'].mean():.2f} M")

# 3. Custom CSS for Pitch & Player Cards
st.markdown("""
<style>
.pitch-container {
    background: linear-gradient(180deg, #1e7e34 0%, #28a745 50%, #1e7e34 100%);
    border: 3px solid #ffffff;
    border-radius: 14px;
    padding: 25px 15px;
    box-shadow: 0 4px 15px rgba(0,0,0,0.3);
}
.pitch-row-label {
    color: rgba(255,255,255,0.85);
    font-size: 12px;
    font-weight: bold;
    text-transform: uppercase;
    letter-spacing: 1px;
    text-align: center;
    margin-bottom: 6px;
}
.player-card {
    background-color: #ffffff;
    border-radius: 10px;
    padding: 8px 6px;
    text-align: center;
    box-shadow: 0 3px 6px rgba(0,0,0,0.25);
    margin: 4px auto;
    border-top: 4px solid #0d6efd;
}
.player-name {
    font-weight: 700;
    font-size: 13px;
    color: #111111;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.player-price {
    background-color: #111111;
    color: #ffd700;
    font-weight: 800;
    font-size: 13px;
    border-radius: 6px;
    padding: 2px 8px;
    margin-top: 5px;
    display: inline-block;
}
.player-pts {
    font-size: 11px;
    color: #555555;
    margin-top: 3px;
}
.bench-card {
    background-color: #f8f9fa;
    border-left: 5px solid #6c757d;
    border-radius: 8px;
    padding: 8px 12px;
    margin-bottom: 8px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    color: #111111;
}
</style>
""", unsafe_allow_html=True)

# 4. Main Layout: Bench on the Left, 4-3-3 Pitch on the Right
st.title(f"{selected_team} — Squad & Pricing (4-3-3)")

col_bench, col_pitch = st.columns([1.1, 2.4], gap="large")

# --- LEFT COLUMN: BENCH ---
with col_bench:
    st.subheader(f"Bench ({len(bench_df)})")
    if bench_df.empty:
        st.info("No bench players found.")
    else:
        for _, row in bench_df.iterrows():
            st.markdown(f"""
            <div class="bench-card">
                <div>
                    <strong>{row['player_name']}</strong><br>
                    <small style="color:#666;">Pos: {row['position']} | Mins: {int(row['total_minutes'])} | Pts: {int(row['total_points'])}</small>
                </div>
                <div style="background:#212529; color:#ffd700; font-weight:bold; padding:4px 10px; border-radius:6px;">
                    {row['price']:.1f} M
                </div>
            </div>
            """, unsafe_allow_html=True)

# --- RIGHT COLUMN: STARTING XI PITCH (4-3-3) ---
with col_pitch:
    st.subheader("Starting XI — 4-3-3 Formation")
    
    def render_pitch_line(line_df, label, border_color):
        if line_df.empty:
            return
        st.markdown(f'<div class="pitch-row-label">{label}</div>', unsafe_allow_html=True)
        cols = st.columns(len(line_df))
        for idx, (_, player) in enumerate(line_df.iterrows()):
            with cols[idx]:
                st.markdown(f"""
                <div class="player-card" style="border-top-color: {border_color};">
                    <div class="player-name" title="{player['player_name']}">{player['player_name']}</div>
                    <div class="player-price">{player['price']:.1f} M</div>
                    <div class="player-pts">{int(player['total_points'])} pts | {int(player['total_minutes'])}'</div>
                </div>
                """, unsafe_allow_html=True)

    st.markdown('<div class="pitch-container">', unsafe_allow_html=True)
    render_pitch_line(starting_gk, "Goalkeeper (1)", "#ffc107")
    st.write("")
    render_pitch_line(starting_def, "Defenders (4)", "#0dcaf0")
    st.write("")
    render_pitch_line(starting_mid, "Midfielders (3)", "#198754")
    st.write("")
    render_pitch_line(starting_fwd, "Forwards (3)", "#dc3545")
    st.markdown('</div>', unsafe_allow_html=True)

# 5. Quick Price Editor, Save & Download
st.markdown("---")
with st.expander("Edit Player Prices for This Team"):
    edited_team = st.data_editor(
        team_df[["player_id", "player_name", "position", "total_minutes", "total_points", "ppg", "price"]],
        disabled=["player_id", "player_name", "position", "total_minutes", "total_points", "ppg"],
        column_config={
            "price": st.column_config.NumberColumn("Price (M)", min_value=4.0, max_value=15.0, step=0.5, format="%.1f")
        },
        use_container_width=True,
        hide_index=True
    )
    
    btn_col1, btn_col2 = st.columns([1, 1])
    with btn_col1:
        if st.button("Apply & Save Locally"):
            for _, r in edited_team.iterrows():
                st.session_state.df.loc[st.session_state.df["player_id"] == r["player_id"], "price"] = r["price"]
            st.session_state.df.to_csv(CSV_FILE, index=False, encoding="utf-8-sig")
            st.success("Prices updated!")
            st.rerun()
            
    with btn_col2:
        csv_bytes = st.session_state.df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
        st.download_button(
            label="Download Full Updated CSV",
            data=csv_bytes,
            file_name="FEPL_Players_Initial_Pricing_UPDATED.csv",
            mime="text/csv"
        )