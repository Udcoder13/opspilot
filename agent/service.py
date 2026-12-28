"""Glue between the API, the database and the LangGraph workflow."""
import sqlite3
import threading
import uuid
from datetime import timedelta
from functools import lru_cache

from django.conf import settings
from django.utils import timezone
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from conversations.models import Conversation, InvestigationHistory, Message
from tickets.models import PendingApproval

from .graph import build_graph
from .tools import redact

PUBLIC_KEYS = ("category", "severity", "service", "steps", "tools_used", "documents", "tool_results",
               "findings", "recommendation", "actions", "sources", "warnings", "escalation_status",
               "escalation_reason", "ticket", "response")
_resume_lock = threading.Lock()  # single-process local server


class ConflictError(Exception):
    """The requested transition is not allowed."""


@lru_cache(maxsize=1)
def get_graph():
    connection = sqlite3.connect(settings.CHECKPOINT_DB, check_same_thread=False)
    return build_graph(SqliteSaver(connection))


def _config(run: InvestigationHistory) -> dict:
    return {"configurable": {"thread_id": str(run.id)}}


def _save(run: InvestigationHistory, state: dict) -> None:
    run.category = state.get("category", "")
    run.severity = state.get("severity", "")
    run.result = {k: state[k] for k in PUBLIC_KEYS if k in state}
    run.save()
    run.conversation.save(update_fields=["updated_at"])


def submit_issue(message: str, conversation: Conversation | None = None) -> InvestigationHistory:
    message = redact(message)
    conversation = conversation or Conversation.objects.create(title=message[:80])
    recent = list(conversation.messages.order_by("-created_at", "-id")[:6])
    history = [f"{m.role}: {m.content[:400]}" for m in reversed(recent)]
    Message.objects.create(conversation=conversation, role=Message.Role.USER, content=message)
    run = InvestigationHistory.objects.create(id=uuid.uuid4(), conversation=conversation, issue=message)
    approval_id = str(uuid.uuid4())
    since = timezone.now() - timedelta(days=1)
    limit = settings.DEMO_DAILY_LIMIT
    rules_only = bool(limit) and InvestigationHistory.objects.filter(created_at__gte=since).count() > limit
    state = get_graph().invoke(
        {"issue": message, "history": history, "approval_id": approval_id,
         "rules_only": rules_only}, _config(run))
    reply = state.get("response", "")
    if "__interrupt__" in state:
        PendingApproval.objects.create(
            id=approval_id, investigation=run, reason=state["escalation_reason"],
            proposed_ticket={
                "description": message, "category": state["category"], "severity": state["severity"],
                "findings": " ".join(state.get("findings", [])) or state["recommendation"],
            })
        reply = "\n".join([state["recommendation"], "",
                           *[f"- {a}" for a in state.get("actions", [])], "",
                           f"Escalation needs your approval: {state['escalation_reason']}."])
        state = {**state, "response": reply}
    Message.objects.create(conversation=conversation, role=Message.Role.ASSISTANT, content=reply)
    _save(run, state)
    return run


def decide(approval: PendingApproval, approved: bool, note: str = "") -> InvestigationHistory:
    """Record the decision exactly once, then resume the workflow."""
    changed = PendingApproval.objects.filter(pk=approval.pk, status=PendingApproval.Status.PENDING).update(
        status="approved" if approved else "rejected", note=note, decided_at=timezone.now())
    if not changed:
        raise ConflictError("This request has already been decided.")
    return resume(PendingApproval.objects.get(pk=approval.pk))


def resume(approval: PendingApproval) -> InvestigationHistory:
    """Continue a paused (or failed part-way) workflow using the stored decision."""
    with _resume_lock:
        approval.refresh_from_db()
        if approval.status == PendingApproval.Status.PENDING:
            raise ConflictError("Approve or reject the request before resuming.")
        run = approval.investigation
        if approval.completed_at:
            return run
        graph, config = get_graph(), _config(run)
        snapshot = graph.get_state(config)
        if not snapshot.values:
            raise ConflictError("Saved workflow state is missing; submit the issue again.")
        if snapshot.next:
            waiting = any(task.interrupts for task in snapshot.tasks)
            command = Command(resume={"approved": approval.status == "approved"}) if waiting else None
            state = graph.invoke(command, config)
        else:
            state = snapshot.values
        _save(run, state)
        Message.objects.create(conversation=run.conversation, role="assistant", content=state["response"])
        approval.completed_at = timezone.now()
        approval.save(update_fields=["completed_at"])
        return run
