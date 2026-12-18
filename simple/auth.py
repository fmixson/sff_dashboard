"""Who is using the app, and what they may change.

On the laptop (data/sff.db) everyone is an admin who types their name, as before.
Online (Neon) the app is private on Streamlit Community Cloud: people sign in with the email Frank invited, and
st.user.email says who they are. Their role comes from the app_users table:
  admin   (Frank): everything;
  vp      approves suggestions and edits activities in their own area (config.AREAS);
  viewer  reads only (also anyone signed in who isn't in app_users).
If Streamlit doesn't pass the email on, people sign in in the sidebar with their email and the access code Frank
gave them (Users page, or: python -m tools.neon_sync code <email>). Only a salted hash of each code is stored.
Microsoft sign-in (st.login with Entra ID) can replace both later without changing the roles.
"""
import os

import streamlit as st

from sff import data as D, db

VIEWER = {"email": None, "name": "", "role": "viewer", "area": None}


def _email() -> str | None:
    if os.environ.get("SFF_TEST_EMAIL"):   # automated tests only
        return os.environ["SFF_TEST_EMAIL"].lower()
    try:
        e = st.user.get("email") if hasattr(st.user, "get") else getattr(st.user, "email", None)
    except Exception:
        e = None
    return str(e).strip().lower() if e else None


def current_user() -> dict:
    """The signed-in person: {email, name, role, area, local}. Also sets what this session may save."""
    if not db.is_pg():
        u = {"email": None, "name": st.session_state.get("who", ""), "role": "admin", "area": None, "local": True}
    else:
        email = st.session_state.get("sff_login_email") or _email()
        u = dict(VIEWER, email=email, local=False)
        if email:
            users = D.load_users()
            hit = users[users["email"].str.lower() == email]
            if not hit.empty:
                r = hit.iloc[0]
                u.update(name=r["name"], role=r["role"], area=r["area"] if isinstance(r["area"], str) else None)
        if u["name"]:
            st.session_state["who"] = u["name"]
    st.session_state["sff_can_write"] = u["role"] in ("admin", "vp")
    st.session_state["sff_user"] = u
    return u


def user() -> dict:
    return st.session_state.get("sff_user") or current_user()


def signed_in() -> bool:
    """True online, where the name comes from the sign-in rather than a text box."""
    u = user()
    return not u.get("local") and bool(u.get("name"))


def is_admin() -> bool:
    return user()["role"] == "admin"


def can_edit(area: str | None) -> bool:
    """May this person change an activity (or decide a suggestion) in this area?"""
    u = user()
    if u["role"] == "admin":
        return True
    return u["role"] == "vp" and bool(area) and area == u.get("area")


def name_box(label: str = "Your name *", key: str = None, where=st):
    """The 'Your name' box: typed on the laptop, filled in and locked online."""
    u = user()
    if signed_in():
        return where.text_input(label, value=u["name"], key=key, disabled=True)
    return where.text_input(label, value=st.session_state.get("who", ""), key=key)


def sidebar():
    u = user()
    if u.get("local"):
        return
    if u["name"]:
        what = {"admin": "administrator", "vp": f"approver for {u['area']}", "viewer": "view only"}[u["role"]]
        st.sidebar.caption(f"Signed in as **{u['name']}** ({what})")
        if st.session_state.get("sff_login_email") and st.sidebar.button("Sign out", key="sff_signout"):
            for k in ("sff_login_email", "sff_user", "who"):
                st.session_state.pop(k, None)
            st.rerun()
        return
    st.sidebar.caption(f"Signed in as {u['email'] or 'a guest'} (view only).")
    with st.sidebar.form("sff_signin"):
        st.markdown("**Sign in to approve or edit**")
        email = st.text_input("Cerritos email")
        code = st.text_input("Access code", type="password", help="Frank Mixson gives you this code.")
        if st.form_submit_button("Sign in"):
            if D.check_user_code(email, code):
                st.session_state["sff_login_email"] = email.strip().lower()
                st.session_state.pop("sff_user", None)
                st.rerun()
            else:
                st.error("That email and code don't match. Ask Frank Mixson for a new code.")
