"""Users (administrators only): who may approve and edit in the online app.

Inviting someone to the private app on share.streamlit.io lets them open it; this list decides what they may do.
"""
import streamlit as st

from sff import config as C, data as D
from simple import auth as A, theme as T

T.banner("Users", "Who may approve suggestions and edit activities in the online app")
if not A.is_admin():
    st.info("Only administrators can see this page.")
    st.stop()
if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon="✅")

st.caption("Roles: **admin** can change everything; **vp** approves suggestions and edits activities in their own "
           "area; **viewer** can only look. Anyone not listed here can only look. People also need an invitation "
           "to the app (share.streamlit.io › the app › Share), using the same email.")
users = D.load_users()
st.dataframe(users.rename(columns={"email": "Email", "name": "Name", "role": "Role", "area": "Area",
                                   "added": "Added or changed"}), hide_index=True, width="stretch")

with st.form("u_add"):
    st.markdown("**Add or change a user**")
    c1, c2 = st.columns(2)
    email = c1.text_input("Email *", placeholder="name@cerritos.edu")
    name = c2.text_input("Name *")
    c3, c4 = st.columns(2)
    role = c3.selectbox("Role", D.ROLES, index=1)
    area = c4.selectbox("Area (for a VP)", ["—", *C.AREAS])
    if st.form_submit_button("Save user", type="primary"):
        if "@" not in email or not name.strip():
            st.error("Type an email and a name.")
        elif role == "vp" and area == "—":
            st.error("Choose the VP's area.")
        else:
            D.save_user(email, name, role, None if area == "—" else area)
            st.session_state["flash"] = f"Saved {name.strip()}."
            st.rerun()

if not users.empty:
    with st.form("u_code"):
        st.markdown("**Access code** (people sign in with their email and this code)")
        who_c = st.selectbox("Give a new code to", users["email"].tolist(), index=None, placeholder="Choose an email")
        if st.form_submit_button("Make a new code") and who_c:
            st.session_state["new_code"] = (who_c, D.set_user_code(who_c))
            st.rerun()
    if nc := st.session_state.pop("new_code", None):
        st.success(f"New access code for {nc[0]}: **{nc[1]}**. Copy it now; it isn't shown again. "
                   "The old code no longer works.")
    with st.form("u_rm"):
        who = st.selectbox("Remove a user", users["email"].tolist(), index=None, placeholder="Choose an email")
        if st.form_submit_button("Remove") and who:
            if who == A.user().get("email"):
                st.error("You can't remove yourself.")
            else:
                D.remove_user(who)
                st.session_state["flash"] = f"Removed {who}."
                st.rerun()
