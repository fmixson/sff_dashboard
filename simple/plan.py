"""Page 2: the SFF strategies and the funded activities under each, as a plain list."""
import pandas as pd
import streamlit as st

from sff import config as C, data as D
from simple import forms as F, theme as T
from views import common

MUTED = T.GRAY
LEVER_PLAIN = {
    "A": "Helping more students enroll and get off to a strong start",
    "B": "Helping students stay on track and finish",
    "C": "Connecting students to good jobs and four-year universities",
    "D": "Keeping the college strong so it can serve students",
}
FY_LABEL = {"FY26": "2025-26", "FY27": "2026-27", "FY28": "2027-28"}
STATUS_ICON = F.STATUS_ICON

T.banner("What we're doing about it", "Cerritos College · Students First Framework levers, strategies and activities")
st.markdown("The Students First Framework has **4 big goals (levers)** and **25 strategies**. Each year the college "
            "funds **activities** that carry out the strategies. Open a strategy to see its activities or **update** "
            "how one is going. To add an activity, use **Update activities** in the menu.")

strat = D.strategies(common.matrix())
labels = {r.code: f"{r.code} – {r.element}" for r in strat.itertuples()}
acts = D.with_activity_status(D.all_activities(common.requests()), D.load_activity_status())
CURRENT_FY = F.current_fy()
years = sorted(set(acts["fiscal_year"]) | {CURRENT_FY}, reverse=True)
FY_LABEL.update({y: D.fy_label(y) for y in years})

f1, f2, f4 = st.columns([1.2, 2.6, 1.2])
fy = f1.radio("School year", years, format_func=lambda y: FY_LABEL.get(y, y), horizontal=True,
              index=years.index(CURRENT_FY), key="fy")
rolled_next = D.rolled_over_keys(D.next_fiscal_year(fy))
q = f2.text_input("Search activities", placeholder="e.g., tutoring, dual enrollment, nursing")
name = f4.text_input("Your name", key="who", placeholder="Needed to save changes",
                     help="Every change is saved with your name and the time; earlier entries are kept.")


_txt, money, who = F.txt, F.money, F.who


# ------------------------------------------------------------------ pop-up forms (shared with "Update activities")
@st.dialog("Update activity", width="large")
def update_dialog(r: dict):
    st.markdown(f"**{r['activity']}**")
    st.caption(f"{labels.get(r['strategy'], 'Not tied to a strategy yet')}  \n{who(r)} · {money(r)}")
    F.edit_form(r, labels)   # continuing to next year is on "Update activities" (removed here 12/3 at F. Mixson's request)


if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon="✅")

a = acts[acts["fiscal_year"] == fy].copy()
_scope = ""   # area/division filters removed 11/10 at F. Mixson's request (they live on "Update activities")
if q.strip():
    hay = (a["activity"].fillna("") + " " + a["request"].fillna("") + " " + a["division"].fillna("") + " "
           + a["department"].fillna("").astype(str))
    a = a[hay.str.contains(q.strip(), case=False, regex=False)]

n_with = a.loc[a["strategy"].isin(strat["code"]), "strategy"].nunique()
if q.strip():
    st.markdown(f"**{len(a):,} {FY_LABEL.get(fy, fy)} activities** match “{q.strip()}” "
                f"(${a['cost'].sum():,.0f}), under **{n_with} strategies**. Clear the search box to see everything.")
else:
    st.markdown(f"In **{FY_LABEL.get(fy, fy)}**{(' for **' + _scope + '**') if _scope else ''} there are **{len(a):,} activities** "
                f"(**${a['cost'].sum() / 1e6:,.1f} million**) across **{n_with} of {len(strat)} strategies**: "
                f"**{int((a['activity_status'] == 'Completed').sum()):,} completed**, "
                f"**{int((a['activity_status'] == 'Ongoing').sum()):,} ongoing** and "
                f"**{int((a['activity_status'] == 'In progress').sum()):,} in progress**.")


def activity_row(r, key):
    c1, c2 = st.columns([9, 1.3], vertical_alignment="center")
    extra = []
    if _txt(r.get("expected_result")).strip():
        extra.append(f"Expected: {_txt(r['expected_result'])}")
    if r.get("result_rating") in D.RESULT_RATINGS:
        extra.append(f"Result: {r['result_rating']}")
    if _txt(r.get("rolled_from")).strip():
        added = f" · continued from {D.fy_label('FY%02d' % (int(fy[2:]) - 1))}"
    elif r.get("activity_type") == D.TYPE_MANUAL:
        added = " · added directly"
    else:
        added = ""
    if r["activity_key"] in rolled_next:
        added += f" · continues in {D.fy_label(D.next_fiscal_year(fy))}"
    c1.markdown(f"{r['activity']}  \n<span style='color:{MUTED};font-size:14px'>{who(r)} · {money(r)}{added} · "
                f"<b>{STATUS_ICON.get(r['activity_status'], '○')} {r['activity_status']}</b></span>"
                + (f"  \n<span style='color:{MUTED};font-size:13px'>{' · '.join(extra)}</span>" if extra else ""),
                unsafe_allow_html=True)
    if c2.button("Update", key=key, width="stretch"):
        update_dialog(r.to_dict())


# ------------------------------------------------------------------ lever KPI cards (one value per student group)
KPI_PLAIN = {
    "A-K1": "Made an education plan in their first year", "A-K2": "Took a full load (15+ units) in their first fall",
    "A-K3": "Took 30+ units in their first year", "B-K1": "Passed all of their first five classes",
    "B-K2": "Earned 15+ units in their first year", "B-K3": "CTE students who earned CTE units in their first year",
    "B-K4": "Earned 30+ units by the end of their second year", "B-K5": "Earned 45+ units by the end of their third year",
    "B-K6": "Passed college-level math and English in their first year", "B-K7": "Came back in spring after their first fall",
    "B-K8": "Came back for a second fall", "B-K9": "Still enrolled in their second spring",
    "B-K10": "Graduated within two years", "C-K1": "CTE students satisfied and employed / earning more",
    "C-K2": "Enrolled at a four-year university within two years of completing",
    "D-K1": "College reserves and revenues", "D-K2": "Pay compared with similar colleges",
    "D-K3": "Salaries as a share of the overall budget",
}
NO_DATA = {"C": "Not loaded yet. These come from the CTE outcomes survey and transfer data.",
           "D": "Not loaded yet. These come from Fiscal Services and Human Resources."}


def load_transfers() -> dict | None:
    """NSC transfer figures copied from the Cohort KPI Dashboard (python -m tools.import_transfers)."""
    import json
    f = C.SOURCE_DIR / "nsc_transfers.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    except (OSError, ValueError):
        return None



def transfer_cards() -> bool:
    """Lever C: transfer to four-year colleges for the groups this dashboard tracks (same figures as the Cohort KPI
    Dashboard). Returns False when no transfer file is loaded."""
    t = load_transfers()
    if not t:
        return False
    by = {r["cohort"]: r for r in t.get("cohorts", [])}
    rows_for = lambda y: by.get(f"Fall {y[:4]}")
    asof = t.get("search_term_inferred", "")

    def card(label, get):
        body = ""
        for y in cohorts:
            r = rows_for(y)
            k = get(r) if r else None
            if k is None or not r.get("students"):
                body += (f"<div style='display:flex;justify-content:space-between;padding:4px 0;color:{T.GRAY};"
                         f"font-style:italic'><span>Started Fall {y[:4]}</span><span>not yet</span></div>")
            else:
                body += (f"<div style='display:flex;justify-content:space-between;align-items:baseline;padding:4px 0;"
                         f"border-bottom:1px solid #F0F0F0'><span style='font-size:0.95rem'>Started Fall {y[:4]}"
                         f"<br><span style='font-size:0.78rem;color:{T.GRAY}'>{k:,} of {r['students']:,}</span></span>"
                         f"<span style='font-size:1.9rem;font-weight:800;color:{T.NAVY}'>{k / r['students']:.1%}</span></div>")
        return T.kpi_card(label, body, accent=T.NAVY)

    # Only the "transferred so far" card (F. Mixson, 12/3/2026); the within-2-years and destination cards were removed.
    cte = load_cteos()
    cols = st.columns(4) if cte else st.columns(3)
    cols[0].markdown(card("Transferred to a four-year college so far", lambda r: r.get("transferred")),
                     unsafe_allow_html=True)
    if cte:
        for col, html_ in zip(cols[1:], cteos_cards(cte)):
            col.markdown(html_, unsafe_allow_html=True)
    st.write("")
    st.caption(f"Transfer: first-time students who have enrolled at a four-year college (any state, public or private) "
               f"since their first fall, from the National Student Clearinghouse, data through {asof}. Same figures as "
               "the Cohort KPI Dashboard. “Not yet” means the NSC files have no data for that group yet; figures "
               "behind fewer than 10 students are withheld. The SFF transfer KPI (C-K2) counts enrollment within two "
               "years of completing; this card counts transfer from the first fall.")
    if cte:
        st.caption(f"Careers (C-K1): {cte['source'].split(' (')[0]}, {cte['survey_year']} Cerritos College report. "
                   f"Former CTE students who earned a certificate (6+ units), a vocational degree or 9+ CTE units in "
                   f"2022-23 and did not return in 2023-24; {cte['respondents']:,} of {cte['students_surveyed']:,} "
                   f"answered ({cte['response_rate']:.1%}). \"In their field\" means the job is close or very close to "
                   f"what they studied, among those employed. Living wage for Los Angeles County: Self-Sufficiency "
                   f"Standard for California 2024. Survey answers, not wage records; it is not tracked by starting "
                   f"group like the cards around it.")
    return True


def load_cteos() -> dict | None:
    """Aggregate figures from the latest CTE Employment Outcomes Survey college report (data/source/cteos_2025.json)."""
    import json
    f = C.SOURCE_DIR / "cteos_2025.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    except (OSError, ValueError):
        return None


def cteos_cards(c: dict) -> list[str]:
    """Lever C career outcomes (C-K1) from the CTE Employment Outcomes Survey: three cards (F. Mixson, 12/3/2026)."""
    yr = c["survey_year"]

    def body(big, sub, details):
        rows = "".join(f"<div style='display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid "
                       f"#F0F0F0;font-size:0.88rem'><span>{k}</span><span style='font-weight:700;color:{T.INK}'>{v}"
                       f"</span></div>" for k, v in details)
        return (f"<div style='font-size:2.4rem;font-weight:800;color:{T.NAVY};line-height:1.1'>{big}</div>"
                f"<div style='font-size:0.8rem;color:{T.GRAY};margin-bottom:8px'>{sub}</div>{rows}")

    in_field = c["job_in_field_very_close"] + c["job_in_field_close"]
    resp = f"former CTE students · {yr} survey"
    return [
        T.kpi_card("Former CTE students working for pay",
                   body(f"{c['working_for_pay']:.0%}", resp,
                        [("Unpaid work", f"{c['unpaid_employment']:.1%}"), ("Not working", f"{c['unemployed']:.1%}")]),
                   accent=T.NAVY),
        T.kpi_card("Working in their field of study",
                   body(f"{in_field:.0%}", f"of those working · {yr} survey",
                        [("Very close to their field", f"{c['job_in_field_very_close']:.1%}"),
                         ("Close", f"{c['job_in_field_close']:.1%}"),
                         ("Not close", f"{c['job_in_field_not_close']:.1%}")]),
                   accent=T.NAVY),
        T.kpi_card("Median hourly wage",
                   body(f"${c['median_hourly_wage']:.2f}", resp,
                        [("LA County living wage", f"${c['county_living_wage']:.2f}"),
                         ("Average (mean) wage", f"${c['mean_hourly_wage']:.2f}"),
                         ("Earning $30+ an hour", f"{c['wage_bands']['$30-$49.99/hr'] + c['wage_bands']['$50+/hr']:.1%}")]),
                   accent=T.GREEN if c["median_hourly_wage"] >= c["county_living_wage"] else T.RED),
    ]
kres, _ = common.kpi_results()
kall = kres[kres["group"] == "All students"]
cohorts = sorted(kres.loc[kres["kpi_code"] == "CMP-TD", "year"].unique()) or sorted(kall["year"].unique())
kmeta = D.kpis(common.matrix())
GOOD, BAD = T.GREEN, T.RED


def kpi_card(code, label):
    vals = {}
    for y in cohorts:
        d = kall[(kall["kpi_code"] == code) & (kall["year"] == y)]
        vals[y] = None if d.empty else float(d["value"].iloc[0])
    have = [y for y in cohorts if vals[y] is not None]
    pts = (vals[have[-1]] - vals[have[-2]]) * 100 if len(have) >= 2 else None
    rows = ""
    for y in cohorts:
        v = vals[y]
        if v is None:
            rows += (f"<div style='display:flex;justify-content:space-between;align-items:baseline;padding:4px 0;"
                     f"color:{T.GRAY};font-style:italic'><span>Started Fall {y[:4]}</span><span>not yet</span></div>")
        else:
            col = T.trend_color(pts) if have and y == have[-1] else T.NAVY
            rows += (f"<div style='display:flex;justify-content:space-between;align-items:baseline;padding:4px 0;"
                     f"border-bottom:1px solid #F0F0F0'><span style='font-size:0.95rem'>Started Fall {y[:4]}</span>"
                     f"<span style='font-size:1.9rem;font-weight:800;color:{col}'>{v:.0%}</span></div>")
    pill = T.trend_pill(pts, "the group before") if pts is not None else ""
    return T.kpi_card(label, rows + (f"<div style='margin-top:10px'>{pill}</div>" if pill else ""),
                      accent=T.trend_color(pts), muted=not have)


def lever_kpis(lever):
    codes = [c for c in kmeta.loc[kmeta["lever"] == lever, "code"]]
    if not codes:
        return
    T.band("How students are doing on this lever")
    if lever == "C" and kall[kall["kpi_code"].isin(codes)].empty and transfer_cards():
        st.write("")
        return
    if lever in NO_DATA and kall[kall["kpi_code"].isin(codes)].empty:
        st.caption(" · ".join(KPI_PLAIN.get(c, c) for c in codes) + ". " + NO_DATA[lever])
        return
    for i in range(0, len(codes), 3):
        cols = st.columns(3)
        for col, c in zip(cols, codes[i:i + 3]):
            col.markdown(kpi_card(c, KPI_PLAIN.get(c, c)), unsafe_allow_html=True)
        st.write("")
    st.caption("Each card shows the share of each starting group who reached the milestone. “Not yet” means that "
               "group hasn't had enough time.")
    st.write("")


def strategy_list(ls, la):
    for s in ls.itertuples():
        sa = la[la["strategy"] == s.code].sort_values("cost", ascending=False)
        count = f"{len(sa)} {'activity' if len(sa) == 1 else 'activities'} · ${sa['cost'].sum():,.0f}" if len(sa) \
            else "no activities yet this year"
        with st.expander(f"**{s.code}** {s.element} — {count}", expanded=(bool(q.strip()) and not sa.empty)
                         or st.session_state.get("open") == s.code):
            st.caption(f"Led by: {s.lead or 'to be assigned'}")
            if sa.empty:
                st.markdown("No activities yet for this strategy this year.")
            for i, (_, r) in enumerate(sa.iterrows()):
                activity_row(r, f"u_{r['activity_key']}_{i}")


# ------------------------------------------------------------------ one tab per lever
other = a[~a["strategy"].isin(strat["code"])]
tab_names = [f"{lv}. {nm}" for lv, nm in C.LEVERS.items()]   # fixed labels keep the open tab after a save
if not other.empty:
    tab_names.append("Not tied to a strategy")
tabs = st.tabs(tab_names)
for tab, (lever, lever_name) in zip(tabs, C.LEVERS.items()):
    with tab:
        ls = strat[strat["lever"] == lever]
        la = a[a["strategy"].str[0] == lever]
        T.banner(f"{lever}. {lever_name}", LEVER_PLAIN[lever])
        n_s = la.loc[la["strategy"].isin(ls["code"]), "strategy"].nunique()
        done = int((la["activity_status"] == "Completed").sum())
        prog = int((la["activity_status"] == "In progress").sum())
        ongo = int((la["activity_status"] == "Ongoing").sum())
        t1, t2, t3, t4, t5 = st.columns(5)
        t1.markdown(T.tile("Strategies with activities", f"{n_s} of {len(ls)}",
                           f"{FY_LABEL.get(fy, fy)}{(' · ' + _scope) if _scope else ''}",
                           T.NAVY if n_s == len(ls) else T.RED if n_s == 0 else T.NAVY), unsafe_allow_html=True)
        t2.markdown(T.tile("Activities", f"{len(la):,}", "funded or added directly"), unsafe_allow_html=True)
        _f = la['cost'].sum()
        t3.markdown(T.tile("Funding", f"${_f / 1e6:,.2f}M" if _f >= 1e6 else f"${_f:,.0f}",
                           f"${_f:,.0f} where an amount is recorded"),
                    unsafe_allow_html=True)
        t4.markdown(T.tile("Completed or ongoing", f"{done + ongo:,}", f"{done:,} completed · {ongo:,} ongoing",
                           T.GREEN if la.shape[0] and done + ongo == len(la) else T.NAVY,
                           "In place: Completed (one-time work that is finished) plus Ongoing "
                           "(fully in place and running this year)."), unsafe_allow_html=True)
        t5.markdown(T.tile("In progress", f"{prog:,}", f"{len(la) - done - ongo - prog:,} not started or other",
                           T.NAVY, "Activities marked In progress. The rest are Not started, Not funded or Cancelled."),
                    unsafe_allow_html=True)
        st.write("")
        if not q.strip():
            lever_kpis(lever)
        T.band("Strategies and activities", "Open a strategy to see its activities or update one.")
        strategy_list(ls, la)
if not other.empty:
    with tabs[-1]:
        T.banner("Not tied to a strategy", "Funded work that isn't assigned to an SFF strategy")
        for i, (_, r) in enumerate(other.iterrows()):
            activity_row(r, f"o_{r['activity_key']}_{i}")

st.divider()
st.caption("Activities are funded resource requests plus work added directly by areas. Status: ○ not started · "
           "◐ in progress (started, not fully in place) · ↻ ongoing (fully in place and running this year) · "
           "● completed (one-time work finished). Every update is saved with the person's name and the time.")
