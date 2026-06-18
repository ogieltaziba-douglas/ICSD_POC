"""
llm_analyzer.py — Layer 2: LLM sentiment and intent analysis on transcripts.

Sends a SaaS support transcript to the Claude API and returns a schema-validated
JSON analysis. Includes token management (tail-truncation), transcript-hash
caching, robust parsing, retry, and a deterministic fallback so the pipeline
never crashes on malformed output or API failure.

Also provides the composite scoring, risk-tier, rationale-truncation, and
recommended-action helpers used by the pipeline.
"""

import anthropic
import hashlib
import json
import os
import re

import jsonschema
from dotenv import load_dotenv

from schema import EXPECTED_LLM_OUTPUT_SCHEMA, LLM_FALLBACK

load_dotenv()

# claude-sonnet-4-6 is the current Sonnet string as of June 2026.
# Verify at: https://platform.claude.com/docs/en/about-claude/models/overview
MODEL = "claude-sonnet-4-6"

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
CACHE_PATH = "data/llm_cache.json"


# ---------- 5.2 Token management — transcript truncation ----------

def prepare_transcript_for_llm(transcript: str, max_chars: int = 1600) -> str:
    """
    Truncates to approximately 400 tokens (1600 chars).
    Keeps the END of the transcript — most recent messages carry the highest signal.
    """
    if len(transcript) > max_chars:
        return "[earlier content truncated]\n" + transcript[-max_chars:]
    return transcript


# ---------- 5.3 Cache helpers ----------

def get_cache_key(transcript: str) -> str:
    return hashlib.md5(transcript.encode()).hexdigest()


def load_cache() -> dict:
    try:
        with open(CACHE_PATH, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_cache(cache: dict):
    os.makedirs("data", exist_ok=True)
    with open(CACHE_PATH, "w") as f:
        json.dump(cache, f, indent=2)


# ---------- 5.4 System prompt ----------

SYSTEM_PROMPT = """
You are a customer churn risk analyst for a SaaS company.
You will be given a customer support transcript. Respond ONLY with a valid JSON object.

CRITICAL RULES:
- JSON only. No preamble, no explanation, no markdown code fences.
- Use exactly the field names specified. No extra fields.
- The "rationale" field: one sentence, maximum 30 words, citing specific transcript evidence.
- The "key_signals" array: 1-3 short phrases (under 8 words each) from the transcript.
- If no risk signals are present, return llm_risk_level "low".

Required structure:
{
  "sentiment": "negative" | "neutral" | "positive",
  "churn_intent_detected": true | false,
  "escalation_language_detected": true | false,
  "refund_or_cancellation_request": true | false,
  "key_signals": ["phrase from transcript"],
  "llm_risk_level": "high" | "medium" | "low",
  "rationale": "One sentence citing specific transcript evidence."
}
"""


# ---------- 5.5 Parser with schema validation ----------

def parse_llm_response(raw_text: str) -> dict:
    """
    Handles: markdown fences, leading prose, trailing text, invalid JSON, schema violations.
    """
    cleaned = re.sub(r"```(?:json)?", "", raw_text).strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        return LLM_FALLBACK.copy()
    try:
        parsed = json.loads(match.group())
        jsonschema.validate(instance=parsed, schema=EXPECTED_LLM_OUTPUT_SCHEMA)
        return parsed
    except (json.JSONDecodeError, jsonschema.ValidationError) as e:
        print(f"Parse/validation error: {e}")
        return LLM_FALLBACK.copy()


# ---------- 5.6 Main analyzer with retry and cache ----------

def analyze_transcript(transcript: str, max_retries: int = 2) -> dict:
    cache = load_cache()
    key = get_cache_key(transcript)
    if key in cache:
        return cache[key]

    prepared = prepare_transcript_for_llm(transcript)

    for attempt in range(max_retries):
        try:
            response = client.messages.create(
                model=MODEL,
                max_tokens=400,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": f'Analyse this SaaS support transcript:\n\n"""{prepared}"""'}]
            )
            raw = response.content[0].text.strip()
            result = parse_llm_response(raw)

            if result["llm_risk_level"] == "unknown" and attempt < max_retries - 1:
                continue

            cache[key] = result
            save_cache(cache)
            return result

        except Exception as e:
            print(f"API error on attempt {attempt + 1}: {e}")

    fallback = LLM_FALLBACK.copy()
    cache[key] = fallback
    save_cache(cache)
    return fallback


# ---------- 5.7 Composite score, risk tier, rationale truncation, action ----------

LLM_SCORE_MAP = {"high": 40, "medium": 20, "low": 0, "unknown": 0}


def calculate_composite_score(structured_score: int, llm_risk_level: str) -> int:
    llm_contribution = LLM_SCORE_MAP.get(llm_risk_level, 0)
    return min(100, round(structured_score * 0.6 + llm_contribution))


def get_risk_tier(score: int) -> str:
    if score >= 65:
        return "High"
    elif score >= 35:
        return "Medium"
    return "Low"


def truncate_rationale(rationale: str, max_words: int = 30) -> str:
    words = rationale.split()
    return rationale if len(words) <= max_words else " ".join(words[:max_words]) + "..."


def get_recommended_action(row: dict) -> str:
    """
    Returns one specific, actionable instruction for a SaaS retention agent.
    Priority order: churn intent > billing > low CSAT > escalation > ticket volume > inactivity.
    """
    if row.get("churn_intent_detected") or row.get("refund_or_cancellation_request"):
        return "Escalate to Senior CSM today — customer has expressed intent to cancel or requested contract discussion."
    if row.get("days_since_last_payment", 0) > 30:
        return "Contact billing contact within 24 hours — overdue payment risks access suspension triggering cancellation."
    if row.get("csat_score", 5.0) < 2.5:
        return "Schedule proactive success call this week — CSAT below 2.5 indicates unresolved product dissatisfaction."
    if row.get("escalation_language_detected"):
        return "Assign a named support engineer and respond within 2 hours — customer is actively escalating."
    if row.get("ticket_count_30d", 0) > 4:
        return "Assign dedicated support engineer — five or more tickets in 30 days indicates sustained product friction."
    if row.get("last_login_days_ago", 0) > 21:
        return "Send personalised re-engagement email from account CSM — no product login in 3+ weeks."
    return "Add to weekly check-in queue — mild signals present, no immediate escalation required."
