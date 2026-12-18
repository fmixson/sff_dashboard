"""Who is using the app, and what they may change.

On the laptop (data/sff.db) everyone is an admin who types their name, as before.
Online (Neon) the app is private on Streamlit Community Cloud: people sign in with the email Frank invited, and
st.user.email says who they are. Their role comes from the app_users table:
  admin   (Frank): everything;
  vp      approves suggestions and edits activities in their own area (config.AREAS);
  viewer  reads only (also anyone signed in who isn't in app_users).
Microsoft sign-in (st.login with Entra ID) can replace the invitation later without changing the roles.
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
        email = _email()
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
    else:
        st.sidebar.caption(f"Signed in as {u['email'] or 'a guest'} (view only). Ask Frank Mixson for access.")
