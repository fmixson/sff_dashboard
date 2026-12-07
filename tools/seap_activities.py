"""SEAP (Student Equity and Achievement Program) funded programs, 2025-26 (FY26) and 2026-27 (FY27).

Source: SEA_funding.xlsx, sheet "3-Year Funded Programs" (Frank Mixson, 12/7/2026). Only the 2025-26 ("Funded with
Budget cuts") and 2026-27 columns are used. A program becomes one activity per year with a non-zero amount.

MATCH maps a program to an activity already on the dashboard (same work, often an earlier request whose funding source
was "Other funds (source not recorded)"). Those are NOT added again; instead a status note records the SEAP amount.

Run:  python -m tools.seap_activities [--dry-run]
"""
import sys
import pandas as pd

SRC = "SEAP"
ENTERED_BY = "SEAP funding list (Frank Mixson, 12/7/2026)"

# program -> (area, division, department, strategy, activity text)
P = {
 "Get Your Grad Cap: Campaign": ("Academic Affairs", "Academic Affairs", None, "B.6",
    "Run the Get Your Grad Cap campaign encouraging students near completion to apply to graduate."),
 "Math and SEM Partnership": ("Academic Affairs", "Science, Engineering, and Mathematics", "Mathematics", "B.4",
    "Fund the Math and SEM partnership supporting students in math and science gateway courses."),
 "SEM Lab assistants": ("Academic Affairs", "Science, Engineering, and Mathematics", None, "B.4",
    "Fund SEM lab assistants who support students in science and math labs."),
 "Counseling": ("Student Services", "Continuing Education", "Adult Education", "A.5",
    "Provide counseling for adult education (noncredit) students."),
 "Career Services - Counselor Support": ("Student Services", "Counseling Services", "Career Services", "C.5",
    "Fund counselor support in Career Services."),
 "Adjunct Counseling Needs": ("Student Services", "Counseling Services", "Counseling", "B.3",
    "Fund adjunct counselors for appointments, drop-ins and educational plans."),
 "Counseling Operational Funds": ("Student Services", "Counseling Services", "Counseling", "B.3",
    "Cover Counseling division operating costs."),
 "Front Desk Support -General Counseling Department": ("Student Services", "Counseling Services", "Counseling", "B.3",
    "Fund front-desk support for check-in and scheduling in General Counseling."),
 "Professional Development - Counseling Division": ("Student Services", "Counseling Services", "Counseling", "B.7",
    "Fund professional development for the Counseling division."),
 "Book Vouchers for Students": ("Student Services", "Enrollment Services", "Financial Aid", "A.6",
    "Provide book vouchers for students who can't afford books and supplies."),
 "Diversifying Study Abroad": ("Student Services", "Student Equity and Success", None, "C.5",
    "Support a more diverse group of students to study abroad."),
 "LINC Book and Supplies Support": ("Student Services", "Student Equity and Success", "Special Support Programs", "A.6",
    "Provide books and supplies for LINC (foster youth) students."),
 "Falcons Basic Needs, MSW Interns": ("Student Services", "Student Affairs", "Falcon's Nest", "B.5",
    "Fund MSW interns who support students' basic needs through the Falcon's Nest."),
 "Interns-Counseling LCP Support": ("Student Services", "Counseling Services", "Counseling", "B.5",
    "Fund counseling interns who support students in the Learning and Career Pathways."),
 "LCP Success Teams and KPI Improvements": ("Student Services and Academic Affairs", "Student Services and Academic Affairs", None, "B.5",
    "Support LCP Success Teams' work on KPI improvement."),
 "Project HOPE Student Support Service": ("Student Services", "Student Equity and Success", None, "B.5",
    "Provide Project HOPE student support services."),
 "Puente 2nd Cohort Activities": ("Student Services", "Counseling Services", "Puente", "B.5",
    "Run activities for a second Puente cohort."),
 "Puente Program": ("Student Services", "Counseling Services", "Puente", "B.3",
    "Fund the Puente program: counseling, educational plans and support for Puente students."),
 "Language line": ("Student Services", "Student Accessibility and Wellness Services", "SAS", "A.4",
    "Provide Language Line interpretation services for students."),
 "SAS Deaf/Hard of Hearing Tutoring and Mentoring Program": ("Student Services", "Student Accessibility and Wellness Services", "SAS", "B.5",
    "Keep Deaf/Hard of Hearing tutors and mentors who give DHH students direct language support."),
 "Cerritos College Senior Preview Day": ("Student Services", "Enrollment Services", "School Relations", "A.2",
    "Host Senior Preview Day for prospective high school seniors."),
 "Student Ambassador Program": ("Student Services", "Enrollment Services", "School Relations", "A.1",
    "Fund student ambassadors who give campus tours, do outreach, and help students apply and enroll."),
 "HighPoint Campus Experience & Schedule Builder": ("Student Services", "Student Services", None, "B.3",
    "Provide the HighPoint Campus Experience and Schedule Builder so students can plan and register for the right classes."),
 "Hyland Document Scanning": ("Student Services", "Student Services", None, "D.1",
    "Provide Hyland (OnBase) document scanning for student records."),
 "NGWeb Solutions, LLC": ("Student Services", "Student Services", None, "D.6",
    "Maintain NGWeb Solutions web services for student-facing systems."),
 "Ocelot Texting Subscription": ("Student Services", "Student Services", None, "B.5",
    "Text students with reminders and support through the Ocelot texting subscription."),
 "Online Orientation Renewal": ("Student Services", "Counseling Services", "Counseling", "A.5",
    "Renew the online orientation for new students."),
 "Ready Ed App": ("Student Services", "Student Services", None, "B.5",
    "Provide the Ready Education mobile app so students can find services and stay connected."),
 "Short Term Hourly - Transfer Center": ("Student Services", "Counseling Services", "Transfer Center", "C.3",
    "Fund short-term hourly staff in the Transfer Center."),
 "Transfer Center Counseling Support": ("Student Services", "Counseling Services", "Transfer Center", "C.3",
    "Fund Transfer Center counselors so students get transfer advising."),
 "Transfer Programming": ("Student Services", "Counseling Services", "Transfer Center", "C.3",
    "Run Transfer Center workshops, fairs and university visits."),
 "Academic Support Keys (ASK)": ("Academic Affairs", "Academic Success (Library Sciences)", "Success Center", "B.5",
    "Run ASK peer success mentoring with check-ins and referrals."),
 "Discipline Specific Tutoring": ("Academic Affairs", "Academic Success (Library Sciences)", "Success Center", "B.4",
    "Provide discipline-specific tutoring."),
 "Drop-In Math, English, ESL Tutors": ("Academic Affairs", "Academic Success (Library Sciences)", "Success Center", "B.4",
    "Provide drop-in math, English and ESL tutoring."),
 "Embedded Tutoring": ("Academic Affairs", "Academic Success (Library Sciences)", "Success Center", "B.4",
    "Provide embedded tutors in course sections."),
 "Math Learning Center": ("Academic Affairs", "Academic Success (Library Sciences)", "Success Center", "B.4",
    "Run the Math Learning Center."),
 "Umoja Events": ("Student Services", "Counseling Services", "Umoja", "B.5",
    "Run Umoja events that connect students to campus resources and community."),
 "Umoja Request": ("Student Services", "Counseling Services", "Umoja", "B.3",
    "Fund the Umoja program: counseling, educational plans and support for Black students."),
 "Faculty Stipends for LCP Data Coaches and GFRs": ("Student Services and Academic Affairs", "Student Services and Academic Affairs", None, "B.5",
    "Pay LCP Success Team data coaches and general faculty representatives (GFRs)."),
}

# (program, fiscal year) -> existing activity key that is the same work
MATCH = {
 ("Book Vouchers for Students", "FY26"): "fy26_ss_requests.xlsm#38",
 ("Puente Program", "FY26"): "fy26_ss_requests.xlsm#26",
 ("Umoja Request", "FY26"): "fy26_ss_requests.xlsm#25",
 ("Umoja Events", "FY26"): "fy26_ss_requests.xlsm#33",
 ("SAS Deaf/Hard of Hearing Tutoring and Mentoring Program", "FY26"): "fy26_ss_requests.xlsm#7",
 ("Cerritos College Senior Preview Day", "FY26"): "fy26_ss_requests.xlsm#19",
 ("Student Ambassador Program", "FY26"): "fy26_ss_requests.xlsm#8",
 ("Transfer Center Counseling Support", "FY26"): "fy26_ss_requests.xlsm#10",
 ("Transfer Programming", "FY26"): "fy26_ss_requests.xlsm#31",
 ("Career Services - Counselor Support", "FY26"): "fy26_ss_requests.xlsm#16",
 ("Front Desk Support -General Counseling Department", "FY26"): "fy26_ss_requests.xlsm#29",
 ("Professional Development - Counseling Division", "FY26"): "fy26_ss_requests.xlsm#35",
 ("Faculty Stipends for LCP Data Coaches and GFRs", "FY27"): "fy27_all_areas_ranking.xlsx#9",
}


def rows(xlsx: str) -> pd.DataFrame:
    df = pd.read_excel(xlsx, sheet_name="3-Year Funded Programs")
    out = []
    for _, r in df.iterrows():
        for fy, col in (("FY26", "2025-26 Funded with Budget cuts"), ("FY27", "2026-27 Funded")):
            amt = pd.to_numeric(r[col], errors="coerce")
            if str(r["Category"]).strip() == "Tutoring":    # tutoring is not SEAP-funded (F. Mixson, 12/7/2026)
                continue
            if pd.notna(amt) and amt > 0:
                out.append({"program": r["Program"].strip() if isinstance(r["Program"], str) else r["Program"],
                            "category": r["Category"], "fiscal_year": fy, "amount": round(float(amt), 2)})
    return pd.DataFrame(out)


if __name__ == "__main__":
    from sff import data as D
    xlsx, dry = sys.argv[1], "--dry-run" in sys.argv
    r = rows(xlsx)
    missing = sorted(set(r["program"]) - set(P))
    assert not missing, missing
    add, notes = [], []
    for _, x in r.iterrows():
        area, div, dept, strat, text = P[x.program]
        key = MATCH.get((x.program, x.fiscal_year))
        if key:
            notes.append((key, x.program, x.fiscal_year, x.amount))
        else:
            add.append(dict(fiscal_year=x.fiscal_year, area=area, division=div, department=dept, strategy=strat,
                            activity=text, funding_source=SRC, cost=x.amount,
                            note=f"SEAP program: {x.program} ({x.category})"))
    print(f"{len(add)} activities to add; {len(notes)} matched to existing activities")
    if not dry:
        D.add_manual_activities(add, ENTERED_BY)
        st = D.load_activity_status()
        latest = st.sort_values("timestamp").groupby("activity_key").tail(1).set_index("activity_key")
        recs = []
        for key, prog, fy, amt in notes:
            cur = latest.loc[key] if key in latest.index else None
            status = cur["status"] if cur is not None else "Not started"
            prev = cur["outcome"] if cur is not None and isinstance(cur["outcome"], str) and cur["outcome"].strip() else ""
            note = f"Funded by SEAP in {'2025-26' if fy == 'FY26' else '2026-27'}: ${amt:,.0f} ({prog})."
            recs.append({"activity_key": key, "status": status, "outcome": (prev + " " + note).strip(),
                         "expected_result": cur["expected_result"] if cur is not None else None,
                         "result_rating": cur["result_rating"] if cur is not None else None})
        D.append_activity_status(pd.DataFrame(recs), ENTERED_BY)
        print("saved")
