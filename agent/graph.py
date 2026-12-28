"""LangGraph workflow. Nodes return partial state updates."""
import logging
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import llm, tools

logger = logging.getLogger(__name__)


class AgentState(TypedDict, total=False):
    issue: str
    history: list[str]
    approval_id: str
    rules_only: bool        # demo limit reached: skip the LLM
    category: str
    severity: str
    service: str
    planned_tools: list[str]
    needs_more_info: bool
    ticket_query: int
    documents: list[dict]
    tool_results: list[dict]
    findings: list[str]
    steps: list[str]        # investigation trail shown to the user
    tools_used: list[str]
    warnings: list[str]
    recommendation: str
    actions: list[str]
    sources: list[str]
    escalate: bool
    escalation_reason: str
    escalation_status: str
    ticket: dict
    response: str


def _step(state: AgentState, text: str) -> list[str]:
    return state.get("steps", []) + [text]


def _warn(state: AgentState, text: str) -> list[str]:
    return state.get("warnings", []) + [text]


def intake(state: AgentState) -> dict:
    match = re.search(r"\b(?:OPS-|ticket\s*#?\s*)0*(\d{1,9})\b", state["issue"], re.I)
    update: dict = {"steps": ["Issue received"], "tools_used": [], "warnings": [],
                    "escalation_status": "not_required"}
    if state.get("rules_only"):
        update["warnings"] = ["Daily demo limit reached; this answer is rule-based, not from the LLM."]
    if match:
        update["ticket_query"] = int(match[1])
    return update


def ticket_lookup(state: AgentState) -> dict:
    info = tools.get_ticket_status.invoke({"ticket_id": state["ticket_query"]})
    text = (f"{info['reference']} is {info['status']} (severity {info['severity']})."
            if info["found"] else f"No ticket with number {info['ticket_id']} exists.")
    return {"category": "ticket_status", "tools_used": ["get_ticket_status"],
            "steps": _step(state, "Looked up ticket"), "response": text, "recommendation": text}


def classify(state: AgentState) -> dict:
    warnings = state["warnings"]
    try:
        result = (llm.mock_triage(state["issue"]) if state.get("rules_only")
                  else llm.triage(state["issue"], state.get("history", [])))
    except Exception as exc:  # provider errors must not break the investigation
        logger.warning("Triage failed: %s", type(exc).__name__)
        result = llm.mock_triage(state["issue"])
        warnings = _warn(state, f"LLM triage unavailable ({type(exc).__name__}); used rule-based triage.")
    return {"category": result.category, "severity": result.severity, "service": result.service,
            "planned_tools": list(dict.fromkeys(result.tools)),
            "needs_more_info": result.needs_more_info, "warnings": warnings,
            "steps": _step(state, f"Classified as {result.category}, severity {result.severity}")}


def clarify(state: AgentState) -> dict:
    text = ("I need more detail: which service is affected, the exact error message, "
            "and when did it start?")
    return {"response": text, "recommendation": text, "steps": _step(state, "Asked for details")}


def retrieve(state: AgentState) -> dict:
    query = f"{state['category'].replace('_', ' ')} {state['issue']}"
    try:
        docs = tools.search_knowledge_base.invoke({"query": query})
        warnings = state["warnings"]
    except Exception as exc:
        logger.warning("Retrieval failed: %s", exc)
        docs, warnings = [], _warn(state, f"Knowledge search failed: {exc}")
    return {"documents": docs, "warnings": warnings,
            "tools_used": state["tools_used"] + ["search_knowledge_base"],
            "steps": _step(state, f"Retrieved {len(docs)} documentation chunks")}


def decide(state: AgentState) -> dict:
    planned = state["planned_tools"] if state["service"] in tools.SERVICES else []
    label = ", ".join(planned) or "no diagnostic tool needed"
    return {"planned_tools": planned, "steps": _step(state, f"Next step: {label}")}


def run_tools(state: AgentState) -> dict:
    results, used, warnings = [], list(state["tools_used"]), list(state["warnings"])
    for name in state["planned_tools"]:
        try:
            output = tools.DIAGNOSTIC_TOOLS[name].invoke({"service": state["service"]})
            results.append({"tool": name, "output": output})
            used.append(name)
        except Exception as exc:
            logger.warning("Tool %s failed: %s", name, exc)
            warnings.append(f"Tool {name} failed ({type(exc).__name__}).")
    return {"tool_results": results, "tools_used": used, "warnings": warnings,
            "steps": _step(state, f"Ran {len(results)} diagnostic tool(s)")}


def analyze(state: AgentState) -> dict:
    findings, down = [], False
    for item in state.get("tool_results", []):
        out = item["output"]
        if item["tool"] == "check_service_health":
            down = out["status"] == "down"
            findings.append(f"Simulated health of {out['service']}: {out['status']}.")
        elif out["patterns"]:
            findings.append(f"Log patterns (simulated): {', '.join(out['patterns'])}.")
    docs, warnings = state.get("documents", []), state["warnings"]
    try:
        res = (llm.mock_resolution(docs, findings) if state.get("rules_only")
               else llm.resolve(state["issue"], docs, state.get("tool_results", []), findings))
    except Exception as exc:
        logger.warning("Resolution failed: %s", type(exc).__name__)
        res = llm.mock_resolution(docs, findings)
        warnings = _warn(state, f"LLM unavailable ({type(exc).__name__}); used document-based advice.")
    allowed = {d["source"] for d in docs}  # never show a source that was not retrieved
    asked = re.search(r"escalat|raise a ticket|create a ticket|still (failing|broken|not working)",
                      state["issue"], re.I)
    reasons = [text for condition, text in (
        (state["severity"] == "critical", "severity is critical"),
        (down, f"{state['service']} is reported down"),
        (not docs, "no supporting documentation was found"),
        (bool(asked), "you reported it as unresolved or asked for escalation"),
        (res.needs_escalation and bool(docs), "the evidence is not enough to resolve it"),
    ) if condition]
    return {"findings": findings, "recommendation": res.summary, "actions": res.steps,
            "sources": [s for s in res.cited_sources if s in allowed], "warnings": warnings,
            "escalate": bool(reasons), "escalation_reason": "; ".join(reasons),
            "escalation_status": "pending_approval" if reasons else "not_required",
            "steps": _step(state, "Analysed results")}


def approval(state: AgentState) -> dict:
    # This node restarts from the top on resume, so it must have no side effects.
    decision = interrupt({"approval_id": state["approval_id"], "reason": state["escalation_reason"]})
    status = "approved" if decision.get("approved") else "rejected"
    return {"escalation_status": status, "steps": _step(state, f"Escalation {status} by user")}


def create_ticket(state: AgentState) -> dict:
    ticket = tools.create_support_ticket.invoke({"approval_id": state["approval_id"]})
    return {"ticket": ticket, "tools_used": state["tools_used"] + ["create_support_ticket"],
            "steps": _step(state, f"Created {ticket['reference']}")}


def respond(state: AgentState) -> dict:
    if state.get("response"):
        return {}
    lines = [state["recommendation"], ""]
    lines += [f"{i}. {action}" for i, action in enumerate(state.get("actions", []), 1)]
    if state.get("sources"):
        lines += ["", "Sources: " + ", ".join(state["sources"])]
    if state["escalation_status"] == "approved":
        lines += ["", f"Escalated as {state['ticket']['reference']}."]
    elif state["escalation_status"] == "rejected":
        lines += ["", "Escalation was rejected. No ticket was created."]
    return {"response": "\n".join(lines)}


def build_graph(checkpointer):
    graph = StateGraph(AgentState)
    for node in (intake, ticket_lookup, classify, clarify, retrieve, decide, run_tools,
                 analyze, approval, create_ticket, respond):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "intake")
    graph.add_conditional_edges(
        "intake", lambda s: "ticket_lookup" if "ticket_query" in s else "classify",
        ["ticket_lookup", "classify"])
    graph.add_conditional_edges(
        "classify", lambda s: "clarify" if s["needs_more_info"] else "retrieve", ["clarify", "retrieve"])
    graph.add_edge("retrieve", "decide")
    graph.add_conditional_edges(
        "decide", lambda s: "run_tools" if s["planned_tools"] else "analyze", ["run_tools", "analyze"])
    graph.add_edge("run_tools", "analyze")
    graph.add_conditional_edges(
        "analyze", lambda s: "approval" if s["escalate"] else "respond", ["approval", "respond"])
    graph.add_conditional_edges(
        "approval", lambda s: "create_ticket" if s["escalation_status"] == "approved" else "respond",
        ["create_ticket", "respond"])
    graph.add_edge("create_ticket", "respond")
    for node in ("ticket_lookup", "clarify"):
        graph.add_edge(node, "respond")
    graph.add_edge("respond", END)
    return graph.compile(checkpointer=checkpointer)
