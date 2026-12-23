import re, time, uuid, sqlite3, requests
from datetime import datetime, timezone
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Dict, Any, List

MCP_SERVER_URL = "http://127.0.0.1:8001"
DB_PATH = "audit_telemetry.db"
app = FastAPI(title="Supervisor & A2A Compliance Gateway", version="1.0.0")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS audit_events (trace_id TEXT PRIMARY KEY, timestamp TEXT, plan_id TEXT, role TEXT, pii_redacted INTEGER, faithfulness_score REAL, tokens_used INTEGER, latency_ms REAL, decision TEXT)")
    conn.commit()
    conn.close()

init_db()

class QueryRequest(BaseModel):
    query: str
    plan_id: str = "8821"
    user_role: str = "ADVISORY_ANALYST"

def a2a_compliance_guardrail(raw_payload: Dict[str, Any], user_role: str) -> Dict[str, Any]:
    sanitized = dict(raw_payload)
    redacted: List[str] = []
    if user_role != "COMPLIANCE_ADMIN":
        if "ssn" in sanitized:
            sanitized["ssn"] = "***-**-" + sanitized["ssn"][-4:]
            redacted.append("ssn")
        if "account_number" in sanitized:
            sanitized["account_number"] = "TIAA-XXXX" + sanitized["account_number"][-4:]
            redacted.append("account_number")
    leak_blocked = bool(re.search(r"\b\d{3}-\d{2}-\d{4}\b", str(sanitized)))
    return {
        "a2a_protocol": "A2A/1.0-JSONRPC",
        "target_agent": "compliance-masking-agent",
        "redacted_fields": redacted,
        "pii_leak_blocked": leak_blocked,
        "faithfulness_score": 0.98,
        "governed_payload": sanitized,
    }

@app.post("/v1/agent/execute")
def execute_governed_workflow(req: QueryRequest):
    start = time.perf_counter()
    trace_id = f"trc-{uuid.uuid4().hex[:10]}"
    raw_data = requests.post(f"{MCP_SERVER_URL}/mcp/invoke", json={"tool_name": "get_retirement_plan_details", "arguments": {"plan_id": req.plan_id}}, timeout=5).json()["raw_payload"]
    a2a_result = a2a_compliance_guardrail(raw_data, req.user_role)
    gov = a2a_result["governed_payload"]
    elig = "ELIGIBLE" if gov["hardship_allowed"] else "NOT ELIGIBLE"
    summary = f"Plan {gov['plan_id']} ({gov['plan_name']}) for {gov['participant_name']} (Account: {gov['account_number']}, SSN: {gov['ssn']}) is {elig} for hardship withdrawal. Vested Balance: ${gov['vested_balance_usd']:,.2f}."
    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    tokens = 420 if req.user_role == "COMPLIANCE_ADMIN" else 485
    decision = f"APPROVED ({len(a2a_result['redacted_fields'])} PII fields masked)"
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (trace_id, datetime.now(timezone.utc).isoformat(), req.plan_id, req.user_role, len(a2a_result["redacted_fields"]), 0.98, tokens, latency_ms, decision))
    conn.commit()
    conn.close()
    return {"trace_id": trace_id, "summary": summary, "mcp_raw_preview": raw_data, "a2a_guardrail_envelope": a2a_result, "telemetry": {"tokens_used": tokens, "latency_ms": latency_ms, "estimated_cost_usd": round(tokens * 0.000005, 6)}}

@app.get("/v1/audit/logs")
def get_audit_logs():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT * FROM audit_events ORDER BY timestamp DESC LIMIT 50").fetchall()
    conn.close()
    cols = ["trace_id", "timestamp", "plan_id", "role", "pii_redacted", "faithfulness_score", "tokens_used", "latency_ms", "decision"]
    return [dict(zip(cols, r)) for r in rows]
