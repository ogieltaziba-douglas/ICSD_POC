# PROMPTS.md — Prompt Design & Iteration Log

This document records how the transcript-analysis prompt was designed and refined, and
why each constraint exists. The prompt is load-bearing: it must return JSON that passes
`schema.py` validation on the first try as often as possible, and it must produce
rationales an ops team can act on in seconds.

---

## The task the prompt has to solve

Given a single SaaS support transcript, return a structured judgement:
sentiment, three booleans (churn intent / escalation language / refund-or-cancellation
request), 1–3 key signal phrases, an overall LLM risk level, and a one-sentence rationale.
The output must be valid JSON matching `EXPECTED_LLM_OUTPUT_SCHEMA` exactly.

Model: `claude-sonnet-4-6` · `max_tokens=400` · system prompt + one user message.

---

## Final system prompt (in `llm_analyzer.py`)

```
You are a customer churn risk analyst for a SaaS company.
You will be given a customer support transcript. Respond ONLY with a valid JSON object.

CRITICAL RULES:
- JSON only. No preamble, no explanation, no markdown code fences.
- Use exactly the field names specified. No extra fields.
- The "rationale" field: one sentence, maximum 30 words, citing specific transcript evidence.
- The "key_signals" array: 1-3 short phrases (under 8 words each) from the transcript.
- If no risk signals are present, return llm_risk_level "low".

Required structure:
{ ...the exact schema, shown inline... }
```

The user message wraps the (tail-truncated) transcript in triple quotes:
`Analyse this SaaS support transcript:\n\n"""{prepared}"""`

---

## Iteration 1 — "just ask for the fields"

**Prompt:** a plain instruction listing the fields and asking for JSON.

**Problem:** two failure modes appeared immediately:
1. The model wrapped JSON in ```` ```json ```` markdown fences, breaking `json.loads()`.
2. Occasional one-line preamble ("Here is the analysis:") before the JSON.

**Fix:** added explicit rules — *"JSON only. No preamble, no explanation, no markdown code
fences."* — and, defensively, a parser that strips fences and extracts the first `{...}`
block with a regex before validating (`parse_llm_response`). The prompt discourages it and
the parser handles it regardless.

---

## Iteration 2 — generic, useless rationales

**Problem:** early rationales were too generic to act on:
> "Customer appears dissatisfied and may be at risk of churning."

That tells a retention agent nothing they didn't already know from the risk score.

**Fix:** required the rationale to **cite specific transcript evidence** and capped it at
**30 words** (enforced again in post-processing via `truncate_rationale`). The bar became:

- Reject: *"Customer seems unhappy."*
- Accept: *"Customer stated 'we're evaluating alternatives' and has raised the same API
  integration failure across three tickets in 30 days."*

The `key_signals` array (1–3 short verbatim phrases) was added for the same reason — it
forces the model to ground its judgement in quotes, and those phrases surface directly in
the card's "Full detail" view.

**Observed result on the hero account (CUST-007):**
```json
{
  "sentiment": "negative",
  "churn_intent_detected": true,
  "escalation_language_detected": true,
  "refund_or_cancellation_request": false,
  "key_signals": [
    "evaluating alternatives at this point",
    "raised this issue three times",
    "team has basically stopped using the platform"
  ],
  "llm_risk_level": "high",
  "rationale": "Customer explicitly states they are 'evaluating alternatives' and team adoption has halted, indicating imminent churn risk after repeated unresolved API issues."
}
```

---

## Iteration 3 — schema drift and extra fields

**Problem:** the model occasionally added helpful-but-unwanted fields (e.g. a
`confidence` key) or returned `llm_risk_level: "critical"` (outside the enum).

**Fix:** two layers —
1. Prompt: *"Use exactly the field names specified. No extra fields."* plus the enum values
   shown literally in the required structure.
2. Code: `jsonschema.validate` against a schema with `"additionalProperties": false` and
   strict enums. Anything off-contract is rejected and the call retried; if it still fails,
   a deterministic `LLM_FALLBACK` is returned so the pipeline never crashes.

---

## Iteration 4 — quiet accounts

**Problem:** healthy transcripts ("thanks, can you help us add seats?") sometimes drew a
"medium" risk level because the model over-read politeness friction.

**Fix:** added *"If no risk signals are present, return llm_risk_level 'low'."* Separately,
the pipeline skips the LLM entirely for accounts with **zero structured signals** — there
is nothing for the model to add, and it saves a call.

---

## Reliability features that complement the prompt

| Concern | Mitigation |
|---|---|
| Markdown fences / preamble | Regex extraction of first `{...}` before parsing |
| Invalid JSON / schema drift | `jsonschema` validation + retry (`max_retries=2`) |
| Total failure / API down | Deterministic `LLM_FALLBACK`, pipeline continues |
| Cost & latency | Tail-truncation to ~400 tokens + transcript-hash cache |
| Over-long rationale | 30-word hard cap re-enforced in `truncate_rationale` |

---

## What I'd try next with more time
- **Few-shot examples** in the system prompt (one high, one medium, one low) to tighten
  borderline medium/low calls without raising token cost much.
- **Tool/JSON mode** if/when used, to make schema conformance structural rather than
  prompt-enforced.
- **Rationale style A/B test:** measure whether agents act faster on quote-led rationales
  vs. cause-led rationales.
- **Calibration check:** periodically sample LLM "high" calls against outcomes to catch
  drift as churn language evolves with the product.
