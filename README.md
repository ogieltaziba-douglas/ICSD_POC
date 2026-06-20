# Customer Signal Detector — SaaS Churn Risk PoC

## Approach
A hybrid AI system for SaaS customer operations teams. It combines rules-based scoring
on structured account signals (billing, CSAT, usage, ticket volume) with LLM sentiment
and intent analysis on support transcripts. Output: a prioritised dashboard with a
quantitative recall scorecard, one evidence-backed rationale sentence, and one
recommended action per account — built to be triaged in seconds, not studied.

## Tools Used
- Python 3.10+ (built and verified on 3.12), Pandas, Streamlit, Plotly
- Anthropic Claude API (`claude-sonnet-4-6`) for transcript analysis
- `jsonschema` for LLM output validation
- Synthetic SaaS dataset (50 accounts, 10 pre-labelled at-risk)

## Key Design Decisions
- **Hybrid scoring:** Rules handle structured signals; the LLM handles unstructured text.
  Composite score = `structured_score * 0.6 + LLM_contribution` (high=40 / medium=20 / low=0),
  capped at 100. Tiers: High ≥ 65, Medium ≥ 35, Low otherwise.
- **Token management:** Transcripts tail-truncated to ~400 tokens (most recent messages
  carry the highest signal). Results cached by transcript hash to eliminate redundant API
  calls on unchanged data.
- **Deterministic output:** Schema-constrained prompting + regex extraction + `jsonschema`
  validation + retry with a safe fallback. The pipeline never crashes on malformed LLM output.
- **Quantitative evaluation:** A pre-labelled `ground_truth_at_risk` column drives a recall
  scorecard in the dashboard header — model performance is measurable, not just visual.
- **Operational design:** One 30-word rationale and one recommended action per account.
  Built for a retention agent, not a data scientist.
- **Heatmap correction (vs. initial spec):** the risk-tier × account-type heatmap colours
  cells by **risk tier** (High=red, Medium=amber, Low=green) rather than by account count.
  Colouring by count made the largest *healthy* bucket render bright red — misleading on a
  risk dashboard. Cell labels still show the account counts.

## Assumptions
- The input CSV is a pre-aggregated customer snapshot (one row per account).
- In production, a nightly ETL pipeline generates this from Zendesk, Stripe, and Salesforce.
- A unified customer ID mapping layer is required in production to join across source systems
  (the silo problem — the real engineering challenge, harder than the AI).
- PII must be anonymised before LLM processing in any production deployment.
- Sentiment scoring should be validated across diverse user communication styles (terse
  technical users, non-native English) before production deployment.

## Setup
1. Clone the repository.
2. Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv venv
   source venv/bin/activate            # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and add your Anthropic API key:
   ```bash
   cp .env.example .env
   # edit .env -> ANTHROPIC_API_KEY=sk-ant-...
   ```
4. (Optional) Regenerate the synthetic dataset:
   ```bash
   python data_generator.py
   ```
5. Run the dashboard (the virtual environment must be active — see below):
   ```bash
   streamlit run app.py
   ```
   Opens at http://localhost:8501. Upload `data/synthetic_customers.csv` and click
   **Run Analysis**.

> **Run it from the venv.** If you open a new terminal, re-activate first
> (`source venv/bin/activate`) — otherwise a bare `streamlit run app.py` may use a
> system-wide Streamlit that lacks this project's dependencies and fails with
> `ModuleNotFoundError: No module named 'anthropic'`. To skip activation, call the venv
> binary directly: `./venv/bin/streamlit run app.py`.

> A pre-computed `data/llm_cache.json` is included, so the dashboard returns results
> instantly with no live API calls on the bundled dataset.

## Example Input

**Raw CSV row (one account — the hero customer):**
```csv
customer_id,company_name,account_tier,mrr_usd,days_since_last_payment,plan_changed_to_lower,seat_count_reduced,csat_score,nps_score,ticket_count_30d,feature_adoption_pct,last_login_days_ago,transcript,ground_truth_at_risk
CUST-007,Meridian Analytics,Pro,2500,47,True,False,1.7,4,6,18,19,"We've raised this API integration issue three times now and it still isn't fixed. Honestly, we're evaluating alternatives at this point. The team has basically stopped using the platform while we wait.",True
```

**Parsed LLM output for the above account (schema-validated JSON):**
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

**Final dashboard output for this account:**
- Risk tier: **High** | Composite score: **100/100**
- Signals: `Late payment (47 days)` · `Plan downgrade` · `Very low CSAT (1.7)` · `High ticket volume (6 in 30d)`
- Rationale: *Customer explicitly states they are 'evaluating alternatives' and team adoption has halted, indicating imminent churn risk after repeated unresolved API issues.*
- Action: **Escalate to Senior CSM today — customer has expressed intent to cancel or requested contract discussion.**

## Measured Performance (bundled dataset)
- **Recall: 10/10 ground-truth at-risk accounts surfaced — 100%**
- Precision: 100% (0 false positives); Recall: 100% (0 false negatives).
- Visible tier distribution: High 10 / Medium 15 / Low 25
- MRR flagged as High-risk: £26,529

## Repository Layout
```
icsd-poc/
├── app.py              # Streamlit dashboard
├── pipeline.py         # End-to-end analysis orchestrator
├── scorer.py           # Layer 1: rules-based structured scoring
├── llm_analyzer.py     # Layer 2: Claude transcript analysis + composite scoring
├── schema.py           # LLM output JSON contract + fallback
├── evaluator.py        # Recall / confusion-matrix scorecard
├── data_generator.py   # Synthetic SaaS dataset generator
├── data/
│   ├── synthetic_customers.csv
│   └── llm_cache.json
├── requirements.txt
├── .env.example
├── README.md
└── PROMPTS.md
```

## Data Isolation — the production challenge
Each source system uses a different customer identifier (Zendesk `organization_id`,
Stripe `cus_…`, Salesforce 18-char Account ID, CSAT tools by email). The PoC assumes a
unified `customer_id` has already been established. In production this requires a master
ID mapping layer (CRM or Customer Data Platform) feeding a nightly ETL that produces the
aggregated snapshot this app consumes.

## Note on Privacy & Production
Synthetic data avoids GDPR for this PoC. In production, PII in transcripts (names, emails,
company names) must be anonymised before any external LLM call, with data-residency
considerations for US-based APIs.
