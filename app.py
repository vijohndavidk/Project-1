import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import plotly.express as px
from sklearn.linear_model import LogisticRegression
import base64

# =========================
# CONFIG
# =========================
st.set_page_config(page_title="Habit Analyzer Pro", layout="wide")

# =========================
# UI FIX
# =========================
st.markdown("""
<style>
.stApp { background-color:#0e1117; color:white; }
section[data-testid="stSidebar"] { background:#111827; }
section[data-testid="stSidebar"] * { color:white !important; }
label { color:white !important; }
input { background:#1f2937 !important; color:white !important; }

.stButton > button {
    background: linear-gradient(90deg,#38bdf8,#ec4899);
    color:white;
    border-radius:10px;
    font-weight:bold;
}

[data-testid="metric-container"] {
    background:#1f2937;
    padding:15px;
    border-radius:10px;
}

[data-testid="metric-container"] * {
    color:white !important;
}
</style>
""", unsafe_allow_html=True)

# =========================
# DATABASE
# =========================
conn = sqlite3.connect("habits.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
username TEXT PRIMARY KEY,
password TEXT,
avatar BLOB
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS habits(
id INTEGER PRIMARY KEY AUTOINCREMENT,
username TEXT,
date TEXT,
habit TEXT,
status INTEGER
)
""")
conn.commit()

# =========================
# AUTH
# =========================
def register(u,p):
    try:
        cursor.execute("INSERT INTO users VALUES (?, ?, NULL)", (u,p))
        conn.commit()
        return True
    except:
        return False

def login(u,p):
    cursor.execute("SELECT * FROM users WHERE username=? AND password=?", (u,p))
    return cursor.fetchone()

# =========================
# ML FIX (IMPORTANT)
# =========================
def train_model(df):

    if len(df) < 5:
        return None

    df["day"] = pd.to_datetime(df["date"]).dt.day

    # 🔥 FIX: check at least 2 classes
    if len(df["status"].unique()) < 2:
        return None

    model = LogisticRegression()
    model.fit(df[["day"]], df["status"])
    return model

# =========================
# SESSION
# =========================
if "user" not in st.session_state:
    st.session_state.user = None

# =========================
# LOGIN
# =========================
if not st.session_state.user:

    st.title("🔐 Smart Habit Analyzer")

    tab1, tab2 = st.tabs(["Login", "Register"])

    with tab1:
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")

        if st.button("Login"):
            if login(u,p):
                st.session_state.user = u
                st.rerun()
            else:
                st.error("Invalid credentials")

    with tab2:
        u = st.text_input("New Username")
        p = st.text_input("New Password", type="password")

        if st.button("Register"):
            if register(u,p):
                st.success("Registered!")
            else:
                st.error("User exists")

# =========================
# MAIN APP
# =========================
else:

    st.sidebar.title("🧠 Habit Analyzer")
    st.sidebar.success(st.session_state.user)

    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.rerun()

    page = st.sidebar.radio(
        "Navigate",
        ["Dashboard","Analytics","Add Habit","Profile"]
    )

    df = pd.read_sql_query(
        "SELECT * FROM habits WHERE username=?",
        conn, params=(st.session_state.user,)
    )

    # =========================
    # DASHBOARD
    # =========================
    if page == "Dashboard":

        st.title("📊 Dashboard")

        if not df.empty:
            total = len(df)
            completed = df["status"].sum()
            consistency = round((completed/total)*100,2)

            c1,c2,c3 = st.columns(3)
            c1.metric("Total", total)
            c2.metric("Completed", completed)
            c3.metric("Consistency", f"{consistency}%")

            stats = df.groupby("habit")["status"].mean().reset_index()

            fig = px.bar(stats, x="habit", y="status", color="habit", template="plotly_dark")
            st.plotly_chart(fig, use_container_width=True)

    # =========================
    # ANALYTICS
    # =========================
    elif page == "Analytics":

        st.title("📈 Analytics")

        if not df.empty:
            df["date"] = pd.to_datetime(df["date"])
            df["week"] = df["date"].dt.isocalendar().week

            weekly = df.groupby("week")["status"].mean().reset_index()

            fig = px.line(weekly, x="week", y="status", markers=True, template="plotly_dark")
            st.plotly_chart(fig, use_container_width=True)

            # ✅ SAFE ML
            model = train_model(df)

            if model:
                pred = model.predict([[datetime.today().day+1]])[0]

                if pred == 1:
                    st.success("📈 Likely to complete tomorrow")
                else:
                    st.warning("⚠️ Might miss tomorrow")

            else:
                st.info("ℹ️ Need both Done & Not Done data to predict")

            # Export
            csv = df.to_csv(index=False).encode()
            st.download_button("📤 Export Report", csv, "report.csv")

    # =========================
    # ADD HABIT
    # =========================
    elif page == "Add Habit":

        st.title("➕ Add Habit")

        col1,col2 = st.columns(2)
        habit = col1.text_input("Habit")
        status = col2.selectbox("Status",["Done","Not Done"])

        if st.button("Add"):
            conn.execute(
                "INSERT INTO habits VALUES (NULL,?,?,?,?)",
                (st.session_state.user,
                 datetime.today().strftime("%Y-%m-%d"),
                 habit,
                 1 if status=="Done" else 0)
            )
            conn.commit()
            st.success("Added!")
            st.rerun()

    # =========================
    # PROFILE
    # =========================
    elif page == "Profile":

        st.title("👤 Profile")

        cursor.execute("SELECT avatar FROM users WHERE username=?", (st.session_state.user,))
        res = cursor.fetchone()

        if res and res[0]:
            st.image(base64.b64decode(res[0]), width=120)

        uploaded = st.file_uploader("Upload Avatar", type=["png","jpg"])

        if uploaded:
            cursor.execute(
                "UPDATE users SET avatar=? WHERE username=?",
                (base64.b64encode(uploaded.read()), st.session_state.user)
            )
            conn.commit()
            st.success("Updated!")
            st.rerun()

        st.write(f"User: {st.session_state.user}")