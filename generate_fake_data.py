#!/usr/bin/env python3
"""
Generate ~300 realistic, interlinked fake documents for Vantora Logistics and optionally upload them to the API.

Strategy (why these look real, unlike plain templates):
  1. FACTS are generated first (who, when, which vendor, what was decided) so everything stays consistent:
     people only write while employed, vendors only appear while under contract, leavers get handover notes.
  2. Each fact is RENDERED in a real office format: email threads with Re:/quoted replies and signatures,
     meeting minutes (present/apologies/agenda/action table/AOB), SLA reports with weekly tables,
     numbered contract clauses, policies with version history, incident reports with timelines,
     customer complaints, weekly updates, plus ~10% office "noise" (holiday notices, fire drill, parking...).
  3. Every person has a VOICE (greeting, sign-off, length, a few habitual typos), so authors are distinguishable.
  4. OPTIONAL --llm: an LLM rewrites each body in natural prose from the same facts (numbers, names, dates and
     Decision/Reason/Milestone lines are checked and the original is kept if anything changed). Needs your own key in .env.

The 8 story documents (BlueHarbor -> Kestrel, emergency purchase policy, Korangi lease, Sara Malik's farewell...)
are always included, so the UI's suggested questions have real answers. Everything is invented.

Usage:
  python generate_fake_data.py                        # write files to sample_docs/vantora/
  python generate_fake_data.py --upload               # also upload to http://localhost:8000
  python generate_fake_data.py --upload --llm         # + LLM-polished prose (free-tier key, ~2-5 min)
  python generate_fake_data.py --llm --llm-count 60   # polish only 60 docs
"""
import argparse, hashlib, json, os, random, re, sys, time
from datetime import date, timedelta
from pathlib import Path

COMPANY = "Vantora Logistics"
DOMAIN = "vantora.example"
# name: (role, department, joined, left)
PEOPLE = {
    "Sara Malik": ("Head of Procurement", "Procurement", date(2021, 1, 4), date(2025, 10, 31)),
    "Ayaan Raza": ("Procurement Analyst", "Procurement", date(2026, 1, 12), None),
    "Hina Qureshi": ("Operations Director", "Operations", date(2019, 6, 1), None),
    "Usman Tariq": ("Operations Manager", "Operations", date(2020, 3, 1), date(2024, 12, 20)),
    "Kamran Shah": ("Fleet Supervisor", "Operations", date(2020, 8, 1), date(2025, 2, 28)),
    "Bilal Ahmed": ("Finance Lead", "Finance", date(2019, 9, 1), None),
    "Mehwish Ali": ("Finance Analyst", "Finance", date(2021, 5, 1), date(2025, 4, 30)),
    "Omar Siddiqui": ("IT Manager", "IT", date(2019, 7, 1), None),
    "Danish Khan": ("Systems Engineer", "IT", date(2021, 2, 1), date(2025, 8, 15)),
    "Nadia Hussain": ("HR Manager", "HR", date(2020, 1, 1), None),
    "Farah Iqbal": ("HR Partner", "HR", date(2021, 9, 1), date(2024, 7, 31)),
}
DEPT_HEAD = {"Procurement": "Hina Qureshi", "Operations": "Hina Qureshi", "Finance": "Bilal Ahmed",
             "IT": "Omar Siddiqui", "HR": "Nadia Hussain"}
DEPTS = list(DEPT_HEAD)
DEPT_CODE = {"Procurement": "PRO", "Operations": "OPS", "Finance": "FIN", "IT": "ITS", "HR": "HRM"}
# voice: (greeting, sign-off, style, sloppy)   style: terse | warm | formal | casual
VOICE = {
    "Sara Malik": ("Dear all,", "Kind regards,", "formal", False),
    "Ayaan Raza": ("Hi all,", "Best,", "casual", False),
    "Hina Qureshi": ("All,", "Thanks,", "terse", False),
    "Usman Tariq": ("Team,", "Regards,", "terse", True),
    "Kamran Shah": ("Salam all,", "Thanks,", "casual", True),
    "Bilal Ahmed": ("Hi team,", "Regards,", "formal", False),
    "Mehwish Ali": ("Hi all,", "Many thanks,", "warm", False),
    "Omar Siddiqui": ("Hi all,", "Cheers,", "casual", True),
    "Danish Khan": ("Hi,", "Thanks,", "terse", False),
    "Nadia Hussain": ("Dear colleagues,", "Warm regards,", "warm", False),
    "Farah Iqbal": ("Hello everyone,", "Thank you,", "warm", False),
}
TYPOS = [("received", "recieved"), ("definitely", "definately"), ("separate", "seperate"), ("tomorrow", "tommorow"),
         ("until", "untill"), ("necessary", "neccessary"), ("the following", "the folowing"), ("immediately", "immediatly")]
rnd = random.Random()


# ---------------------------------------------------------------- helpers
def fmt(d): return d.strftime("%d %B %Y").lstrip("0")
def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]
def weekday(d):
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d
def rdate(a, b): return weekday(a + timedelta(days=rnd.randint(0, (b - a).days)))
def active(d): return [n for n, (_, _, j, l) in PEOPLE.items() if j <= d and (l is None or d <= l)]
def email_of(n): return f"{n.lower().replace(' ', '.')}@{DOMAIN}"
def stamp(d): return f"{d.strftime('%A')} {fmt(d)} {rnd.randint(8, 17):02d}:{rnd.choice([0, 7, 12, 18, 25, 31, 44, 52]):02d}"


def author_for(dept, d):
    c = [n for n in active(d) if PEOPLE[n][1] == dept]
    return rnd.choice(c) if c else (DEPT_HEAD[dept] if PEOPLE[DEPT_HEAD[dept]][3] is None else "Hina Qureshi")


def sloppy(who, text):
    if not VOICE.get(who, ("", "", "", False))[3]:
        return text
    for a, b in rnd.sample(TYPOS, 2):
        if rnd.random() < 0.6:
            text = text.replace(a, b, 1)
    return text


def hdr(typ, title, author, d, dept, ref=True):
    r = f"Ref: VL-{DEPT_CODE[dept]}-{d.year}-{rnd.randint(100, 989):04d}\n" if ref else ""
    return (f"{title}\nType: {typ}\nFrom: {author}, {PEOPLE[author][0]}\nDate: {fmt(d)}\nDepartment: {dept}\n{r}"
            "\n")


def signature(n):
    role, dept, _, _ = PEOPLE[n]
    return f"{n}\n{role}, {COMPANY}\nExt. {rnd.randint(200, 299)} | {email_of(n)}"


FOOTER = ("\n\nThis message and any attachments are confidential and intended only for the addressee. If you have received it in error, "
          "please notify the sender and delete it.")


def mail(title, who, d, dept, to, body, cc=(), subject=None, quoted=None, footer=None, typ="email", greet=True, qsubject=None):
    g, s, style, _ = VOICE[who]
    top = hdr(typ, title, who, d, dept)
    top += f"To: {', '.join(to)}\n" + (f"Cc: {', '.join(cc)}\n" if cc else "") + f"Subject: {subject or title}\nSent: {stamp(d)}\n\n"
    text = (g + "\n\n" if greet else "") + sloppy(who, body.strip()) + f"\n\n{s}\n" + signature(who)
    if footer is None:
        footer = rnd.random() < 0.5
    if footer:
        text += FOOTER
    if quoted:
        qwho, qd, qbody = quoted
        text += f"\n\n-----Original Message-----\nFrom: {qwho}\nSent: {stamp(qd)}\nSubject: {qsubject or subject or title}\n\n" + \
                "\n".join("> " + l if l else ">" for l in qbody.strip().splitlines())
    return top + text


def table(rows, head):
    w = [max(len(str(r[i])) for r in [head] + rows) for i in range(len(head))]
    line = lambda r: "| " + " | ".join(str(c).ljust(w[i]) for i, c in enumerate(r)) + " |"
    return "\n".join([line(head), "|" + "|".join("-" * (x + 2) for x in w) + "|"] + [line(r) for r in rows])


# ---------------------------------------------------------------- the 8 story documents (hand-written, always present)
def story_docs():
    S = []
    def add(fn, text): S.append((fn + ".txt", text))
    to_all = lambda *n: [f"{x} <{email_of(x)}>" for x in n]
    d = date(2025, 5, 19)
    add("escalation-blueharbor-delivery-failures", mail(
        "Escalation: BlueHarbor delivery failures", "Sara Malik", d, "Procurement",
        to_all("Hina Qureshi", "Bilal Ahmed"), cc=to_all("Omar Siddiqui"), footer=False,
        body="I need to escalate the situation with BlueHarbor Shipping.\n\nBlueHarbor has now missed three delivery SLAs this quarter, and a "
             "customs documentation error held a 14-container shipment for 9 days at Port Qasim. Their account manager acknowledged the error "
             "but has not offered a credit.\n\nCustomer complaints about late deliveries doubled in May (from 11 to 23 tickets). Two of our "
             "larger accounts have asked for a call with us.\n\nI am asking the Head of Operations and Finance to join a vendor review in June "
             "to decide whether we continue with BlueHarbor Shipping. I have asked Kestrel Cargo for a formal quote so we have a comparison.\n\n"
             "Hina, Bilal, can you hold the second week of June free? I will send an invite today."))
    d = date(2025, 6, 12)
    add("q2-vendor-review-meeting-notes", hdr("meeting note", "Q2 vendor review meeting notes", "Sara Malik", d, "Procurement") +
        "Date: Thursday 12 June 2025, 14:00-15:10\nLocation: Boardroom 2, Head Office (Teams link for remote attendees)\n"
        "Present: Sara Malik (chair), Hina Qureshi, Bilal Ahmed, Omar Siddiqui\nApologies: Nadia Hussain\nMinutes: Sara Malik\n\n"
        "1. Matters arising\nThe customs error from May was closed with the broker; BlueHarbor has still not issued the credit note.\n\n"
        "2. BlueHarbor performance\nBlueHarbor's on-time delivery fell to 81 percent in May against a 95 percent target, the third month in a row "
        "below 90. Under the Vendor Management Policy this triggers a review. Hina reported that dispatch is now spending about two hours a day "
        "chasing them for status.\n\n3. Kestrel Cargo proposal\nKestrel quoted 12 percent lower than BlueHarbor on the Karachi-Lahore lane and accepts "
        "penalty clauses for delays. Bilal noted that a switch mid-year would need contract approval but no extra budget. Omar confirmed that "
        "Kestrel's tracking feed can be connected to the ERP in about three weeks.\n\n4. Decision\nAfter discussion the group agreed to replace BlueHarbor "
        "from the start of Q3.\n\nDecision: Replace BlueHarbor Shipping with Kestrel Cargo from Q3 2025\nDecision owner: Sara Malik\n"
        "Reason: Missed SLAs, a customs error and a 12 percent lower quote with delay penalties.\n\nMilestone: Freight forwarder replaced\n\n"
        "Action items\n" + table([["Sign the Kestrel contract", "Sara Malik", "30 June 2025"],
                                  ["Connect Kestrel tracking feed to the ERP", "Omar Siddiqui", "4 July 2025"],
                                  ["Notify BlueHarbor in writing (30 days notice)", "Sara Malik", "13 June 2025"],
                                  ["Move open BlueHarbor invoices to final settlement", "Bilal Ahmed", "31 July 2025"]],
                                 ["Action", "Owner", "Due"]) +
        "\n\nAOB: none.\nNext review: Q3 vendor review, September 2025.")
    d = date(2025, 2, 3)
    add("vendor-management-policy-v3", hdr("policy", "Vendor Management Policy v3", "Sara Malik", d, "Procurement") +
        "Owner: Head of Procurement\nApplies to: all departments buying from external vendors\n\n1. Purpose\nTo make sure vendors are chosen, scored and "
        "replaced consistently, and that decisions can be explained later.\n\n2. Scoring\nVendors are scored monthly on on-time delivery, damage rate and "
        "response time. Scores are published in the monthly vendor SLA report.\n\n3. Improvement plans\nAny vendor below 90 percent on-time for two months in a "
        "row is placed on a written improvement plan.\n\n4. Replacement\nA vendor with repeated SLA breaches in a single quarter must be reviewed and may be "
        "replaced with approval from the Head of Procurement. The review must include Operations and Finance.\n\n5. Records\nThe outcome and reasons are "
        "recorded in the minutes of the vendor review.\n\nVersion history\n" +
        table([["v1", "March 2022", "Initial policy"], ["v2", "January 2024", "Added monthly scoring"],
               ["v3", "3 February 2025", "Added review and replacement rule; Operations and Finance must attend"]], ["Version", "Date", "Change"]))
    d = date(2024, 9, 10)
    add("emergency-purchase-policy", hdr("policy", "Emergency Purchase Policy", "Bilal Ahmed", d, "Finance") +
        "Owner: Finance Lead\nApproved by: Executive Committee\n\n1. Purpose\nTo allow urgent purchases without waiting for the normal two-quote process, "
        "while keeping a clear record.\n\n2. Limits\nEmergency purchases up to PKR 500,000 may be approved by a department head, with written justification filed "
        "within two working days. Above PKR 500,000 the Finance Lead must approve before payment.\n\n3. What is not allowed\nSplitting a purchase to stay under the "
        "limit is a policy breach and is reported to the Finance Lead.\n\n4. Records\nEvery emergency purchase is logged by Finance with the approver, amount and "
        "reason.\n\nDecision: Cap emergency purchases at PKR 500,000\nDecision owner: Bilal Ahmed\nReason: Fast approval with a written record within two days.\n\n"
        "Milestone: Emergency purchase policy adopted\n\nThis policy replaces the informal approval practice used before September 2024.")
    d = date(2025, 3, 27)
    add("korangi-warehouse-lease-approval", mail(
        "Korangi warehouse lease approval", "Hina Qureshi", d, "Operations", to_all("Bilal Ahmed", "Sara Malik"), typ="contract", footer=False,
        body="Following Wednesday's walkthrough I approve the five-year lease for the Korangi warehouse, with Finance sign-off from Bilal Ahmed.\n\n"
             "Key terms:\n- Monthly rent PKR 2.4 million, rising 6 percent a year\n- Lease can be ended after year three with six months' notice\n"
             "- Landlord handles roof repairs; we handle racking and fire systems\n\nThe space gives us about 40 percent more pallet positions and removes the "
             "need for the two overflow yards.\n\nDecision: Lease the Korangi warehouse\nDecision owner: Hina Qureshi\n"
             "Reason: Five-year lease approved with Finance sign-off.\n\nMilestone: Korangi warehouse lease signed\n\nBilal, please confirm the first payment date with the landlord's agent."))
    d = date(2025, 10, 31)
    add("farewell-and-thank-you", mail(
        "Farewell, and thank you", "Sara Malik", d, "Procurement", [f"All staff <all@{DOMAIN}>"], footer=False, greet=False,
        body="Dear all,\n\nToday is my last day. Almost five years ago I joined a procurement team of two with a shared spreadsheet and a lot of "
             "goodwill. I am proud of how far we have come, especially the move away from BlueHarbor this year.\n\nI have tried to leave good notes, but please "
             "ask me anything before six o clock.\n\nJoined: 4 January 2021\n\nThings worth knowing: the Kestrel contract renews on 1 July each year and must be "
             "reviewed 60 days before. Customs clearance issues go to the broker, not the carrier. Finance holds the penalty claims log. Ayaan's role will take "
             "over vendor scoring once filled.\n\nMilestone: Sara Malik leaves\n\nThank you for everything."))
    d = date(2023, 11, 15)
    add("erp-migration-status-report", hdr("report", "ERP migration status report", "Omar Siddiqui", d, "IT") +
        "Prepared for: Executive Committee\nPeriod: Q4 2023\n\n1. Summary\nThe ERP migration is complete for Finance and Operations. Procurement follows in "
        "the first quarter.\n\n2. Status\n" + table([["Finance", "Live", "3 Oct 2023", "0"], ["Operations", "Live", "30 Oct 2023", "2 minor"],
                                                     ["Procurement", "Planned", "Q1 2024", "-"]], ["Module", "Status", "Go-live", "Open defects"]) +
        "\n\n3. Risks\nProcurement data is spread across personal spreadsheets; cleanup is the main risk for the Q1 go-live.\n\n"
        "Decision: Move to a single ERP\nDecision owner: Omar Siddiqui\nReason: Finance and Operations first, then Procurement.\nDecision status: Completed\n\n"
        "Milestone: ERP migration completes")
    d = date(2025, 12, 4)
    add("hiring-plan-2026", hdr("report", "Hiring plan 2026", "Nadia Hussain", d, "HR") +
        "Prepared for: Executive Committee\n\n1. Approved roles\n" + table([["Procurement Analyst", "Procurement", "January 2026", "Approved"],
                                                                       ["Driver (x6)", "Operations", "Q1 2026", "Approved"],
                                                                       ["Warehouse Supervisor", "Operations", "Q2 2026", "Under review"]],
                                                                      ["Role", "Department", "Target start", "Status"]) +
        "\n\n2. Context\nA Procurement Analyst position is approved to rebuild capacity after departures in 2025.\n\nAyaan Raza is expected to start in January "
        "2026 and will take over vendor scoring from the Procurement team's shared files.\n\n3. Onboarding\nEach new hire follows the four-week onboarding plan "
        "and receives the leaver handover notes for their area.\n\nMilestone: Procurement Analyst hired after 2025 departures")
    return S


# ---------------------------------------------------------------- generated documents
VENDORS = {"BlueHarbor Shipping": (date(2022, 1, 1), date(2025, 6, 30)), "Kestrel Cargo": (date(2025, 7, 1), None),
           "FleetFuel Co": (date(2022, 1, 1), None), "SecureWare Systems": (date(2022, 1, 1), None),
           "CleanLine Facilities": (date(2022, 1, 1), None)}
END = date(2026, 9, 30)


def vendor_sla():
    v = rnd.choice(list(VENDORS)); s, e = VENDORS[v]
    d = rdate(max(s, date(2023, 1, 1)) + timedelta(days=30), min(e or END, END))
    base = {"BlueHarbor Shipping": 93 - max(0, (d - date(2024, 10, 1)).days) / 30 * 1.5, "Kestrel Cargo": 96}.get(v, 95)
    ontime = max(70, min(99, round(base + rnd.uniform(-2, 2))))
    who = author_for("Procurement", d)
    wk = [max(65, min(100, ontime + rnd.randint(-5, 5))) for _ in range(4)]
    rows = [[f"Week {i + 1}", f"{w}%", rnd.randint(40, 65), rnd.choice(["-", "-", "1 late customs", "1 damaged pallet", "driver shortage"])]
            for i, w in enumerate(wk)]
    dmg, resp = rnd.choice([0.4, 0.8, 1.2, 1.9]), rnd.randint(2, 11)
    low = ontime < 90
    rec = ("Recommendation: the vendor is below target and should be reviewed under the Vendor Management Policy; "
           "a written improvement plan has been requested." if low else
           "Recommendation: no action. The vendor meets the target and will be re-scored next month.")
    body = (f"Vendor: {v}\nPeriod: {d:%B %Y}\nPrepared by: {who}\n\n1. Headline\nOn-time delivery for {v} was {ontime} percent against a 95 percent target. "
            f"Damage rate was {dmg} percent and average response time to issues was {resp} hours.\n\n2. Weekly breakdown\n" +
            table(rows, ["Week", "On-time", "Shipments", "Notes"]) + f"\n\n3. Comments\n" +
            rnd.choice(["Dispatch reports that updates arrive late and usually only after a call.", "Communication was good and the account manager joined the weekly call.",
                        "Port congestion explains part of the dip; the vendor has shared its mitigation plan.", "No complaints were logged by customers this month."]) +
            f"\n\n4. {rec}\n\nPrepared for the monthly vendor review.")
    return (f"vendor-sla-{slug(v)}-{d:%Y-%m}.txt", hdr("report", f"Monthly vendor SLA report: {v}, {d:%B %Y}", who, d, "Procurement") + body)


MEETING_DECISIONS = {
    "Operations": [("Add a second night shift at the Korangi warehouse", "Peak-season backlog reached four days."),
                   ("Move fuel purchases to a monthly contract with FleetFuel Co", "A fixed price protects against fuel swings."),
                   ("Install GPS trackers on all long-haul trucks", "Cuts theft risk and improves ETAs."),
                   ("Rotate drivers every six weeks between lanes", "Reduces fatigue incidents on the Lahore run.")],
    "Finance": [("Switch to quarterly forecasting", "Monthly forecasts were too noisy to act on."),
                ("Require two quotes for purchases above PKR 250,000", "Better price discipline."),
                ("Pay carriers within 30 days instead of 45", "Keeps strategic carriers loyal."),
                ("Close the books on working day 5 instead of 8", "Leadership needs numbers earlier.")],
    "IT": [("Move backups to a second region", "A single-site failure would stop dispatch."),
           ("Retire the old tracking spreadsheet", "The ERP tracking module replaces it."),
           ("Require multi-factor authentication for all staff", "Two phishing attempts in one month."),
           ("Replace office laptops older than four years", "Failure rate doubled in the last year.")],
    "HR": [("Introduce a four-week onboarding plan", "New hires took ten weeks to be productive."),
           ("Add a mandatory handover note for every leaver", "Knowledge walked out with departures."),
           ("Review salaries every year in March", "Predictable cycle, fewer exits."),
           ("Allow two remote days a week for office staff", "Exit interviews cited commute time.")],
    "Procurement": [("Score every vendor monthly", "The policy needs consistent data."),
                    ("Keep two approved carriers per lane", "Avoids single-vendor dependency."),
                    ("Review contracts 60 days before renewal", "Missed renewals locked us into bad terms."),
                    ("Centralise vendor contracts in one shared folder", "Contracts were found in personal drives.")],
}
DEC_POOL = {k: rnd.sample(v, len(v)) for k, v in MEETING_DECISIONS.items()}
TOPICS = {
    "Operations": ["Volumes were up about {n} percent on last month, mostly on the Lahore lane.", "Two shipments were delayed by port congestion; customers were informed same day.",
                   "Fleet availability stood at {n} percent. Three trucks are waiting for spare parts.", "Overtime hours are above plan and need a hiring answer."],
    "Finance": ["Cash position is healthy; receivables over 60 days are down to PKR {n} million.", "Fuel costs ran above budget again, mainly due to unplanned top-ups.",
                "Audit prep is on track; two supplier confirmations are still open.", "Bilal reminded the group that capex requests close on the 20th."],
    "IT": ["Uptime was 99.{n} percent. The only outage was a 40 minute VPN issue.", "Phishing simulation: {n} percent of staff clicked; refresher training is planned.",
           "The ERP tracking module still shows duplicate shipments in rare cases.", "Warehouse scanners are due for replacement before peak season."],
    "HR": ["Attrition is at {n} percent annualised, with most exits in Operations.", "Open roles: drivers and one warehouse supervisor.",
           "Onboarding feedback from the last three hires was positive but asked for more system training.", "Leave balances will be reviewed in the next quarter."],
    "Procurement": ["Vendor scores were published on time this month.", "Two contract renewals fall inside the next 90 days and are on the watch list.",
                    "Quotes for pallet wrap came in {n} percent higher than last year.", "The shared vendor folder is still missing three signed contracts."],
}


def meeting():
    dept = rnd.choice(DEPTS); d = rdate(date(2023, 2, 1), END); who = author_for(dept, d); pool = active(d)
    att = rnd.sample(pool, min(len(pool), rnd.randint(3, 5)))
    absent = [n for n in pool if n not in att][:2]
    if who not in att: att[0] = who
    items = rnd.sample(TOPICS[dept], 3)
    sec = "".join(f"{i + 2}. {t}\n{p.format(n=rnd.randint(3, 18))} {rnd.choice(['No objections.', 'Hina asked for a follow-up next month.', 'Noted for the next meeting.', 'The group agreed to monitor.'])}\n\n"
                  for i, (t, p) in enumerate(zip(["Performance update", "Open issues", "Planning"], items)))
    dec = ""
    if DEC_POOL[dept] and rnd.random() < 0.8:
        t, why = DEC_POOL[dept].pop()
        dec = f"{len(items) + 2}. Decision\nThe group agreed to proceed.\n\nDecision: {t}\nDecision owner: {who}\nReason: {why}\n\n"
    acts = table([[rnd.choice(["Share the revised plan", "Update the tracker", "Confirm numbers with Finance", "Send the vendor reminder", "Draft the SOP"]),
                   rnd.choice(att), fmt(d + timedelta(days=rnd.choice([7, 14, 21]))).rsplit(" ", 1)[0]] for _ in range(rnd.randint(2, 3))], ["Action", "Owner", "Due"])
    body = (f"Date: {d.strftime('%A')} {fmt(d)}, {rnd.choice(['09:30', '10:00', '11:00', '15:00'])}\nLocation: {rnd.choice(['Boardroom 2', 'Meeting Room 3', 'Teams'])}\n"
            f"Present: {', '.join(att)}\n" + (f"Apologies: {', '.join(absent)}\n" if absent else "") + f"Minutes: {who}\n\n1. Minutes of the last meeting\nApproved without changes.\n\n"
            + sec + dec + "Action items\n" + acts + f"\n\nAOB: {rnd.choice(['none.', 'Reminder to submit leave plans for the holiday season.', 'Parking on site is full; HR to review.', 'Fire drill planned next month.'])}\n"
            f"Next meeting: {fmt(d + timedelta(days=28))}.")
    return (f"{dept.lower()}-meeting-{d:%Y-%m-%d}-{rnd.randint(10, 99)}.txt", hdr("meeting note", f"{dept} meeting notes, {fmt(d)}", who, d, dept) + body)


def approval_email():
    dept = rnd.choice(["Operations", "IT", "Finance", "Procurement"]); d = rdate(date(2023, 3, 1), END); who = author_for(dept, d)
    item = rnd.choice(["replacement truck tyres", "generator repair", "forklift battery", "server hardware", "emergency fuel top-up", "pallet wrapping stock"])
    amt = rnd.choice([85_000, 140_000, 220_000, 380_000, 475_000, 650_000, 900_000])
    head = DEPT_HEAD[dept]; dec_d = weekday(d + timedelta(days=1))
    why = rnd.choice(["The current one failed this morning and trucks are standing.", "Supplier stock is limited and the price is only held until Friday.",
                      "We are down to two days of stock.", "The vendor says lead time doubles after this week."])
    req = f"We need {item} urgently, estimated at PKR {amt:,}.\n\n{why} Quote attached (valid 5 days). Cost centre: {DEPT_CODE[dept]}-{rnd.randint(100, 480)}."
    if amt <= 500_000:
        rep = f"Approved under the Emergency Purchase Policy by {head}; justification will be filed within two working days."
        replier = head
    else:
        rep = (f"This is above PKR 500,000, so it needs the Finance Lead. Bilal Ahmed approved it on {fmt(dec_d)} after checking the quote.")
        replier = "Bilal Ahmed" if "Bilal Ahmed" in active(dec_d) else head
    if replier not in active(dec_d): replier = author_for(dept, dec_d)
    title = f"Emergency purchase request: {item}"
    reply = mail(title, replier, dec_d, dept, [f"{who} <{email_of(who)}>"], rep, subject="RE: " + title, quoted=(who, d, req), footer=False, qsubject=title)
    # a real mailbox export: the latest reply on top, the original request quoted below it
    return (f"approval-{slug(item)}-{d:%Y-%m-%d}.txt", hdr("email", title, replier, dec_d, dept) + reply.split("\n\n", 1)[1])


CLAUSES = ["Services. The Supplier shall provide the services described in Schedule A in accordance with good industry practice.",
           "Term. The agreement runs for {term} year(s) from {start} and renews annually unless either party gives 60 days' written notice.",
           "Fees. The annual fee is PKR {val} million, invoiced quarterly and payable within 30 days.",
           "Service levels. On-time performance below {sla} percent in any month entitles the Company to a penalty credit of 2 percent of that month's fee.",
           "Termination. Either party may terminate for material breach not remedied within 30 days of notice.",
           "Confidentiality. Each party keeps the other's commercial information confidential for three years after the agreement ends."]


def contract():
    d = rdate(date(2023, 1, 1), date(2026, 8, 30)); dept = rnd.choice(["Operations", "IT", "Procurement"]); who = author_for(dept, d)
    v = rnd.choice(["FleetFuel Co", "SecureWare Systems", "CleanLine Facilities", "Kestrel Cargo", "BlueHarbor Shipping"])
    if v == "BlueHarbor Shipping" and d > date(2025, 6, 30): v = "Kestrel Cargo"
    if v == "Kestrel Cargo" and d < date(2025, 7, 1): v = "FleetFuel Co"
    term, val, sla = rnd.choice([1, 2, 3]), rnd.randint(8, 60), rnd.choice([90, 92, 95])
    cl = "\n\n".join(f"{i + 1}. " + c.format(term=term, start=fmt(d), val=val, sla=sla) for i, c in enumerate(CLAUSES))
    body = (f"Parties: {COMPANY} (the Company) and {v} (the Supplier)\nEffective date: {fmt(d)}\n\n{cl}\n\n"
            f"Approval: {DEPT_HEAD[dept]} with Finance sign-off from Bilal Ahmed. Renewal must be reviewed 60 days before the end date.\n"
            f"Signed for the Company: {who}, {PEOPLE[who][0]}")
    return (f"contract-{slug(v)}-{d:%Y-%m}.txt", hdr("contract", f"Service agreement with {v}", who, d, dept) + body)


POLICIES = {
    "Annual Leave Policy": ("HR", ["Full-time employees receive 24 days of paid leave per year.", "Up to 5 unused days may be carried into the next year.", "Leave of more than 5 consecutive days needs manager approval two weeks ahead."]),
    "Travel and Expense Policy": ("Finance", ["Expenses are reimbursed with receipts submitted within 30 days.", "Domestic flights are economy class; hotels are capped at PKR 18,000 per night.", "Cash advances above PKR 50,000 need the Finance Lead's approval."]),
    "Information Security Policy": ("IT", ["Passwords must be at least 12 characters and protected by multi-factor authentication.", "Lost devices must be reported within 2 hours.", "Company data may not be stored on personal cloud accounts."]),
    "Data Retention Policy": ("IT", ["Shipment records are kept for 7 years.", "Backups are kept for 35 days.", "Legal holds override deletion schedules."]),
    "Fleet Safety Policy": ("Operations", ["Drivers may not exceed 10 hours behind the wheel per day.", "Vehicles are inspected every 5,000 km.", "Any accident is reported to dispatch within 30 minutes."]),
    "Remote Work Policy": ("HR", ["Office-based staff may work remotely up to 2 days per week with manager approval.", "Warehouse roles are on-site.", "Remote staff must be reachable during core hours, 10:00 to 16:00."]),
    "Handover Policy": ("HR", ["Every leaver must file a handover note listing open tasks, contract renewal dates and who to ask.", "Notes are due before the last working day.", "The line manager reviews the note and names a successor."]),
}


def policy(title):
    dept, rules = POLICIES[title]; d = rdate(date(2023, 1, 5), date(2025, 9, 30)); who = author_for(dept, d)
    body = (f"Owner: {DEPT_HEAD[dept]}\nApplies to: all employees\n\n1. Purpose\nThis policy sets out the company's rules on {title.lower().replace(' policy', '')}.\n\n2. Policy\n" +
            "\n".join(f"2.{i + 1} {r}" for i, r in enumerate(rules)) + "\n\n3. Exceptions\nExceptions need written approval from the department head and HR.\n\n"
            "Version history\n" + table([["v1", fmt(d - timedelta(days=rnd.randint(400, 900))), "Initial version"], ["v2", fmt(d), "Reviewed and clarified"]], ["Version", "Date", "Change"]) +
            f"\n\nLast reviewed {fmt(d)}.")
    return (f"{slug(title)}.txt", hdr("policy", title, who, d, dept) + body)


def report():
    d = rdate(date(2023, 3, 1), END); dept = rnd.choice(["Operations", "Finance", "IT"]); who = author_for(dept, d)
    kind = rnd.choice(["Operations KPI report", "Cost review", "Safety audit", "Systems uptime report"])
    deliv = rnd.randint(8000, 15000); on = rnd.randint(88, 97); cpd = rnd.randint(520, 760)
    rows = [["Deliveries completed", f"{deliv:,}", f"{rnd.randint(8000, 15000):,}"], ["On-time rate", f"{on}%", f"{rnd.randint(88, 97)}%"],
            ["Cost per delivery (PKR)", cpd, rnd.randint(520, 760)], ["Customer complaints", rnd.randint(5, 40), rnd.randint(5, 40)]]
    body = (f"Prepared by: {who}\nPeriod: {d:%B %Y}\n\n1. Summary\nDeliveries completed: {deliv:,}. On-time rate: {on} percent. Cost per delivery: PKR {cpd}. "
            f"{rnd.choice(['No major incidents.', 'One vehicle breakdown caused a two-day delay.', 'A power cut stopped the warehouse for 3 hours.'])}\n\n"
            "2. Key figures\n" + table(rows, ["Metric", "This month", "Last month"]) + "\n\n3. Outlook\n" +
            rnd.choice(["We expect volumes to rise ahead of the holiday season.", "Costs should ease once the fuel contract is renegotiated.", "No change is expected next month."]))
    return (f"{slug(kind)}-{d:%Y-%m}.txt", hdr("report", f"{kind}, {d:%B %Y}", who, d, dept) + body)


INCIDENTS = [("Truck breakdown on the M-9", "Operations", "A long-haul truck lost power near Jamshoro with a full load.", "Fuel filter blocked by contaminated diesel.", "Switch to the monthly FleetFuel contract and add filter checks to the 5,000 km inspection."),
             ("Warehouse power outage", "Operations", "The Korangi warehouse lost mains power; the generator failed to start.", "Generator battery had not been replaced.", "Monthly generator test added to the facilities checklist."),
             ("VPN outage for remote staff", "IT", "Remote staff could not connect to the ERP.", "Expired VPN certificate.", "Certificate expiry alerts set 30 days ahead."),
             ("Misrouted container at Port Qasim", "Operations", "A container was sent to the wrong yard.", "Booking reference typed incorrectly by the vendor.", "Dispatch now confirms references with the broker before release."),
             ("Phishing email reported", "IT", "Staff received an email claiming to be from the CEO asking for gift cards.", "No technical failure; social engineering.", "Security reminder circulated and mail filtering tightened.")]


def incident():
    t, dept, what, cause, fix = rnd.choice(INCIDENTS); d = rdate(date(2023, 2, 1), END); who = author_for(dept, d)
    h = rnd.randint(6, 15); tl = table([[f"{h:02d}:{rnd.choice(['05', '15', '20'])}", "Issue first reported"], [f"{h:02d}:{rnd.choice(['35', '45', '50'])}", "Response team engaged"],
                                       [f"{h + rnd.randint(1, 3):02d}:{rnd.choice(['10', '30', '40'])}", "Service restored"]], ["Time", "Event"])
    body = (f"Incident lead: {who}\nSeverity: {rnd.choice(['Low', 'Medium', 'High'])}\n\n1. What happened\n{what}\n\n2. Timeline\n{tl}\n\n3. Impact\n"
            f"{rnd.randint(1, 9)} deliveries were delayed and {rnd.randint(0, 6)} customers were contacted.\n\n4. Root cause\n{cause}\n\n5. Follow-up\n{fix}")
    return (f"incident-{slug(t)}-{d:%Y-%m-%d}.txt", hdr("incident", f"Incident report: {t}", who, d, dept) + body)


def weekly_update():
    dept = rnd.choice(DEPTS); d = rdate(date(2023, 2, 1), END); who = author_for(dept, d)
    items = rnd.sample(TOPICS[dept], 3)
    done = "\n".join("- " + i.format(n=rnd.randint(3, 18)) for i in items[:2])
    nxt = "\n".join("- " + x for x in rnd.sample(["Finalise next month's schedule", "Follow up on open vendor invoices", "Run the monthly review", "Update the shared tracker", "Meet the audit team"], 2))
    body = f"Quick update for the week ending {fmt(d)}.\n\nThis week:\n{done}\n\nNext week:\n{nxt}\n\nBlockers: {rnd.choice(['none', 'waiting on a quote', 'one approval pending'])}."
    to = [f"{DEPT_HEAD[dept]} <{email_of(DEPT_HEAD[dept])}>"]
    return (f"weekly-update-{dept.lower()}-{d:%Y-%m-%d}.txt", mail(f"Weekly update: {dept}, week ending {fmt(d)}", who, d, dept, to, body, typ="weekly update"))


def customer_feedback():
    d = rdate(date(2023, 3, 1), END); dept = "Operations"; who = author_for(dept, d)
    cust = rnd.choice(["Alfa Textiles", "Karachi Foods", "Meridian Pharma", "Zenith Retail", "Crescent Electronics"])
    good = rnd.random() < 0.3
    contact = rnd.choice(["Imran", "Saima", "Rafay", "Hira"])
    msg = (f"Just a note to say the last three deliveries to our Lahore store arrived early and in perfect condition. Please pass our thanks to the drivers."
           if good else rnd.choice([f"Our shipment of {rnd.randint(20, 400)} cartons arrived {rnd.randint(2, 6)} days late and two pallets were damaged. We missed a retail deadline because of this. Please explain what happened and what you will do about it.",
                                    f"We have not been able to track order {rnd.randint(10000, 99999)} for three days. Your support line was unhelpful. Can someone senior call me?"]))
    cust_mail = f"From: {contact} <{contact.lower()}@{slug(cust)}.example>\n"
    reply = (f"Thank you for the kind words. I have shared this with the team." if good else
             "I am sorry for the trouble. I have asked the vendor for a root cause and will call you tomorrow with a credit proposal.")
    t = f"Customer feedback: {cust}"
    body = mail(t, who, d, dept, [f"{contact} <{contact.lower()}@{slug(cust)}.example>"], reply, cc=[f"Hina Qureshi <{email_of('Hina Qureshi')}>"], subject="RE: " + t,
                quoted=(f"{contact} ({cust})", d - timedelta(days=1), msg), typ="customer feedback", footer=False)
    return (f"feedback-{slug(cust)}-{d:%Y-%m-%d}.txt", body)


NOISE = [("Office closed for Eid holidays", "HR", "Please note the office will be closed from {a} to {b}. Warehouse operations continue on a reduced roster; the duty rota is on the shared drive. Wishing everyone a happy Eid."),
         ("Fire drill scheduled", "HR", "A fire drill will take place on {a} at about 11:00. Please use the stairs and gather at the car park. Fire wardens, please collect your vests from reception."),
         ("Parking arrangements at Head Office", "HR", "From {a}, visitor parking moves to the rear lot. Staff should display the new permit; permits are available from HR."),
         ("Scheduled system maintenance", "IT", "The ERP will be unavailable on {a} between 22:00 and 02:00 for maintenance. Please complete any approvals before 18:00."),
         ("Password expiry reminder", "IT", "Passwords older than 90 days will be reset on {a}. Use the self-service portal to change yours in advance."),
         ("Training: defensive driving refresher", "Operations", "A refresher session for all drivers runs on {a} at the Korangi site. Attendance is mandatory; lunch is provided."),
         ("Quarterly town hall", "HR", "The quarterly town hall is on {a} at 15:00 in the main hall. Questions can be sent in advance to HR.")]


def noise():
    t, dept, tpl = rnd.choice(NOISE); d = rdate(date(2023, 1, 9), END); who = author_for(dept, d)
    a = weekday(d + timedelta(days=rnd.randint(7, 25)))
    body = tpl.format(a=fmt(a), b=fmt(a + timedelta(days=3)))
    return (f"notice-{slug(t)}-{d:%Y-%m-%d}.txt", mail(t, who, d, dept, [f"All staff <all@{DOMAIN}>"], body, typ="email"))


def intro_docs():
    out = []
    for n, (role, dept, j, l) in PEOPLE.items():
        if l is None:
            body = (f"I joined the {dept} team today as {role} and wanted to say hello.\n\nJoined: {fmt(j)}\n\n"
                    f"I will be working with {DEPT_HEAD[dept] if DEPT_HEAD[dept] != n else 'Nadia Hussain'} on the {dept.lower()} priorities for the year. Please stop by and say hi.")
            out.append((f"introduction-{slug(n)}.txt", mail(f"Introduction: {n}", n, weekday(j), dept, [f"All staff <all@{DOMAIN}>"], body, footer=False)))
    return out


def handover(name):
    role, dept, joined, left = PEOPLE[name]
    cost = rnd.choice(["fuel card", "pallet supplier", "warehouse cleaning", "tracking software"])
    ren = rnd.choice(["1 March", "15 June", "30 September", "1 December"])
    succ = DEPT_HEAD[dept] if DEPT_HEAD[dept] != name else "Hina Qureshi"
    body = (f"Last working day: {fmt(left)}\nJoined: {fmt(joined)}\nLine manager: {succ}\n\n1. What I own\nDay-to-day ownership of {dept.lower()} tasks as {role}, "
            f"including the monthly reporting cycle and the shared tracker.\n\n2. Things nobody else knows\n- The {cost} contract renews on {ren} and must be cancelled 60 days earlier.\n"
            "- The weekly report only works if the export is started before 08:00.\n- Supplier calls go to the personal mobile of the account manager; numbers are in the contacts sheet.\n\n"
            f"3. Open issues\n- {rnd.choice(['A carrier is waiting for a penalty decision.', 'The access list needs an audit.', 'A supplier invoice is disputed.'])}\n"
            f"- {rnd.choice(['Two contracts are missing signed copies.', 'The Q4 forecast is half finished.', 'A customer asked for a rate review.'])}\n\n"
            f"4. Who to ask afterwards\n{succ} for decisions; I can be reached for questions on my personal email for two weeks.\n\nMilestone: {name} leaves")
    return (f"handover-{slug(name)}.txt", hdr("handover", f"Handover notes: {name}", name, left, dept) + body)


DEMO_QUESTIONS = [
    "Why did we change our freight vendor in Q3?",
    "What is our policy on emergency purchases?",
    "Who approved the 2025 warehouse lease?",
    "What did Sara Malik say in her farewell email?",
    "Which vendors were reviewed in 2025?",
    "How many decisions did Sara Malik own, and what were they?",
    "What was BlueHarbor's on-time delivery before we replaced them?",
]


def build(count):
    docs = story_docs()
    used = {f for f, _ in docs}
    docs += intro_docs()
    for n in PEOPLE:
        if PEOPLE[n][3] and n != "Sara Malik":
            docs.append(handover(n))
    for t in POLICIES:
        docs.append(policy(t)) if t != "Vendor Management Policy v3" else None
    gens = [(vendor_sla, 45), (meeting, 60), (approval_email, 40), (contract, 20), (report, 25), (incident, 30),
            (weekly_update, 35), (customer_feedback, 20), (noise, 25)]
    pool = [g for g, n in gens for _ in range(n)]
    rnd.shuffle(pool)
    names = {x for x, _ in docs}
    i = 0
    while len(docs) < count:
        f, t = pool[i % len(pool)](); i += 1
        base, k = f, 2
        while f in used or f in names:
            f = base.replace(".txt", f"-{k}.txt"); k += 1
        names.add(f); docs.append((f, t))
    return docs[:count]


# ---------------------------------------------------------------- optional LLM polish
PROTECT = re.compile(r"^(Decision|Decision owner|Reason|Decision status|Milestone|Last working day|Joined|Date|Location|Present|Apologies)\s*:", re.I)
SEP = "\n\n"


def llm_polish(docs, limit, cache_path):
    from dotenv import load_dotenv
    import httpx
    load_dotenv()
    key = os.getenv("GROQ_API_KEY", ""); base = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1"); model = os.getenv("LLM_MODEL", "openai/gpt-oss-20b")
    if not key:
        print("  --llm skipped: no GROQ_API_KEY in .env"); return docs
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    story = {f for f, _ in story_docs()}
    out, done, fail = [], 0, 0
    with httpx.Client(timeout=90) as c:
        for f, text in docs:
            if f in story or done >= limit or SEP not in text:
                out.append((f, text)); continue
            head, body = text.split(SEP, 1)
            who = re.search(r"^From:\s*([^,\n]+),\s*(.+)$", head, re.M)
            h = hashlib.sha1(text.encode()).hexdigest()
            new = cache.get(h)
            if new is None:
                prompt = (f"Rewrite this internal company document so it reads like a real one written by {who[1]} ({who[2]}) at a logistics company in Karachi. "
                          "Vary sentence length, add natural, specific detail and a human tone, but keep EVERY fact: names, numbers, dates, amounts, vendors, "
                          "table contents and any line starting with Decision, Decision owner, Reason, Milestone, Last working day, Joined, Date, Location, Present, Apologies "
                          "(copy those lines exactly). Keep the same layout (email headers, signature, tables, quoted text). Return only the document body.\n\n" + body)
                new = ""
                for attempt in range(4):
                    try:
                        r = c.post(f"{base}/chat/completions", headers={"Authorization": f"Bearer {key}"},
                                   json={"model": model, "temperature": 0.8, "max_tokens": 1800, "messages": [{"role": "user", "content": prompt}]})
                        if r.status_code == 429:
                            time.sleep(8 * (attempt + 1)); continue
                        r.raise_for_status(); new = r.json()["choices"][0]["message"]["content"].strip(); break
                    except Exception as e:
                        time.sleep(3)
                nums = set(re.findall(r"\d[\d,.]*", body)); keep = [l for l in body.splitlines() if PROTECT.match(l.strip())]
                ok = new and all(n in new for n in nums) and all(l.strip() in new for l in keep)
                new = new if ok else ""
                cache[h] = new; cache_path.write_text(json.dumps(cache))
                time.sleep(2.2)                           # stay under the free-tier request rate
            if new: out.append((f, head + SEP + new + "\n")); done += 1
            else: out.append((f, text)); fail += 1
            print(f"  polished {done} (kept original: {fail})", end="\r", flush=True)
    print()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=300)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="sample_docs/vantora")
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--batch", type=int, default=15)
    ap.add_argument("--llm", action="store_true", help="polish prose with your LLM key (.env)")
    ap.add_argument("--llm-count", type=int, default=10_000)
    a = ap.parse_args()
    rnd.seed(a.seed)
    for k in DEC_POOL: DEC_POOL[k] = rnd.sample(MEETING_DECISIONS[k], len(MEETING_DECISIONS[k]))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.txt"): old.unlink()
    docs = build(a.count)
    if a.llm:
        docs = llm_polish(docs, a.llm_count, Path("data") / "fakegen_cache.json" if Path("data").exists() else Path("fakegen_cache.json"))
    for fname, text in docs:
        (out / fname).write_text(text, encoding="utf-8")
    print(f"Wrote {len(docs)} {COMPANY} documents to {out}/")
    if a.upload:
        import httpx
        ok, t0 = 0, time.time()
        with httpx.Client(timeout=600) as c:
            for i in range(0, len(docs), a.batch):
                files = [("files", (f, t.encode("utf-8"), "text/plain")) for f, t in docs[i:i + a.batch]]
                r = c.post(f"{a.url}/upload", files=files); r.raise_for_status()
                j = r.json(); ok += len(j["added"])
                for e in j["errors"]: print("  error:", e)
                print(f"  uploaded {ok}/{len(docs)}", end="\r", flush=True)
        print(f"\nUploaded {ok} documents in {time.time() - t0:.1f}s. Open {a.url}/ to use the app.")
    print("\nTry these questions:")
    for q in DEMO_QUESTIONS:
        print("  -", q)


if __name__ == "__main__":
    main()