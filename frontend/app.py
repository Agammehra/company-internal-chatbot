"""
app.py - Streamlit frontend for the Company Internal Chatbot
"""
import streamlit as st
import requests
import json
from datetime import datetime
import os

# ── Config ─────────────────────────────────────────────────────────────────────
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

ROLE_COLORS = {
    "c_level":    "#6C3CE1",
    "finance":    "#1B6CA8",
    "marketing":  "#E16C3C",
    "hr":         "#3CA85A",
    "engineering":"#3C8CA8",
    "employee":   "#888888",
}

ROLE_LABELS = {
    "c_level":    "C-Level Executive",
    "finance":    "Finance",
    "marketing":  "Marketing",
    "hr":         "Human Resources",
    "engineering":"Engineering",
    "employee":   "Employee",
}

DEPT_ICONS = {
    "finance":    "💰",
    "marketing":  "📣",
    "hr":         "👥",
    "engineering":"⚙️",
    "general":    "📖",
}

# ── Page Setup ─────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Company Internal Chatbot",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Main background */
.stApp { background-color: #0F1117; color: #FAFAFA; }

/* Chat messages */
.user-msg {
    background: linear-gradient(135deg, #1B6CA8, #2980B9);
    border-radius: 18px 18px 4px 18px;
    padding: 14px 18px;
    margin: 8px 0 8px 60px;
    color: white;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
}
.bot-msg {
    background: linear-gradient(135deg, #1E2128, #252830);
    border-radius: 18px 18px 18px 4px;
    padding: 14px 18px;
    margin: 8px 60px 8px 0;
    border: 1px solid #2E3340;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
}
.source-card {
    background: #1A1D24;
    border: 1px solid #2E3340;
    border-left: 4px solid #6C3CE1;
    border-radius: 8px;
    padding: 10px 14px;
    margin: 4px 0;
    font-size: 0.85em;
}
.role-badge {
    display: inline-block;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 0.8em;
    font-weight: bold;
    margin-bottom: 8px;
}
.metric-card {
    background: #1E2128;
    border: 1px solid #2E3340;
    border-radius: 12px;
    padding: 16px;
    text-align: center;
}
.dept-tag {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 12px;
    font-size: 0.75em;
    margin: 2px;
    background: #2E3340;
}
.confidence-bar {
    height: 6px;
    border-radius: 3px;
    background: linear-gradient(90deg, #E74C3C, #F39C12, #27AE60);
    margin: 4px 0;
}
</style>
""", unsafe_allow_html=True)


# ── API Helpers ────────────────────────────────────────────────────────────────
def api_login(username: str, password: str):
    try:
        r = requests.post(
            f"{BACKEND_URL}/api/auth/login",
            json={"username": username, "password": password},
            timeout=15,
        )
        if r.status_code == 200:
            return r.json(), None
        return None, r.json().get("detail", "Login failed.")
    except requests.ConnectionError:
        return None, "Cannot connect to backend. Is the server running?"
    except Exception as e:
        return None, str(e)


def api_chat(query: str, token: str, n_results: int = 5):
    try:
        r = requests.post(
            f"{BACKEND_URL}/api/chat/query",
            json={"query": query, "n_results": n_results},
            headers={"Authorization": f"Bearer {token}"},
            timeout=60,
        )
        if r.status_code == 200:
            return r.json(), None
        return None, r.json().get("detail", "Query failed.")
    except Exception as e:
        return None, str(e)


def api_get_users(token: str):
    try:
        r = requests.get(
            f"{BACKEND_URL}/api/admin/users",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        return r.json() if r.status_code == 200 else []
    except Exception:
        return []


def api_get_audit_logs(token: str, limit: int = 50):
    try:
        r = requests.get(
            f"{BACKEND_URL}/api/admin/audit-logs?limit={limit}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        return r.json() if r.status_code == 200 else []
    except Exception:
        return []


def api_create_user(token: str, user_data: dict):
    try:
        r = requests.post(
            f"{BACKEND_URL}/api/admin/users",
            json=user_data,
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        return r.json(), r.status_code == 201
    except Exception as e:
        return {"detail": str(e)}, False


def api_update_user(token: str, user_id: int, data: dict):
    try:
        r = requests.patch(
            f"{BACKEND_URL}/api/admin/users/{user_id}",
            json=data,
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        return r.status_code == 200
    except Exception:
        return False


def api_ingest(token: str, force: bool = False):
    try:
        r = requests.post(
            f"{BACKEND_URL}/api/admin/ingest?force_reload={str(force).lower()}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=120,
        )
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


# ── Session State Init ─────────────────────────────────────────────────────────
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
    st.session_state.token         = None
    st.session_state.user          = None
    st.session_state.messages      = []
    st.session_state.active_tab    = "chat"


# ════════════════════════════════════════════════════════════════════════════════
# LOGIN PAGE
# ════════════════════════════════════════════════════════════════════════════════
def show_login():
    col1, col2, col3 = st.columns([1, 1.6, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("""
        <div style='text-align:center; margin-bottom:32px;'>
            <div style='font-size:3.5em;'>🤖</div>
            <h1 style='color:#FAFAFA; margin:8px 0 4px;'>Company Chatbot</h1>
            <p style='color:#888; font-size:0.95em;'>AI-Powered Internal Knowledge Assistant</p>
        </div>
        """, unsafe_allow_html=True)

        with st.form("login_form"):
            username = st.text_input("Username", placeholder="Enter your username")
            password = st.text_input("Password", placeholder="Enter your password", type="password")
            submitted = st.form_submit_button("🔐  Sign In", use_container_width=True)

        if submitted:
            if not username or not password:
                st.error("Please enter both username and password.")
            else:
                with st.spinner("Authenticating..."):
                    data, error = api_login(username, password)
                if data:
                    st.session_state.authenticated = True
                    st.session_state.token         = data["access_token"]
                    st.session_state.user          = data["user"]
                    st.session_state.messages      = []
                    st.success(f"Welcome, {data['user']['full_name']}!")
                    st.rerun()
                else:
                    st.error(f"Login failed: {error}")

        # Demo credentials
        with st.expander("📋 Demo Credentials"):
            demo_users = [
                ("admin",    "Admin@123",   "C-Level (all access)"),
                ("alice",    "Finance@123", "Finance"),
                ("bob",      "Market@123",  "Marketing"),
                ("carol",    "HRPass@123",  "HR"),
                ("dave",     "Eng@12345",   "Engineering"),
                ("employee", "Emp@12345",   "General Employee"),
            ]
            for uname, pwd, role in demo_users:
                st.markdown(
                    f"`{uname}` / `{pwd}` — **{role}**",
                    unsafe_allow_html=False
                )


# ════════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ════════════════════════════════════════════════════════════════════════════════
def show_sidebar():
    user = st.session_state.user
    role = user["role"]
    color = ROLE_COLORS.get(role, "#888")

    with st.sidebar:
        # User profile
        st.markdown(f"""
        <div style='text-align:center; padding:16px 0 8px;'>
            <div style='font-size:2.5em;'>👤</div>
            <div style='font-weight:bold; font-size:1.1em; margin:4px 0;'>{user['full_name']}</div>
            <div style='color:#AAA; font-size:0.85em;'>@{user['username']}</div>
            <div class='role-badge' style='background:{color}22; color:{color}; border:1px solid {color}55; margin-top:8px;'>
                {ROLE_LABELS.get(role, role.upper())}
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.divider()

        # Navigation
        st.markdown("**Navigation**")
        if st.button("💬  Chat", use_container_width=True,
                      type="primary" if st.session_state.active_tab == "chat" else "secondary"):
            st.session_state.active_tab = "chat"
            st.rerun()

        if user["role"] == "c_level":
            if st.button("🛡️  Admin Panel", use_container_width=True,
                          type="primary" if st.session_state.active_tab == "admin" else "secondary"):
                st.session_state.active_tab = "admin"
                st.rerun()

        st.divider()

        # Access info
        st.markdown("**Your Data Access**")
        depts = user.get("accessible_departments",
                         [d for d in ("finance","marketing","hr","engineering","general")
                          if role == "c_level" or d == role or d == "general"])

        for dept in ["finance","marketing","hr","engineering","general"]:
            has_access = (role == "c_level") or (dept == role) or (dept == "general")
            icon  = DEPT_ICONS.get(dept, "📄")
            color2 = "#27AE60" if has_access else "#555"
            mark  = "✓" if has_access else "✗"
            st.markdown(
                f"<div style='color:{color2}; padding:2px 0; font-size:0.9em;'>"
                f"{icon} {mark} {dept.capitalize()}</div>",
                unsafe_allow_html=True
            )

        st.divider()

        # Settings
        n_results = st.slider("Results per query", 3, 10, 5)
        st.session_state.n_results = n_results

        st.divider()

        # Logout
        if st.button("🚪  Logout", use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()

        st.markdown(
            "<div style='text-align:center; color:#555; font-size:0.75em; margin-top:16px;'>"
            "🔒 Secured by RBAC + JWT</div>",
            unsafe_allow_html=True
        )


# ════════════════════════════════════════════════════════════════════════════════
# CHAT TAB
# ════════════════════════════════════════════════════════════════════════════════
def show_chat():
    st.markdown("### 💬 Internal Knowledge Chat")
    st.markdown(
        f"*Ask questions about company information. Results are filtered to your "
        f"**{ROLE_LABELS.get(st.session_state.user['role'], 'Employee')}** access level.*"
    )

    # Chat history
    chat_container = st.container()
    with chat_container:
        if not st.session_state.messages:
            role = st.session_state.user["role"]
            st.markdown(f"""
            <div class='bot-msg'>
                <strong>👋 Hello, {st.session_state.user['full_name']}!</strong><br><br>
                I'm your AI-powered company assistant. I can help you find information from 
                internal company documents based on your role.<br><br>
                <strong>Try asking:</strong>
                <ul>
                    <li>What is our Q1 2024 revenue?</li>
                    <li>What are the parental leave policies?</li>
                    <li>What is our engineering tech stack?</li>
                    <li>Tell me about recent marketing campaigns.</li>
                </ul>
            </div>
            """, unsafe_allow_html=True)
        else:
            for msg in st.session_state.messages:
                if msg["role"] == "user":
                    st.markdown(f"<div class='user-msg'>🧑 {msg['content']}</div>",
                                unsafe_allow_html=True)
                else:
                    st.markdown(f"<div class='bot-msg'>🤖 {msg['content']}</div>",
                                unsafe_allow_html=True)
                    # Sources
                    if msg.get("sources"):
                        with st.expander(f"📚 {len(msg['sources'])} Source Document(s)  |  Confidence: {msg['confidence']:.0%}"):
                            for src in msg["sources"]:
                                icon = DEPT_ICONS.get(src["department"], "📄")
                                st.markdown(f"""
                                <div class='source-card'>
                                    <strong>{icon} {src['file']}</strong>
                                    <span class='dept-tag'>{src['department'].capitalize()}</span>
                                    <span style='color:#888; float:right;'>relevance: {src['relevance']:.0%}</span>
                                    <br><small style='color:#AAA;'>{src['snippet']}</small>
                                </div>
                                """, unsafe_allow_html=True)

    # Input
    with st.form("chat_form", clear_on_submit=True):
        col1, col2 = st.columns([6, 1])
        with col1:
            user_input = st.text_input(
                "Your question",
                placeholder="Ask anything about company information...",
                label_visibility="collapsed"
            )
        with col2:
            submitted = st.form_submit_button("Send ➤", use_container_width=True)

    if submitted and user_input.strip():
        st.session_state.messages.append({"role": "user", "content": user_input})

        with st.spinner("🔍 Searching company knowledge base..."):
            n = getattr(st.session_state, "n_results", 5)
            result, error = api_chat(user_input, st.session_state.token, n_results=n)

        if result:
            st.session_state.messages.append({
                "role":       "assistant",
                "content":    result["answer"],
                "sources":    result["sources"],
                "confidence": result["confidence"],
            })
        else:
            st.session_state.messages.append({
                "role":    "assistant",
                "content": f"⚠️ Error: {error}",
                "sources": [],
                "confidence": 0.0,
            })
        st.rerun()

    # Clear chat
    if st.session_state.messages:
        if st.button("🗑️ Clear conversation"):
            st.session_state.messages = []
            st.rerun()


# ════════════════════════════════════════════════════════════════════════════════
# ADMIN TAB
# ════════════════════════════════════════════════════════════════════════════════
def show_admin():
    st.markdown("### 🛡️ Admin Panel")

    tab1, tab2, tab3 = st.tabs(["👥 User Management", "📋 Audit Logs", "🗄️ Vector Store"])

    # ── User Management ────────────────────────────────────────────────────────
    with tab1:
        st.markdown("#### All Users")
        users = api_get_users(st.session_state.token)

        if users:
            # Display table
            for u in users:
                role  = u["role"]
                color = ROLE_COLORS.get(role, "#888")
                status_icon = "🟢" if u["is_active"] else "🔴"
                with st.container():
                    c1, c2, c3, c4, c5 = st.columns([2, 2, 2, 1.5, 1])
                    c1.markdown(f"**{u['full_name']}**<br><small>@{u['username']}</small>",
                                unsafe_allow_html=True)
                    c2.markdown(f"<small>{u['email']}</small>", unsafe_allow_html=True)
                    c3.markdown(
                        f"<span style='color:{color}'>{ROLE_LABELS.get(role, role)}</span>",
                        unsafe_allow_html=True
                    )
                    c4.markdown(f"{status_icon} {'Active' if u['is_active'] else 'Inactive'}")
                    with c5:
                        if st.button("Edit", key=f"edit_{u['id']}"):
                            st.session_state[f"editing_{u['id']}"] = True

                    if st.session_state.get(f"editing_{u['id']}"):
                        with st.form(f"edit_form_{u['id']}"):
                            new_role   = st.selectbox("Role", list(ROLE_LABELS.keys()),
                                                       index=list(ROLE_LABELS.keys()).index(u["role"]))
                            new_dept   = st.text_input("Department", value=u.get("department",""))
                            new_active = st.checkbox("Active", value=u["is_active"])
                            save = st.form_submit_button("Save Changes")
                            if save:
                                ok = api_update_user(st.session_state.token, u["id"], {
                                    "role": new_role,
                                    "department": new_dept or None,
                                    "is_active": new_active,
                                })
                                if ok:
                                    st.success("User updated!")
                                    del st.session_state[f"editing_{u['id']}"]
                                    st.rerun()
                                else:
                                    st.error("Update failed.")
                    st.divider()

        st.markdown("#### ➕ Create New User")
        with st.form("create_user_form"):
            c1, c2 = st.columns(2)
            username  = c1.text_input("Username")
            email     = c2.text_input("Email")
            full_name = c1.text_input("Full Name")
            password  = c2.text_input("Password", type="password")
            role      = c1.selectbox("Role", list(ROLE_LABELS.keys()))
            department = c2.text_input("Department")
            if st.form_submit_button("Create User"):
                result, ok = api_create_user(st.session_state.token, {
                    "username": username, "email": email, "full_name": full_name,
                    "password": password, "role": role, "department": department,
                })
                if ok:
                    st.success(f"User '{username}' created successfully!")
                    st.rerun()
                else:
                    st.error(f"Failed: {result.get('detail', 'Unknown error')}")

    # ── Audit Logs ─────────────────────────────────────────────────────────────
    with tab2:
        st.markdown("#### Recent Activity Logs")
        logs = api_get_audit_logs(st.session_state.token, limit=100)
        if logs:
            for log in logs:
                ts    = log["timestamp"][:19].replace("T", " ")
                action_color = {
                    "login": "#27AE60", "logout": "#888",
                    "query": "#1B6CA8", "access_denied": "#E74C3C",
                }.get(log["action"], "#888")
                st.markdown(
                    f"<small style='color:#888;'>{ts}</small> "
                    f"<span style='color:{action_color}; font-weight:bold;'>[{log['action'].upper()}]</span> "
                    f"User #{log['user_id']} "
                    + (f"— <em>{log.get('query','')[:80]}</em>" if log.get("query") else ""),
                    unsafe_allow_html=True
                )
        else:
            st.info("No audit logs yet.")

    # ── Vector Store ───────────────────────────────────────────────────────────
    with tab3:
        st.markdown("#### Document Vector Store")
        st.info("The vector store indexes all company documents for semantic search.")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔄 Refresh Index (add new docs)"):
                with st.spinner("Indexing..."):
                    result = api_ingest(st.session_state.token, force=False)
                if result:
                    st.success(f"{result['message']} — {result['chunks_total']} chunks total.")
                else:
                    st.error("Ingestion failed.")
        with col2:
            if st.button("⚠️ Force Full Re-index"):
                with st.spinner("Re-indexing all documents..."):
                    result = api_ingest(st.session_state.token, force=True)
                if result:
                    st.success(f"Re-index complete — {result['chunks_total']} chunks.")
                else:
                    st.error("Re-index failed.")


# ════════════════════════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════════════════════════
def main():
    if not st.session_state.authenticated:
        show_login()
    else:
        show_sidebar()
        if st.session_state.active_tab == "chat":
            show_chat()
        elif st.session_state.active_tab == "admin":
            show_admin()


if __name__ == "__main__":
    main()
