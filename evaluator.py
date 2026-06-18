# evaluator.py
#
# Calculates the quantitative model performance scorecard (recall, precision,
# and a confusion-matrix summary) from the pre-labelled ground_truth_at_risk
# column. Displayed in the dashboard header.

import pandas as pd


def calculate_recall_scorecard(results_df: pd.DataFrame) -> dict:
    """
    Uses the ground_truth_at_risk column to evaluate model recall.

    A true positive = ground truth is at-risk AND model assigned High or Medium risk tier.
    A false negative = ground truth is at-risk BUT model assigned Low risk tier.
    A false positive = ground truth is NOT at-risk BUT model assigned High tier.

    Returns a dict with all scorecard values for display in the dashboard header.
    """
    gt_positive = results_df[results_df["ground_truth_at_risk"] == True]
    gt_negative = results_df[results_df["ground_truth_at_risk"] == False]

    # True positives: ground truth at-risk AND model flagged as High or Medium
    tp = len(gt_positive[gt_positive["risk_tier"].isin(["High", "Medium"])])
    # False negatives: ground truth at-risk BUT model said Low
    fn = len(gt_positive[gt_positive["risk_tier"] == "Low"])
    # False positives: ground truth healthy BUT model said High
    fp = len(gt_negative[gt_negative["risk_tier"] == "High"])
    # True negatives: ground truth healthy AND model said Low or Medium
    tn = len(gt_negative[gt_negative["risk_tier"].isin(["Low", "Medium"])])

    total_positives = len(gt_positive)
    recall = tp / total_positives if total_positives > 0 else 0.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0

    return {
        "total_ground_truth_at_risk": total_positives,
        "true_positives": tp,
        "false_negatives": fn,
        "false_positives": fp,
        "true_negatives": tn,
        "recall": recall,
        "precision": precision,
        "recall_pct": f"{recall * 100:.0f}%",
        "summary": f"Identified {tp}/{total_positives} ground-truth churn targets — {recall * 100:.0f}% recall"
    }
