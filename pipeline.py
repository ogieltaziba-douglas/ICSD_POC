"""
pipeline.py — Full analysis pipeline orchestrator.

For each account: run the rules-based scorer, call the LLM on the transcript
(for any account with a structural signal), combine into a composite score,
attach a recommended action, and return a results DataFrame sorted by risk.

Note: there is no LLM pre-filter for high structured scores in the PoC. Every
account with structured_score > 0 gets a full LLM call so the dashboard never
shows confusing empty transcript fields for critical accounts. The pre-filter
is documented as a production-only optimisation.
"""

import pandas as pd

from scorer import calculate_structured_score
from llm_analyzer import (
    analyze_transcript, calculate_composite_score, get_risk_tier,
    get_recommended_action, truncate_rationale,
)
from schema import LLM_FALLBACK


def run_analysis(df: pd.DataFrame) -> pd.DataFrame:
    results = []

    for _, row in df.iterrows():
        row_dict = row.to_dict()
        structured = calculate_structured_score(row_dict)

        # Call LLM for all accounts with any structural signal.
        # For score == 0 (no signals at all), skip — there is nothing for the LLM to add.
        if structured["structured_score"] > 0:
            llm_result = analyze_transcript(row_dict["transcript"])
        else:
            llm_result = LLM_FALLBACK.copy()
            llm_result["llm_risk_level"] = "low"
            llm_result["rationale"] = "No structured signals detected. Account appears healthy."

        llm_result["rationale"] = truncate_rationale(llm_result["rationale"])
        composite = calculate_composite_score(structured["structured_score"], llm_result["llm_risk_level"])
        merged = {**row_dict, **llm_result}

        results.append({
            "customer_id": row_dict["customer_id"],
            "company_name": row_dict["company_name"],
            "account_tier": row_dict["account_tier"],
            "mrr_usd": row_dict["mrr_usd"],
            "composite_score": composite,
            "risk_tier": get_risk_tier(composite),
            "structured_score": structured["structured_score"],
            "triggered_signals": structured["triggered_signals"],
            "sentiment": llm_result["sentiment"],
            "churn_intent_detected": llm_result["churn_intent_detected"],
            "escalation_language_detected": llm_result["escalation_language_detected"],
            "refund_or_cancellation_request": llm_result["refund_or_cancellation_request"],
            "key_signals": llm_result["key_signals"],
            "rationale": llm_result["rationale"],
            "recommended_action": get_recommended_action(merged),
            "csat_score": row_dict["csat_score"],
            "days_since_last_payment": row_dict["days_since_last_payment"],
            "ticket_count_30d": row_dict["ticket_count_30d"],
            "last_login_days_ago": row_dict["last_login_days_ago"],
            "feature_adoption_pct": row_dict.get("feature_adoption_pct", 0),
            "transcript": row_dict["transcript"],
            # Carry ground truth through for the recall scorecard
            "ground_truth_at_risk": row_dict.get("ground_truth_at_risk", False),
        })

    results_df = pd.DataFrame(results)
    return results_df.sort_values("composite_score", ascending=False).reset_index(drop=True)
