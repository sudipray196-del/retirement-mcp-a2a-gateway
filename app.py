import requests, pandas as pd, streamlit as st

ORCHESTRATOR_URL = "http://127.0.0.1:8000"
st.set_page_config(page_title="Governed Retirement MCP + A2A Gateway", layout="wide")
st.title("Governed Retirement Agentic Gateway (MCP + A2A)")

tab1, tab2 = st.tabs(["Live Agent Trace", "Governance & FinOps Audit Log"])

with tab1:
    c1, c2, c3 = st.columns([2, 1, 1])
    query = c1.text_input("Supervisor Prompt", value="Check 401(k) hardship withdrawal eligibility.")
    plan_id = c2.selectbox("Retirement Plan ID", options=["8821", "4410"])
    user_role = c3.selectbox("Caller RBAC Role", options=["ADVISORY_ANALYST", "COMPLIANCE_ADMIN"])
    if st.button("Execute Governed Workflow", type="primary"):
        try:
            data = requests.post(f"{ORCHESTRATOR_URL}/v1/agent/execute", json={"query": query, "plan_id": plan_id, "user_role": user_role}, timeout=5).json()
            st.success(f"Trace: {data['trace_id']} | Latency: {data['telemetry']['latency_ms']} ms | Tokens: {data['telemetry']['tokens_used']}")
            st.info(data["summary"])
            left, right = st.columns(2)
            left.subheader("1. Raw MCP Payload")
            left.json(data["mcp_raw_preview"])
            right.subheader("2. Post-A2A Masking Envelope")
            right.json(data["a2a_guardrail_envelope"])
        except Exception as e:
            st.error(f"Start mcp_server.py (:8001) and orchestrator.py (:8000) first. Error: {e}")

with tab2:
    if st.button("Refresh Audit Log"):
        st.rerun()
    try:
        logs = requests.get(f"{ORCHESTRATOR_URL}/v1/audit/logs", timeout=5).json()
        if logs:
            st.dataframe(pd.DataFrame(logs), use_container_width=True)
        else:
            st.info("No audit events logged yet.")
    except Exception as e:
        st.warning(f"Waiting for Orchestrator API: {e}")
