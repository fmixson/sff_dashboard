"""Suggested updates: review what the weekly update search found (board items, the President's Board Updates, email)
and accept, change or reject each suggestion. Nothing reaches the dashboard until someone accepts it here."""
import html

import pandas as pd
import streamlit as st

from sff import config as C, data as D, suggestions as SG
from simple import auth as A, forms as F, theme as T
from views import common

T.banner("Suggested updates",
         "Progress found by the weekly search of BoardDocs, the President's Board Updates and email. "
         "Accept, change or reject each one.")

if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon="✅")

me = A.user()
if me["role"] not in ("admin", "vp"):
    st.info("Suggested updates are reviewed by the VPs. Ask Frank Mixson if you need access.")
    st.stop()

all_files = SG.files()
if not all_files:
    st.info(f"No suggestions yet. The weekly search saves them to `{C.SUGGESTIONS_DIR}` as "
            "`suggested_updates_YYYY-MM-DD.json`; this page shows the newest one.")
    st.stop()

names = [f.name for f in reversed(all_files)]
c1, c2 = st.columns([2, 1])
pick = c1.selectbox("Search run", names, format_func=lambda n: n.replace("suggested_updates_", "").replace(".json", ""),
                    help="The newest run is shown first. Older runs stay here until every suggestion is decided.")
who_ = A.name_box(key="sg_who", where=c2)
d = SG.load(next(f for f in all_files if f.name == pick))
if SG.using_shared_copy():
    st.info("This is the shared copy of the suggestions. Links to email and SharePoint are removed, and decisions "
            "made here aren't kept: suggestions are reviewed in SFF at a Glance on Frank's computer.", icon="ℹ️")
sug, new, done = SG.pending(d)
moves = SG.pending_reassignments(d, done)

strat = D.strategies(common.matrix())
labels = {r.code: f"{r.code} – {r.element}" for r in strat.itertuples()}
acts = D.with_activity_status(D.all_activities(common.requests()), D.load_activity_status())
by_key = {r["activity_key"]: r for r in acts.to_dict("records")}

# A VP sees only the suggestions, new activities and owner changes in their own area.
if not A.is_admin():
    mine = lambda key: A.can_edit((by_key.get(key) or {}).get("area"))
    sug = [s for s in sug if mine(s.get("activity_key"))]
    moves = [m for m in moves if mine(m.get("activity_key"))]
    new = [n for n in new if A.can_edit(n.get("area"))]
    st.caption(f"Showing only {me['area']} activities.")

w = d.get("window", {})
st.caption(f"Run of {d.get('generated', '?')} · searched: " + "; ".join(f"{k}: {v}" for k, v in w.items())
           + f" · {len(sug)} updates and {len(new)} possible new activities still to review"
           + (f" · {len(moves)} owner changes to decide" if moves else "")
           + (f" · {len(done)} decided across all runs" if done else ""))

def save_wording(r: dict, new_text: str, name: str) -> bool:
    """Save a new activity description (a suggestion's "new_activity_text"), the same way "Update activities" does."""
    new_text = (new_text or "").strip()
    if not new_text or new_text == F.txt(r.get("activity")).strip():
        return False
    if r.get("activity_type") == D.TYPE_MANUAL:
        D.update_manual_activities(pd.DataFrame([{"id": int(str(r["activity_key"]).split("#")[1]),
                                                  "activity": new_text}]), name)
    else:
        D.set_activity_text(r["activity_key"], new_text, name)
    return True


def need_name() -> str | None:
    if not who_.strip():
        st.error("Please type your name at the top of the page first.")
        return None
    st.session_state["who"] = who_.strip()
    return who_.strip()


# Findings a manager already approved in their update sheet ("Approve this finding?" = Yes) go straight on the
# dashboard under the manager's name: one button uploads them all.
mgr = [s for s in sug if s.get("approved_by")]
sug = [s for s in sug if not s.get("approved_by")]

if mgr:
    T.band(f"Approved by managers ({len(mgr)})",
           "Each manager (or their VP) approved these in an update or approval sheet. Uploading saves the status, the "
           "“What has happened?” text and any new wording to each activity under their name.")
    rows = []
    for s in mgr:
        r = by_key.get(s["activity_key"])
        rows.append({"Manager": s["approved_by"], "Strategy": s.get("strategy"),
                     "Activity": (r or {}).get("activity", s.get("activity")),
                     "Status now": (r or {}).get("activity_status", "—"), "New status": s["suggested_status"],
                     "What has happened?": s.get("what_has_happened", "") or "(kept as saved)",
                     "New wording": s.get("new_activity_text") or ""})
    tbl = pd.DataFrame(rows)
    if not tbl["New wording"].any():
        tbl = tbl.drop(columns="New wording")
    st.dataframe(tbl, hide_index=True, width="stretch")
    if st.button(f"Put all {len(mgr)} on the dashboard", type="primary", key="sg_mgr_all") and (name := need_name()):
        done_n = 0
        for s in mgr:
            r = by_key.get(s["activity_key"])
            if r is None:
                continue
            by = f"{s['approved_by']} (manager sheet, uploaded by {name})"
            rating = r.get("result_rating") if r.get("result_rating") in D.RESULT_RATINGS else None
            save_wording(r, s.get("new_activity_text"), by)
            D.append_activity_status(pd.DataFrame([{"activity_key": r["activity_key"], "status": s["suggested_status"],
                                                    "outcome": s.get("what_has_happened") or F.txt(r.get("outcome")),
                                                    "expected_result": F.txt(r.get("expected_result")),
                                                    "result_rating": rating}]), by)
            D.record_suggestion_decision(s["id"], d["_file"], r["activity_key"], "Accepted", s["suggested_status"], by)
            for old in s.get("replaces", []):   # the original search suggestion(s) in earlier runs
                fname, _, oid = str(old).rpartition(":")
                if oid not in done:
                    D.record_suggestion_decision(oid, fname, r["activity_key"], "Accepted", s["suggested_status"], by)
            done_n += 1
        st.session_state["flash"] = f"Saved {done_n} manager-approved updates."
        st.rerun()
    st.write("")

# A manager said "Am I the right person? No" and named someone else. The VP decides; once accepted, the weekly run
# builds an update sheet for the new owner and leaves an email draft in Frank's Outlook to share the file and send.
if moves:
    T.band(f"Owner changes suggested by managers ({len(moves)})",
           "A manager said these activities aren't theirs. Check or type the new owner and accept, or keep the activity "
           "with the manager. After you accept, the next weekly run makes an update sheet for the new owner and puts "
           "an email draft in your Outlook Drafts; share the sheet with them and send it.")
    for m in moves:
        r = by_key.get(m["activity_key"])
        with st.container(border=True):
            st.markdown(f"**{html.escape(str((r or {}).get('activity', m.get('activity', m['activity_key']))))}**  \n"
                        f"{html.escape(labels.get(m.get('strategy'), m.get('strategy') or ''))}"
                        + (f" · {D.fy_label(m['fiscal_year'])}" if m.get("fiscal_year") else ""))
            st.markdown(f"{html.escape(str(m.get('from_manager', 'A manager')))} says this isn't theirs. "
                        f"They named: **{html.escape(str(m.get('named_owner') or 'nobody'))}**")
            if m.get("note"):
                st.caption(f"⚠️ {m['note']}")
            with st.form(f"mv_{m['id']}"):
                o1, o2 = st.columns(2)
                owner = o1.text_input("New owner *", value=m.get("suggested_owner") or "", key=f"mvo_{m['id']}")
                email = o2.text_input("Their email *", value=m.get("suggested_email") or "", key=f"mve_{m['id']}")
                b1, b2, _ = st.columns([1.3, 1.6, 3])
                ok = b1.form_submit_button("Accept new owner", type="primary")
                keep = b2.form_submit_button(f"Keep with {m.get('from_manager', 'the manager')}")
            if (ok or keep) and (name := need_name()):
                if ok and (not owner.strip() or "@" not in email):
                    st.error("Type the new owner's name and email first.")
                elif ok:
                    D.record_suggestion_decision(m["id"], d["_file"], m["activity_key"], SG.OWNER_ACCEPTED,
                                                 f"{owner.strip()} <{email.strip()}>", name)
                    st.session_state["flash"] = f"New owner: {owner.strip()}. The next weekly run makes their sheet."
                    st.rerun()
                else:
                    D.record_suggestion_decision(m["id"], d["_file"], m["activity_key"], SG.OWNER_KEPT,
                                                 m.get("from_manager"), name)
                    st.session_state["flash"] = f"Kept with {m.get('from_manager', 'the manager')}."
                    st.rerun()
    st.write("")

waiting = SG.accepted_owner_changes() if A.is_admin() else []
if waiting:
    st.caption("Accepted owner changes waiting for the next weekly run to make their sheet: " + "; ".join(
        f"{w['activity_key']} → {w['owner']}" for w in waiting))

confs = st.segmented_control("Show", ["high", "medium", "low"], selection_mode="multi", default=["high", "medium", "low"],
                             format_func=lambda c: f"{c.title()} confidence", key="sg_conf")
sug = [s for s in sug if s.get("confidence") in (confs or [])]

CONF_COLOR = {"high": T.GREEN, "medium": T.NAVY, "low": T.GRAY}


def pill(text, color):
    return (f"<span style='display:inline-block;padding:1px 9px;border-radius:10px;font-size:0.75rem;font-weight:700;"
            f"color:white;background:{color};margin-right:6px'>{html.escape(text)}</span>")


def sources_md(srcs) -> str:
    out = []
    for s in srcs:
        title = html.escape(str(s.get("title", "source")))
        date = html.escape(str(s.get("date", "")))
        link = s.get("link") or ""
        out.append(f"<li><a href='{html.escape(link)}' target='_blank'>{title}</a> · {date}</li>" if link
                   else f"<li>{title} · {date}</li>")
    return "<ul style='margin:0.2rem 0 0.4rem 1.1rem;padding:0;font-size:0.85rem'>" + "".join(out) + "</ul>"


# ------------------------------------------------------------------ suggested status updates
T.band(f"Updates to existing activities ({len(sug)})",
       "Accept saves the status and the “What has happened?” text to the activity, under your name. "
       "Edit either one first if you like. Reject hides the suggestion.")
if not sug:
    st.success("Nothing left to review in this run." if not confs or len(confs) == 3 else
               "Nothing left at the confidence levels shown.")

for s in sug:
    r = by_key.get(s["activity_key"])
    with st.container(border=True):
        head = (pill(s.get("confidence", "?").title() + " confidence", CONF_COLOR.get(s.get("confidence"), T.GRAY))
                + pill(D.fy_label(s.get("fiscal_year", "")) if s.get("fiscal_year") else "", T.NAVY))
        st.markdown(head, unsafe_allow_html=True)
        if r is None:
            st.markdown(f"**{html.escape(str(s.get('activity', s['activity_key'])))}**")
            st.warning("This activity is no longer in the dashboard (removed or rebuilt), so this suggestion can't be "
                       "saved. Reject it to clear it.")
            if st.button("Reject", key=f"rj_{s['id']}") and (name := need_name()):
                D.record_suggestion_decision(s["id"], d["_file"], s["activity_key"], "Rejected", None, name)
                st.session_state["flash"] = "Rejected."
                st.rerun()
            continue
        cur = r["activity_status"]
        st.markdown(f"**{html.escape(str(r['activity']))}**  \n"
                    f"{html.escape(labels.get(r['strategy'], r['strategy'] or 'No strategy'))} · {html.escape(F.who(r))}")
        st.markdown(f"Status now: **{F.STATUS_ICON.get(cur, '○')} {cur}** → suggested: "
                    f"**{F.STATUS_ICON.get(s['suggested_status'], '○')} {s['suggested_status']}**")
        if s.get("review_note"):
            st.caption(f"⚠️ {s['review_note']}")
        st.markdown(sources_md(s.get("sources", [])), unsafe_allow_html=True)
        saved = F.txt(r.get("outcome")).strip()
        with st.form(f"sg_{s['id']}"):
            wording = None
            if s.get("new_activity_text"):
                wording = st.text_area("Activity (suggested new wording; edit or put back the old one)",
                                       value=s["new_activity_text"], height=70, key=f"sgw_{s['id']}")
            status = st.radio("How is it going?", D.ACTIVITY_STATUSES, horizontal=True, key=f"sgs_{s['id']}",
                              help=D.STATUS_HELP,
                              index=D.ACTIVITY_STATUSES.index(s["suggested_status"])
                              if s["suggested_status"] in D.ACTIVITY_STATUSES else 1)
            if saved:
                st.caption(f"Already saved for this activity: “{saved[:400]}{'…' if len(saved) > 400 else ''}” "
                           "Accepting replaces it with the text below, so keep anything you want from it.")
            text = st.text_area("What has happened?", value=s.get("what_has_happened", ""), height=140,
                                key=f"sgt_{s['id']}")
            a1, a2, _ = st.columns([1, 1, 4])
            ok = a1.form_submit_button("Accept", type="primary")
            no = a2.form_submit_button("Reject")
        if (ok or no) and (name := need_name()):
            if ok:
                rating = r.get("result_rating") if r.get("result_rating") in D.RESULT_RATINGS else None
                D.append_activity_status(pd.DataFrame([{"activity_key": r["activity_key"], "status": status,
                                                        "outcome": text, "expected_result": F.txt(r.get("expected_result")),
                                                        "result_rating": rating}]), name)
                if wording is not None:
                    save_wording(r, wording, name)
                D.record_suggestion_decision(s["id"], d["_file"], r["activity_key"], "Accepted", status, name)
                st.session_state["flash"] = f"Saved: {status}."
            else:
                D.record_suggestion_decision(s["id"], d["_file"], r["activity_key"], "Rejected", None, name)
                st.session_state["flash"] = "Rejected."
            st.rerun()

# ------------------------------------------------------------------ possible new activities
st.write("")
T.band(f"Possible new activities ({len(new)})",
       "Work the search found that isn't on the dashboard yet. Add it as a new activity, or mark it as not an activity.")
for n in new:
    with st.container(border=True):
        st.markdown(f"**{html.escape(str(n['title']))}**")
        meta = [f"Suggested strategy: {n.get('suggested_strategy') or '—'}"]
        if n.get("amount"):
            meta.append(f"${float(n['amount']):,.0f}")
        if n.get("status_note"):
            meta.append(str(n["status_note"]))
        st.caption(" · ".join(meta))
        st.markdown(sources_md(n.get("sources", [])), unsafe_allow_html=True)
        with st.expander("Add it as a new activity"):
            with st.form(f"sgn_{n['id']}"):
                code = str(n.get("suggested_strategy") or "")[:3]
                strategy = st.selectbox("Strategy *", list(labels), format_func=labels.get,
                                        index=list(labels).index(code) if code in labels else None,
                                        placeholder="Choose a strategy", key=f"sgns_{n['id']}")
                text = st.text_area("What will be done? *", value=str(n["title"]), height=70, key=f"sgnt_{n['id']}")
                e1, e2, e3 = st.columns(3)
                fy = e1.selectbox("School year", sorted({F.current_fy(), *acts["fiscal_year"]}, reverse=True),
                                  format_func=D.fy_label, key=f"sgny_{n['id']}")
                areas = C.AREAS if A.is_admin() else [me["area"]]
                area = e2.selectbox("Area *", areas, key=f"sgna_{n['id']}",
                                    index=areas.index(n["area"]) if n.get("area") in areas else 0)
                division = e3.text_input("Division / department", key=f"sgnd_{n['id']}")
                f1, f2 = st.columns(2)
                funding = f1.selectbox("Paid for by", D.FUNDING_SOURCES, key=f"sgnf_{n['id']}")
                cost = f2.number_input("Cost ($, if any)", min_value=0.0, step=500.0, key=f"sgnc_{n['id']}",
                                       value=float(n["amount"]) if n.get("amount") else None)
                add = st.form_submit_button("Add activity", type="primary")
            if add and (name := need_name()):
                rec = {"fiscal_year": fy, "area": area, "division": division.strip() or None, "strategy": strategy,
                       "activity": text.strip(), "funding_source": funding, "cost": cost,
                       "note": "Found by the weekly update search: " + "; ".join(
                           f"{x.get('title')} ({x.get('date')})" for x in n.get("sources", []))}
                errs = D.validate_manual(rec, set(labels))
                if errs:
                    st.error("Not saved: " + "; ".join(errs).replace("'", ""))
                else:
                    D.add_manual_activities([rec], name)
                    D.record_suggestion_decision(n["id"], d["_file"], None, "Added", None, name)
                    st.session_state["flash"] = f"Added to {strategy}."
                    st.rerun()
        if st.button("Not an activity", key=f"sgnx_{n['id']}") and (name := need_name()):
            D.record_suggestion_decision(n["id"], d["_file"], None, "Not an activity", None, name)
            st.session_state["flash"] = "Marked as not an activity."
            st.rerun()

# ------------------------------------------------------------------ history
dec = D.load_suggestion_decisions()
if not dec.empty:
    with st.expander(f"Decisions so far ({len(dec)})"):
        st.dataframe(dec.rename(columns={"timestamp": "When", "decision": "Decision", "saved_status": "Status saved",
                                         "decided_by": "By", "activity_key": "Activity", "source_file": "Run"})
                     [["When", "Decision", "Status saved", "By", "Activity", "Run"]].iloc[::-1],
                     hide_index=True, width="stretch")
st.caption("Suggestions come from the weekly update search. It records activity-level facts only (no student names "
           "or records) and links each one to its source so you can check it before accepting.")
