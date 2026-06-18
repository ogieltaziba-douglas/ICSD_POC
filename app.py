import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import io
from pipeline import run_analysis
from evaluator import calculate_recall_scorecard

st.set_page_config(page_title="Customer Signal Detector", layout="wide")

# ---------- Sidebar ----------
with st.sidebar:
    st.title("Customer Signal Detector")
    st.caption("SaaS churn risk — AI-assisted")
    uploaded_file = st.file_uploader("Upload customer CSV", type=["csv"])
    risk_filter = st.multiselect(
        "Show tiers", ["High", "Medium", "Low"], default=["High", "Medium"]
    )
    run_button = st.button("Run Analysis", type="primary")

# ---------- Session state — persist results across re-runs ----------
# [REVISED] Without session_state the dashboard disappears on every user interaction
# because Streamlit re-runs the full script. Storing results in session_state ensures
# the dashboard remains visible when the user changes filters or expands cards.
if run_button and uploaded_file:
    with st.spinner("Running analysis..."):
        df = pd.read_csv(io.BytesIO(uploaded_file.read()))
        st.session_state["results_df"] = run_analysis(df)
        st.session_state["analysis_complete"] = True

# ---------- Main panel ----------
if st.session_state.get("analysis_complete"):
    results_df = st.session_state["results_df"]
    scorecard = calculate_recall_scorecard(results_df)

    # --- Recall scorecard banner ---
    recall_color = "normal" if scorecard["recall"] >= 0.8 else "inverse"
    st.success(
        f"**Model performance:** {scorecard['summary']} | "
        f"Precision: {scorecard['precision'] * 100:.0f}% | "
        f"False negatives (missed at-risk): {scorecard['false_negatives']}"
    )

    # --- Summary metrics ---
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total accounts", len(results_df))
    c2.metric("High risk", len(results_df[results_df["risk_tier"] == "High"]))
    c3.metric("Medium risk", len(results_df[results_df["risk_tier"] == "Medium"]))
    c4.metric("Avg risk score", f"{results_df['composite_score'].mean():.0f}/100")
    c5.metric(
        "MRR at risk",
        f"£{results_df[results_df['risk_tier'] == 'High']['mrr_usd'].sum():,.0f}"
    )

    # --- Visualisation: two panels ---
    col_chart1, col_chart2 = st.columns(2)

    with col_chart1:
        # Bubble scatter — CSAT vs risk score, sized by MRR
        fig_scatter = px.scatter(
            results_df,
            x="csat_score", y="composite_score",
            color="risk_tier", size="mrr_usd",
            color_discrete_map={"High": "#E24B4A", "Medium": "#EF9F27", "Low": "#1D9E75"},
            hover_data=["company_name", "account_tier", "rationale"],
            title="CSAT vs risk score (bubble = MRR)",
            labels={"csat_score": "CSAT (1–5)", "composite_score": "Risk Score (0–100)"}
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

    with col_chart2:
        # [NEW] Risk tier heatmap tile grid — account count by tier × account type.
        # [DEVIATION FROM GUIDE app.py] The guide coloured cells by account *count*,
        # which made the largest (healthy) Low-risk bucket render bright red — the
        # colour ops teams read as danger. Here the cell colour reflects the RISK TIER
        # instead (High=red, Medium=amber, Low=green), so red always means high risk and
        # matches the rest of the dashboard. The account count is kept as the cell label.
        # High row is placed on top. (Documented as a deliberate correction.)
        acct_order = ["Enterprise", "Pro", "Starter"]
        heatmap_data = (
            results_df.groupby(["risk_tier", "account_tier"])
            .size()
            .reset_index(name="count")
        )
        pivot = (
            heatmap_data.pivot(index="risk_tier", columns="account_tier", values="count")
            .reindex(index=["High", "Medium", "Low"], columns=acct_order)
            .fillna(0)
            .astype(int)
        )
        # Plotly maps y[0] to the bottom, so list tiers bottom -> top to put High on top.
        y_tiers = ["Low", "Medium", "High"]
        tier_color_value = {"Low": 0.0, "Medium": 0.5, "High": 1.0}
        z_color = [[tier_color_value[t]] * len(acct_order) for t in y_tiers]
        counts_text = [pivot.loc[t, acct_order].tolist() for t in y_tiers]

        fig_heatmap = go.Figure(
            data=go.Heatmap(
                z=z_color,
                x=acct_order,
                y=y_tiers,
                zmin=0, zmax=1,
                colorscale=[[0, "#1D9E75"], [0.5, "#EF9F27"], [1.0, "#E24B4A"]],
                text=counts_text,
                texttemplate="%{text}",
                textfont={"size": 16, "color": "white"},
                showscale=False,
                hovertemplate="Risk tier: %{y}<br>Account tier: %{x}<br>Accounts: %{text}<extra></extra>",
            )
        )
        fig_heatmap.update_layout(
            title="Account count by risk tier × account type",
            xaxis_title="Account tier",
            yaxis_title="Risk tier",
            yaxis={"categoryorder": "array", "categoryarray": y_tiers},
        )
        st.plotly_chart(fig_heatmap, use_container_width=True)

    # --- Customer cards — filtered, scannable, one action each ---
    filtered_df = results_df[results_df["risk_tier"].isin(risk_filter)]
    st.subheader(f"Flagged accounts ({len(filtered_df)})")

    tier_icon = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}

    for _, row in filtered_df.iterrows():
        icon = tier_icon.get(row["risk_tier"], "⚪")
        # Flag false positives inline so the team knows the model over-flagged
        gt_label = ""
        if row.get("ground_truth_at_risk") == False and row["risk_tier"] == "High":
            gt_label = " ⚠️ *FP — not in ground truth*"

        with st.container():
            col_a, col_b = st.columns([3, 1])
            with col_a:
                st.markdown(
                    f"### {icon} {row['company_name']} — {row['account_tier']} "
                    f"| £{row['mrr_usd']:,}/mo{gt_label}"
                )
                signals = row["triggered_signals"] if isinstance(row["triggered_signals"], list) else []
                if signals:
                    st.markdown(" · ".join([f"`{s}`" for s in signals[:3]]))
                st.markdown(f"*{row['rationale']}*")
                st.markdown(f"**Action:** {row['recommended_action']}")
            with col_b:
                st.metric("Risk score", f"{row['composite_score']}/100")

            with st.expander("Full detail"):
                kw = row["key_signals"] if isinstance(row["key_signals"], list) else []
                st.markdown(f"**Transcript signals:** {', '.join(kw) if kw else 'None detected'}")
                st.markdown(
                    f"**Sentiment:** {row['sentiment']} | "
                    f"**Churn intent:** {'Yes' if row['churn_intent_detected'] else 'No'} | "
                    f"**Escalation:** {'Yes' if row['escalation_language_detected'] else 'No'}"
                )
                st.markdown(
                    f"**CSAT:** {row['csat_score']} | "
                    f"**Days since payment:** {row['days_since_last_payment']} | "
                    f"**Tickets (30d):** {row['ticket_count_30d']} | "
                    f"**Feature adoption:** {row['feature_adoption_pct']}%"
                )
                transcript_preview = str(row.get("transcript", ""))
                st.text(transcript_preview[:400] + ("..." if len(transcript_preview) > 400 else ""))

            st.divider()

else:
    st.info("Upload a customer CSV and click Run Analysis to begin.")
