"""
data_generator.py — Synthetic SaaS customer dataset generator.

Produces data/synthetic_customers.csv with 50 accounts in a realistic SaaS
risk distribution:
    - 10 high-risk   (ground_truth_at_risk = True)  : 3+ correlated bad signals + explicit churn language
    - 15 medium-risk (ground_truth_at_risk = False)  : 1-2 signals + frustrated, non-explicit transcripts
    - 25 low-risk    (ground_truth_at_risk = False)  : no signals + neutral/positive transcripts

Exactly 10 accounts are pre-labelled ground_truth_at_risk = True, which drives
the recall scorecard. One of those is the hero customer (CUST-007, Meridian
Analytics) used in the demo and README example.

Deterministic: seeded so the dataset — and the hero row — is reproducible.
"""

import csv
import os
import random

SEED = 42
OUTPUT_PATH = "data/synthetic_customers.csv"

FIELDNAMES = [
    "customer_id", "company_name", "account_tier", "mrr_usd",
    "days_since_last_payment", "plan_changed_to_lower", "seat_count_reduced",
    "csat_score", "nps_score", "ticket_count_30d", "feature_adoption_pct",
    "last_login_days_ago", "transcript", "ground_truth_at_risk",
]

# --- Company name pools (synthetic SaaS vendors) ---
COMPANY_NAMES = [
    "Meridian Analytics", "Apex CRM", "Northwind Logistics", "Cobalt Studio",
    "Brightpath HR", "Lumen Billing", "Vantage Metrics", "Cedar Mobile",
    "Quanta Cloud", "Orbit Scheduling", "Falcon Security", "Driftwood Media",
    "Summit Payroll", "Nimbus Storage", "Ironclad Legal", "Saffron Retail",
    "Echo Support Desk", "Polar Data", "Vertex Commerce", "Granite Field Ops",
    "Mosaic Insights", "Tideway Travel", "Helio Marketing", "Birch Accounting",
    "Sterling Identity", "Cascade Forms", "Onyx Inventory", "Pinnacle Learning",
    "Juniper Health", "Atlas Maps", "Verdant Energy", "Clearwater CX",
    "Beacon Notify", "Harbor Bookings", "Lattice Build", "Cinder DevTools",
    "Maplewood Care", "Solstice Events", "Riverstone Funds", "Kestrel Tracking",
    "Amberline Telecom", "Frontier Sales", "Glacier Backup", "Wren Design",
    "Crimson Ads", "Thornton Realty", "Aurora Streaming", "Plympton Foods",
    "Galeforce Wind", "Marigold Florists",
]

# --- Transcript building blocks (SaaS churn vocabulary) ---

HIGH_RISK_TRANSCRIPTS = [
    # The hero customer transcript (index 0) — matches the README example exactly.
    "We've raised this API integration issue three times now and it still isn't fixed. "
    "Honestly, we're evaluating alternatives at this point. The team has basically stopped "
    "using the platform while we wait.",

    "I'd like to speak to someone about our account. The ROI just isn't there for us anymore "
    "and we're thinking about cancelling at renewal. Can we discuss our contract terms before then?",

    "This isn't working for our team. We've been looking at competitors for a few weeks now. "
    "The reporting module keeps breaking and nobody has resolved it despite repeated tickets.",

    "Our leadership has asked me to evaluate alternatives before we renew. The sync failures have "
    "cost us real time, and frankly our team has basically stopped using it. We need a serious conversation.",

    "We're seriously considering cancelling. The same billing error has happened three months running "
    "and the ROI isn't there for us. Can we discuss our contract terms?",

    "I want to escalate this. We've raised the dashboard outage multiple times with no fix. "
    "Leadership is now actively looking at competitors and we may not renew.",

    "The platform has been unreliable for weeks and this isn't working for our team. "
    "We're evaluating alternatives and would like to understand our options for ending the contract early.",

    "Can someone senior call me? We're thinking about cancelling at renewal — the integration "
    "still isn't working and our usage has dropped to almost nothing. The value isn't there.",

    "We've decided to start trialling a competitor. The repeated export failures and the cost "
    "increase mean the ROI isn't there for us. Please send through our contract terms.",

    "Our team has basically stopped using it after the last outage. We're evaluating alternatives "
    "and I'd like to speak to someone about winding down our account before renewal.",
]

MEDIUM_RISK_TRANSCRIPTS = [
    # Clear, unresolved, repeated friction — but NO explicit churn intent.
    # Written so the LLM reliably classifies these as medium risk, not low.
    "We've raised this sync issue three times over the past few weeks and it still isn't resolved. "
    "The team is getting frustrated with how long this is taking.",
    "The API integration still isn't working properly. We flagged it last month and again this week "
    "— it keeps breaking and it's disrupting our workflow.",
    "This is the third ticket on the same export bug. It keeps coming back and our team is frustrated "
    "with the response times on these.",
    "We've had this dashboard loading issue for weeks now. We've reported it multiple times but it "
    "still isn't fixed and it's slowing everyone down.",
    "Our team is frustrated — the same permissions error keeps happening and we've raised it "
    "repeatedly with no lasting fix.",
    "The reporting module has been broken on and off for a few weeks. We've logged several tickets "
    "and it still isn't working reliably.",
    "We keep hitting the same billing sync error. This is the third time we've reported it and it "
    "remains unresolved, which is becoming a real headache.",
    "Response times on our tickets have been poor for weeks. We've escalated internally and the team "
    "is increasingly frustrated with the lack of progress.",
    "The mobile app keeps crashing for several of our users. We've raised this more than once and it "
    "still hasn't been addressed.",
    "We've been chasing this integration failure for weeks. It's been raised multiple times and still "
    "isn't working — it's affecting daily operations.",
    "The same data import error keeps recurring. We've reported it three times now and the team is "
    "frustrated that it hasn't been fixed.",
    "Our notifications have been unreliable for weeks. We've flagged it repeatedly but it keeps "
    "breaking and people are missing important updates.",
    "We've raised the slow performance issue several times this month. It still isn't resolved and "
    "the team is frustrated with how sluggish things are.",
    "This webhook problem has persisted for weeks despite multiple tickets. It keeps failing and it's "
    "creating extra manual work for the team.",
    "The SSO login keeps dropping sessions. We've reported it more than once and it still isn't "
    "working consistently, which is frustrating the team.",
]

LOW_RISK_TRANSCRIPTS = [
    "Just checking on the roadmap for the new reporting feature — looking forward to it. "
    "Everything else is running smoothly for us.",
    "The team loves the new dashboard, great work. Can you help us configure the Slack integration "
    "when you have a moment?",
    "We're looking to add more seats next quarter as the team is growing. Could you share pricing "
    "for the next tier?",
    "Thanks for the quick turnaround on our last request. Can you help us set up SSO for the new "
    "department?",
    "Quick question on best practices for the automation rules — the team is getting a lot of value "
    "out of them already.",
    "Everything's working great. We just wanted to confirm the date of the next product webinar so "
    "we can invite the wider team.",
    "Could you help us configure the new analytics integration? We're excited to roll it out across "
    "two more teams.",
    "The onboarding for our new hires went really smoothly. Just checking whether there's an admin "
    "training session we can join.",
    "We'd love early access to the beta you mentioned. The platform has become central to how the "
    "team works day to day.",
    "Appreciate the help last week. One small question on exporting reports to PDF — otherwise all "
    "good on our end.",
    "Can you point us to documentation on the API rate limits? We're planning to expand our usage "
    "and want to do it right.",
    "The new permissions model is a big improvement for us. Just checking when the audit log feature "
    "is expected to ship.",
]


def _build_high_risk(company_name: str, customer_id: str, transcript: str) -> dict:
    """High-risk account: 3+ correlated bad structured signals + explicit churn transcript."""
    tier = random.choice(["Enterprise", "Pro", "Pro", "Enterprise"])
    mrr = random.randint(3000, 8000) if tier == "Enterprise" else random.randint(900, 2000)
    return {
        "customer_id": customer_id,
        "company_name": company_name,
        "account_tier": tier,
        "mrr_usd": mrr,
        "days_since_last_payment": random.choice([38, 44, 52, 61, 67, 73, 81]),
        "plan_changed_to_lower": random.choice([True, True, False]),
        "seat_count_reduced": random.choice([True, True, False]),
        "csat_score": round(random.uniform(1.0, 2.7), 1),
        "nps_score": random.randint(0, 5),
        "ticket_count_30d": random.randint(4, 9),
        "feature_adoption_pct": round(random.uniform(5, 24), 1),
        "last_login_days_ago": random.randint(16, 44),
        "transcript": transcript,
        "ground_truth_at_risk": True,
    }


def _build_medium_risk(company_name: str, customer_id: str, transcript: str) -> dict:
    """Medium-risk account: 1-2 structured signals + frustrated but non-explicit transcript."""
    tier = random.choice(["Pro", "Pro", "Starter", "Enterprise"])
    if tier == "Enterprise":
        mrr = random.randint(3000, 6000)
    elif tier == "Pro":
        mrr = random.randint(500, 2000)
    else:
        mrr = random.randint(120, 400)

    # Two baseline moderate signals (high ticket volume + NPS detractor = 25 pts),
    # plus one rotating extra (10-15 pts) -> structured score ~35-40. Combined with an
    # LLM "medium" read on the friction transcript, this lands squarely in the Medium
    # tier (35-64) and is capped so even an LLM "high" read cannot push it into High.
    row = {
        "customer_id": customer_id,
        "company_name": company_name,
        "account_tier": tier,
        "mrr_usd": mrr,
        "days_since_last_payment": random.randint(0, 22),
        "plan_changed_to_lower": False,
        "seat_count_reduced": False,
        "csat_score": round(random.uniform(3.0, 3.6), 1),
        "nps_score": random.randint(5, 6),          # NPS detractor -> 10 pts
        "ticket_count_30d": random.randint(4, 5),    # high ticket volume -> 15 pts
        "feature_adoption_pct": round(random.uniform(45, 70), 1),
        "last_login_days_ago": random.randint(0, 10),
        "transcript": transcript,
        "ground_truth_at_risk": False,
    }
    extra = random.choice(["csat", "adoption", "inactivity"])
    if extra == "csat":
        row["csat_score"] = round(random.uniform(2.6, 2.9), 1)        # low CSAT -> 15 pts
    elif extra == "adoption":
        row["feature_adoption_pct"] = round(random.uniform(20, 29), 1)  # low adoption -> 10 pts
    else:
        row["last_login_days_ago"] = random.randint(15, 21)           # inactivity -> 10 pts
    return row


def _build_low_risk(company_name: str, customer_id: str, transcript: str) -> dict:
    """Low-risk account: no triggering structured signals + neutral/positive transcript."""
    tier = random.choice(["Starter", "Pro", "Pro", "Enterprise"])
    if tier == "Enterprise":
        mrr = random.randint(3000, 8000)
    elif tier == "Pro":
        mrr = random.randint(500, 2000)
    else:
        mrr = random.randint(50, 400)
    return {
        "customer_id": customer_id,
        "company_name": company_name,
        "account_tier": tier,
        "mrr_usd": mrr,
        "days_since_last_payment": random.randint(0, 20),
        "plan_changed_to_lower": False,
        "seat_count_reduced": False,
        "csat_score": round(random.uniform(4.0, 5.0), 1),
        "nps_score": random.randint(8, 10),
        "ticket_count_30d": random.randint(0, 2),
        "feature_adoption_pct": round(random.uniform(55, 95), 1),
        "last_login_days_ago": random.randint(0, 7),
        "transcript": transcript,
        "ground_truth_at_risk": False,
    }


def _hero_customer() -> dict:
    """
    The demo hero customer — fixed values (Step 10 profile / README example).
    Must surface at the top of the list with a High risk tier.
    """
    return {
        "customer_id": "CUST-007",
        "company_name": "Meridian Analytics",
        "account_tier": "Pro",
        "mrr_usd": 2500,
        "days_since_last_payment": 47,
        "plan_changed_to_lower": True,
        "seat_count_reduced": False,
        "csat_score": 1.7,
        "nps_score": 4,
        "ticket_count_30d": 6,
        "feature_adoption_pct": 18,
        "last_login_days_ago": 19,
        "transcript": HIGH_RISK_TRANSCRIPTS[0],
        "ground_truth_at_risk": True,
    }


def generate_dataset() -> list:
    random.seed(SEED)
    rows = []

    # Assign customer ids CUST-001 .. CUST-050. The hero is fixed at CUST-007.
    # Build a tier plan for the 50 slots: 10 high, 15 medium, 25 low.
    tier_plan = (["high"] * 10) + (["medium"] * 15) + (["low"] * 25)
    random.shuffle(tier_plan)

    # Force the hero into slot index 6 (CUST-007) and ensure it is a high-risk slot.
    hero_slot = 6
    if tier_plan[hero_slot] != "high":
        # swap the hero slot with the first available high slot
        first_high = tier_plan.index("high")
        tier_plan[hero_slot], tier_plan[first_high] = tier_plan[first_high], tier_plan[hero_slot]

    high_t = HIGH_RISK_TRANSCRIPTS[1:][:]   # reserve index 0 for the hero
    med_t = MEDIUM_RISK_TRANSCRIPTS[:]
    low_t = LOW_RISK_TRANSCRIPTS[:]
    random.shuffle(high_t)
    random.shuffle(med_t)
    random.shuffle(low_t)
    high_i = med_i = low_i = 0

    # Names for the 49 non-hero slots — exclude the hero's name so it stays unique.
    available_names = [n for n in COMPANY_NAMES if n != "Meridian Analytics"]
    random.shuffle(available_names)
    name_i = 0

    for slot in range(50):
        customer_id = f"CUST-{slot + 1:03d}"
        kind = tier_plan[slot]

        if slot == hero_slot:
            rows.append(_hero_customer())
            continue

        company_name = available_names[name_i]
        name_i += 1

        if kind == "high":
            transcript = high_t[high_i % len(high_t)]
            high_i += 1
            rows.append(_build_high_risk(company_name, customer_id, transcript))
        elif kind == "medium":
            transcript = med_t[med_i % len(med_t)]
            med_i += 1
            rows.append(_build_medium_risk(company_name, customer_id, transcript))
        else:
            transcript = low_t[low_i % len(low_t)]
            low_i += 1
            rows.append(_build_low_risk(company_name, customer_id, transcript))

    return rows


def main():
    rows = generate_dataset()
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    n_truth = sum(1 for r in rows if r["ground_truth_at_risk"])
    print(f"Wrote {len(rows)} accounts to {OUTPUT_PATH}")
    print(f"ground_truth_at_risk = True on {n_truth} accounts (expected 10)")
    print(f"Hero customer present: "
          f"{any(r['customer_id'] == 'CUST-007' and r['company_name'] == 'Meridian Analytics' for r in rows)}")


if __name__ == "__main__":
    main()
