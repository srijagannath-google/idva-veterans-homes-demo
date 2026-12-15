"""Cloud Run Service #1: `idva-a2a` (IAM-authenticated ONLY — NO IAP).

Hosts both Gemini Enterprise custom A2A + A2UI v0.9 agents:
  - /a2a/executive  (IDVA Five-Home Executive — Moment 06 BI Dashboard + Role Simulator)
  - /a2a/care       (IDVA Care Companion — Moments 02 Intake, 04 Weight Watch, 05 VA Binder)

Gemini Enterprise invokes this service using `roles/run.invoker` granted to
`service-PROJECT_NUMBER@gcp-sa-discoveryengine.iam.gserviceaccount.com`.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.agents.care_companion_agent import CareCompanionAgent
from app.agents.executive_agent import ExecutiveAgent
from app.config import get_settings
from app.services.store_service import build_state_store

app = FastAPI(
    title="IDVA Gemini Enterprise A2A + A2UI v0.9 Service",
    version="1.0.0",
    description="IAM-authenticated A2A endpoint serving IDVA Five-Home Executive & Care Companion.",
)


def _get_runtime() -> tuple[Any, ExecutiveAgent, CareCompanionAgent]:
    settings = get_settings()
    store = build_state_store(settings)
    return settings, ExecutiveAgent(settings, store), CareCompanionAgent(settings, store)


def _parse_a2a_jsonrpc(body: dict[str, Any]) -> tuple[str, str, dict[str, Any] | None]:
    """Extract JSON-RPC id, prompt text, and optional A2UI userAction event."""
    rpc_id = str(body.get("id", uuid.uuid4()))
    params = body.get("params") or {}
    message = params.get("message") or body.get("message") or {}
    parts = message.get("parts") or []

    text_chunks: list[str] = []
    action_event: dict[str, Any] | None = None

    for part in parts:
        if not isinstance(part, dict):
            continue
        if part.get("kind") == "text" or "text" in part:
            txt = part.get("text")
            if isinstance(txt, str) and txt.strip():
                text_chunks.append(txt.strip())
        data_obj = part.get("data")
        if isinstance(data_obj, dict):
            if "userAction" in data_obj and isinstance(data_obj["userAction"], dict):
                ua = data_obj["userAction"]
                action_event = {
                    "name": ua.get("name", ""),
                    "context": ua.get("context", {}),
                }
            elif "action" in data_obj and isinstance(data_obj["action"], dict):
                action_event = data_obj["action"]

    # Also accept direct shorthand action payload
    if action_event is None and isinstance(params.get("action"), dict):
        action_event = params["action"]

    return rpc_id, " ".join(text_chunks).strip(), action_event


def _wrap_a2a_response(rpc_id: str, agent_result: dict[str, Any]) -> dict[str, Any]:
    """Wrap summary text + A2UI v0.9 messages into an A2A JSON-RPC 2.0 response."""
    parts: list[dict[str, Any]] = [
        {"kind": "text", "text": agent_result.get("summary_text", "")}
    ]
    for msg in agent_result.get("a2ui_messages", []):
        parts.append(
            {
                "kind": "data",
                "data": msg,
                "metadata": {"mimeType": "application/json+a2ui"},
            }
        )

    return {
        "jsonrpc": "2.0",
        "id": rpc_id,
        "result": {
            "id": str(uuid.uuid4()),
            "status": {"state": "completed"},
            "message": {
                "role": "agent",
                "messageId": str(uuid.uuid4()),
                "parts": parts,
            },
            "metadata": {
                "agent": agent_result.get("agent"),
                "chart_mode": agent_result.get("chart_mode"),
            },
        },
    }


@app.get("/healthz")
def healthz() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": "idva-a2a",
        "mode": settings.demo_mode,
        "story_now": settings.demo_story_now,
    }


@app.get("/a2a/executive/.well-known/agent.json")
@app.get("/a2a/executive/.well-known/agent-card.json")
def executive_agent_card() -> JSONResponse:
    _, exec_agent, _ = _get_runtime()
    return JSONResponse(exec_agent.get_agent_card())


@app.post("/a2a/executive")
async def executive_a2a_rpc(request: Request) -> JSONResponse:
    _, exec_agent, _ = _get_runtime()
    body = await request.json()
    rpc_id, prompt_text, action_event = _parse_a2a_jsonrpc(body)
    ext_header = request.headers.get("X-A2A-Extensions", "")
    client_exts = [e.strip() for e in ext_header.split(",") if e.strip()]
    result = exec_agent.handle_request(
        prompt_text=prompt_text,
        action_event=action_event,
        client_extensions=client_exts,
    )
    return JSONResponse(_wrap_a2a_response(rpc_id, result))


@app.get("/a2a/care/.well-known/agent.json")
@app.get("/a2a/care/.well-known/agent-card.json")
def care_agent_card() -> JSONResponse:
    _, _, care_agent = _get_runtime()
    return JSONResponse(care_agent.get_agent_card())


@app.post("/a2a/care")
async def care_a2a_rpc(request: Request) -> JSONResponse:
    _, _, care_agent = _get_runtime()
    body = await request.json()
    rpc_id, prompt_text, action_event = _parse_a2a_jsonrpc(body)
    ext_header = request.headers.get("X-A2A-Extensions", "")
    client_exts = [e.strip() for e in ext_header.split(",") if e.strip()]
    result = care_agent.handle_request(
        prompt_text=prompt_text,
        action_event=action_event,
        client_extensions=client_exts,
    )
    return JSONResponse(_wrap_a2a_response(rpc_id, result))
