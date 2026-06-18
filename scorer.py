"""
scorer.py — Layer 1: rules-based risk scoring on structured account fields.

Each signal contributes points. Where a "very X" condition exists it REPLACES
the weaker condition (we check the stronger one first and skip the weaker).
Total structured score is capped at 100.
"""


def calculate_structured_score(row: dict) -> dict:
    """
    Args:
        row: a dict of one customer's structured fields.

    Returns:
        {
            "structured_score": int (0-100),
            "triggered_signals": list[str]   # human-readable signal labels
        }
    """
    score = 0
    signals = []

    # --- Payment recency (stronger replaces weaker) ---
    days_late = row.get("days_since_last_payment", 0)
    if days_late > 60:
        score += 35
        signals.append(f"Very late payment ({days_late} days)")
    elif days_late > 30:
        score += 20
        signals.append(f"Late payment ({days_late} days)")

    # --- Plan downgrade ---
    if row.get("plan_changed_to_lower"):
        score += 20
        signals.append("Plan downgrade")

    # --- Seat reduction ---
    if row.get("seat_count_reduced"):
        score += 15
        signals.append("Seat reduction")

    # --- CSAT (stronger replaces weaker) ---
    csat = row.get("csat_score", 5.0)
    if csat < 2.0:
        score += 25
        signals.append(f"Very low CSAT ({csat})")
    elif csat < 3.0:
        score += 15
        signals.append(f"Low CSAT ({csat})")

    # --- NPS detractor ---
    if row.get("nps_score", 10) <= 6:
        score += 10
        signals.append(f"NPS detractor ({row.get('nps_score')})")

    # --- Ticket volume (stronger replaces weaker) ---
    tickets = row.get("ticket_count_30d", 0)
    if tickets > 6:
        score += 25
        signals.append(f"Very high ticket volume ({tickets} in 30d)")
    elif tickets > 3:
        score += 15
        signals.append(f"High ticket volume ({tickets} in 30d)")

    # --- Feature adoption (stronger replaces weaker) ---
    adoption = row.get("feature_adoption_pct", 100)
    if adoption < 15:
        score += 20
        signals.append(f"Very low feature adoption ({adoption}%)")
    elif adoption < 30:
        score += 10
        signals.append(f"Low feature adoption ({adoption}%)")

    # --- Inactivity (stronger replaces weaker) ---
    last_login = row.get("last_login_days_ago", 0)
    if last_login > 30:
        score += 20
        signals.append(f"Extended inactivity ({last_login} days)")
    elif last_login > 14:
        score += 10
        signals.append(f"Inactivity ({last_login} days)")

    return {"structured_score": min(score, 100), "triggered_signals": signals}
