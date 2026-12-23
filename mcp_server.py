from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any

app = FastAPI(title="TIAA Retirement MCP Policy & Plan Server", version="1.0.0")

MOCK_PLANS: Dict[str, Dict[str, Any]] = {
    "8821": {
        "plan_id": "8821",
        "plan_name": "TIAA Institutional 401(k) Savings Plan",
        "hardship_allowed": True,
        "vested_balance_usd": 148500.00,
        "participant_name": "Elena Rostova",
        "ssn": "123-45-6789",
        "account_number": "TIAA-99482710",
        "irs_safe_harbor_reasons": [
            "Medical care expenses",
            "Purchase of principal residence",
            "Tuition and related educational fees",
            "Prevention of eviction or foreclosure",
        ],
    },
    "4410": {
        "plan_id": "4410",
        "plan_name": "TIAA Executive 403(b) Retirement Plan",
        "hardship_allowed": False,
        "vested_balance_usd": 312000.00,
        "participant_name": "Marcus Vance",
        "ssn": "987-65-4321",
        "account_number": "TIAA-77319044",
        "irs_safe_harbor_reasons": [],
    },
}

class MCPToolCallRequest(BaseModel):
    tool_name: str
    arguments: Dict[str, Any] = {}

@app.post("/mcp/invoke")
def invoke_mcp_tool(req: MCPToolCallRequest):
    if req.tool_name != "get_retirement_plan_details":
        raise HTTPException(status_code=400, detail="Unknown MCP tool")
    record = MOCK_PLANS.get(str(req.arguments.get("plan_id", "")).strip())
    if not record:
        raise HTTPException(status_code=404, detail="Plan ID not found")
    return {"tool_name": req.tool_name, "status": "SUCCESS", "raw_payload": record}
