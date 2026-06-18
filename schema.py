# schema.py
#
# The output schema contract for the LLM transcript analyzer.
# Defined first, before any prompt or parser code — this is the load-bearing
# contract that the prompt, parser, and pipeline all agree on.

EXPECTED_LLM_OUTPUT_SCHEMA = {
    "type": "object",
    "required": [
        "sentiment", "churn_intent_detected", "escalation_language_detected",
        "refund_or_cancellation_request", "key_signals", "llm_risk_level", "rationale"
    ],
    "properties": {
        "sentiment": {"type": "string", "enum": ["negative", "neutral", "positive"]},
        "churn_intent_detected": {"type": "boolean"},
        "escalation_language_detected": {"type": "boolean"},
        "refund_or_cancellation_request": {"type": "boolean"},
        "key_signals": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
        "llm_risk_level": {"type": "string", "enum": ["high", "medium", "low"]},
        "rationale": {"type": "string", "maxLength": 200}
    },
    "additionalProperties": False
}

LLM_FALLBACK = {
    "sentiment": "unknown",
    "churn_intent_detected": False,
    "escalation_language_detected": False,
    "refund_or_cancellation_request": False,
    "key_signals": [],
    "llm_risk_level": "unknown",
    "rationale": "Analysis unavailable — structured score only."
}
