"""2025-26 activities found in Board of Trustees agendas (BoardDocs, July 2025 - June 2026) and approved for the
dashboard by F. Mixson on 12/3/2026 ("biggest gaps" plus grouped program activities).

They are saved as activities added directly (manual_activities), so they survive database rebuilds and can be edited
on "Update activities". Each note names the board meeting(s) and agenda item(s). Running this again adds nothing new:
an activity already present for 2025-26 with the same wording is skipped.

    python -m tools.board_fy26_activities
"""
from sff import data as D

BY = "BoardDocs review (approved by F. Mixson 12/3/2026)"
GRANT, BUDGET, OTHER = "Grant / categorical", "Existing budget", "Other"


def A(strategy, area, division, activity, cost, funding, note, secondary=None):
    return {"fiscal_year": "FY26", "area": area, "division": division, "strategy": strategy, "secondary": secondary,
            "activity": activity, "cost": cost, "funding_source": funding, "note": note}


AA, SS, BS = "Academic Affairs", "Student Services", "Business Services"
ACTIVITIES = [
    # ---------------------------------------------------------------- biggest gaps
    A("A.6", AA, "Academic Affairs",
      "Pay faculty to develop open educational resources (OER) that expand zero-textbook-cost (ZTC) pathways (Phase II).",
      531250, GRANT, "Board 2/18/2026 item 3.08 ($371,250) and 5/20/2026 item 4.09 ($160,000); OER/ZTC grant. "
      "Board tags A.1, A.4, A.6, B.2, B.4.", "B.2"),
    A("A.6", AA, "Academic Affairs",
      "Pay faculty stipends to build the Zero Textbook Cost (ZTC) degree program.",
      18000, GRANT, "Board 8/20/2025 item 3.02; ZTC Planning and Implementation Grant. Board tag B.2.", "B.2"),
    A("B.5", AA, "Academic Affairs",
      "Pay LCP Success Team data coaches and general faculty representatives to monitor and support students in "
      "each Learning and Career Pathway.",
      213632, GRANT, "Board 7/16/2025 items 3.02 and 3.03 (NTE $106,816 each); Guided Pathways funds. "
      "Board tags Levers A, B, C."),
    A("D.4", SS, "Student Affairs",
      "Run the Homeless and Housing Insecurity Pilot (HHIP) with Jovenes, Inc. to house students facing homelessness.",
      2304199, GRANT, "Board 7/16/2025 item 4.16: Amendment No. 1 adds $2,304,199, total NTE $5,663,999."),
    A("D.4", BS, "Fiscal Services",
      "Finance construction of the Cerritos College student housing project through the statewide lease revenue bond "
      "program.",
      None, OTHER, "Board 2/18/2026 item 7.07 (Resolution 26-0218C): $67,995,000 lease revenue bond for construction. "
      "Amount left out of activity funding totals because it is capital financing."),
    A("C.1", AA, "Academic Affairs",
      "Use 2025-26 Strong Workforce Program regional funds to strengthen CTE programs and career pathways.",
      683287, GRANT, "Board 12/10/2025 item 4.03; regional allocation expiring 6/30/2026. Board tags C.1, C.4, C.6.",
      "C.6"),
    A("B.5", AA, "Health Occupation",
      "Use the Chancellor's Office Nursing Programs Enrollment and Retention Grant to enroll and keep more nursing "
      "students.",
      148267, GRANT, "Board 11/5/2025 item 2.03; fiscal years 2025-2027. Board tags B.1, B.2, B.3, B.5."),
    A("C.1", AA, "Health Occupation",
      "Use the Song Brown grant to support the Associate Degree Nursing (RN) program.",
      90000, GRANT, "Board 7/16/2025 item 3.01; HCAI, July 2025 - August 2027. Board tag C.1."),
    A("B.5", SS, "Student Equity and Success",
      "Launch the new federal TRIO Student Support Services program for first-generation, low-income students and "
      "students with disabilities.",
      None, GRANT, "Board 11/5/2025 item 4.07 (new TRIO Manager classification after the grant award) and 1/21/2026 "
      "item 7.06 (revised); manager hired 9/2/2026. Grant amount not in the agenda."),
    A("B.4", AA, "Academic Affairs",
      "Pay faculty who make documented course improvements based on the Instructor Insights course-success data.",
      20000, OTHER, "Board 4/15/2026 item 4.02; Academic Affairs general fund, one-time augmentation from the "
      "2025-26 resource allocation process. Board tags D.2, B.4, B.7.", "B.7"),
    A("D.4", SS, "Student Equity and Success",
      "Provide students free transit through the LA Metro Fareless System Initiative (student transit pass).",
      None, BUDGET, "Board 7/16/2025 item 4.07: Amendment No. 3, $7 per student for 2025-26 from Basic Needs and ASCC."),
    A("D.4", SS, "Student Equity and Success",
      "Offer Fresh Success (CalFresh Employment and Training) services so low-income students gain job skills.",
      None, GRANT, "Board 7/16/2025 item 4.18: FCCC sub-grantee agreement; reimbursed $0.45 per allowable dollar."),
    A("B.7", AA, "Academic Affairs",
      "Run the Pedagogy of Real Talk (PRT) Faculty Institute.",
      42000, GRANT, "Board 9/3/2025 item 3.01; Title V MADE grant. Board tag D.2.", "D.2"),
    # ---------------------------------------------------------------- grouped program activities
    A("B.4", AA, "Science, Engineering, and Mathematics",
      "Run math bootcamps and build math Canvas shells and prep courses so students succeed in transfer-level math "
      "(AB 1705).",
      47500, GRANT, "Board 8/20/2025 item 3.01 ($500), 11/5/2025 item 2.12 ($20,600: $15,600 AB 1705 + $5,000 MESA), "
      "12/10/2025 item 4.02 ($26,400). The 6/3/2026 item 3.04 ($28,000, Summer/Fall 2026) belongs with the 2026-27 "
      "bootcamp activity."),
    A("B.4", AA, "Liberal Arts",
      "Support students in transfer-level English and statistics (AB 1705): Grammarly pilot, composition workshops, "
      "supplemental resources, a 9-week English best-practices guide, an adjunct academy, statistics tutoring "
      "training and course coaching.",
      74100, GRANT, "Board 7/16/2025 items 3.04 ($4,500) and 3.05 ($5,000); 1/21/2026 items 3.02 ($12,500 SEM course "
      "coaching) and 3.05 ($20,000); 2/18/2026 items 3.01 ($9,000 statistics tutoring) and 3.06 ($7,800); 5/20/2026 "
      "items 4.02 ($7,500) and 4.04 ($7,800). Mostly AB 1705 allocation. The best-practices guide was approved on "
      "both 2/18 and 5/20; check that this was not one project approved twice.", "B.7"),
    A("C.6", AA, "Educational Partnerships and Programs",
      "Grow the Teacher TRAC education pathway: mentor program, SERVE coordinator, faculty inquiry groups, K-12 "
      "collaboration and special education course development.",
      29550, GRANT, "Board 11/5/2025 items 2.06, 2.08, 2.09; 3/4/2026 items 3.02, 3.03; 4/15/2026 items 4.05, 4.06, "
      "4.07; 6/3/2026 item 3.03. SEED grant and EPP general fund.", "B.1"),
    A("A.3", AA, "Educational Partnerships and Programs",
      "Fund an Early College Program liaison to coordinate early college with partner high schools.",
      15000, BUDGET, "Board 11/5/2025 item 2.10 ($7,500) and 5/20/2026 item 4.07 ($7,500); EPP budget."),
    A("B.4", AA, "Academic Success (Library Sciences)",
      "Train part-time faculty to work with embedded tutors in their classes.",
      800, BUDGET, "Board 2/18/2026 item 3.03 (January 2026 training); Success Center general fund."),
    A("B.5", AA, "Educational Partnerships and Programs",
      "Support Learning Communities with a faculty inquiry group and stipends for faculty teaching in them.",
      4000, BUDGET, "Board 11/5/2025 item 2.05 ($1,600) and 3/4/2026 item 3.04 ($2,400); EPP budget."),
    A("B.3", AA, "Academic Affairs",
      "Pay faculty to submit courses for Common Course Numbering (CCN) Phase II.",
      4375, GRANT, "Board 1/21/2026 item 3.04 ($4,000) and 3/4/2026 item 3.01 ($375); CCN allocation. "
      "Board tags Levers A-D."),
    A("D.2", AA, "Academic Affairs",
      "Pay faculty who complete Peer Online Course Review (POCR) so online courses meet quality standards.",
      36553, BUDGET, "Board 7/16/2025 item 3.07 ($36,553.20); Liberal Arts, SEM and Business Education division "
      "budgets.", "B.5"),
    A("B.5", AA, "Humanities and Social Sciences",
      "Provide tutoring and mentoring through the Arete Program.",
      6600, BUDGET, "Board 11/5/2025 item 2.01; HSS division budget. Board tags B.2, B.3, B.5."),
    A("C.6", AA, "Technology",
      "Run the Battery Workforce Challenge with faculty and student stipends.",
      13050, GRANT, "Board 2/18/2026 item 3.02 ($1,800 faculty) and 5/20/2026 item 4.05 ($11,250 students); Battery "
      "Workforce Challenge grant. Board tags B.4; C.3, C.5, C.6.", "C.3"),
    A("C.4", AA, "Academic Affairs",
      "Carry out the CSU Dominguez Hills sub-award partnership.",
      15000, GRANT, "Board 2/18/2026 items 3.04 and 3.05 and 5/20/2026 item 4.06 (PI stipends, $7,500 each); "
      "CSUDH Foundation grant. Board tags C.2, C.4, C.5.", "C.5"),
    A("C.1", AA, "Health Occupation",
      "Partner with PIH Health, which provides a full-time nursing instructor to help meet the need for registered "
      "nurses.",
      None, "No additional cost", "Board 4/15/2026 item 5.05 (MOU)."),
    A("C.1", AA, "Academic Affairs",
      "Contract a Career Pathways Specialist (CRM Consulting) for the Strong Workforce regional project.",
      134866, GRANT, "Board 7/16/2025 item 4.12: Amendment No. 2, NTE $134,866; Strong Workforce regional funds. "
      "A new $136,500 contract was approved 6/3/2026 (item 4.15)."),
]


def run() -> int:
    have = set(D.load_manual_activities()["activity"].str.strip().str.lower())
    new = [r for r in ACTIVITIES if r["activity"].strip().lower() not in have]
    if new:
        D.add_manual_activities(new, BY)
    return len(new)


if __name__ == "__main__":
    n = run()
    print(f"Added {n} board-documented 2025-26 activities ({len(ACTIVITIES) - n} were already there).")
