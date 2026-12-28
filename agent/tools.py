"""Safe, simulated diagnostic tools. None of them runs commands or touches real systems."""
import json
import re
from typing import Literal

from django.conf import settings
from langchain_core.tools import tool

from knowledge_base import rag
from tickets import services

Service = Literal["web-app", "payments-api", "auth-service", "database"]
SERVICES: tuple[str, ...] = Service.__args__

PATTERNS = {
    "HTTP 500": r"status=500|Internal Server Error",
    "Missing configuration key": r"KeyError",
    "Database connection": r"connection refused|too many connections|OperationalError",
    "Timeout": r"timed? ?out",
    "Authentication": r"401|403|token expired",
    "Memory": r"OutOfMemory|MemoryError",
}
SECRET = re.compile(r"(?i)\b(password|passwd|secret|token|api[_-]?key)(\s*[=:]\s*)[^\s,;)]+|AIza[\w-]{20,}")


def redact(text: str) -> str:
    """Mask credentials before text is stored or sent to an LLM."""
    return SECRET.sub(lambda m: f"{m[1]}{m[2]}[REDACTED]" if m[1] else "[REDACTED]", text)


@tool
def analyze_application_logs(service: Service) -> dict:
    """Scan the synthetic log of a service for known error patterns."""
    path = settings.DATA_DIR / "logs" / f"{service}.log"
    lines = path.read_text(encoding="utf-8").splitlines()
    patterns = {name: sum(bool(re.search(rx, ln, re.I)) for ln in lines) for name, rx in PATTERNS.items()}
    errors = [redact(ln) for ln in lines if " ERROR " in ln or " WARN " in ln]
    return {"service": service, "simulated": True,
            "patterns": {k: v for k, v in patterns.items() if v}, "recent_errors": errors[-5:]}


@tool
def check_service_health(service: Service) -> dict:
    """Return the SIMULATED health of a service."""
    states = json.loads((settings.DATA_DIR / "service_health.json").read_text(encoding="utf-8"))
    return {"service": service, "simulated": True, **states[service]}


@tool
def search_knowledge_base(query: str) -> list[dict]:
    """Search indexed troubleshooting documents."""
    return rag.search(query)


@tool
def create_support_ticket(approval_id: str) -> dict:
    """Create a ticket. Only works for a human-approved request; never offered to the LLM."""
    ticket = services.create_ticket(approval_id)
    return {"ticket_id": ticket.pk, "reference": ticket.reference, "status": ticket.status}


@tool
def get_ticket_status(ticket_id: int) -> dict:
    """Look up an existing ticket."""
    ticket = services.find_ticket(ticket_id)
    if ticket is None:
        return {"found": False, "ticket_id": ticket_id}
    return {"found": True, "ticket_id": ticket.pk, "reference": ticket.reference,
            "status": ticket.status, "severity": ticket.severity}


DIAGNOSTIC_TOOLS = {t.name: t for t in (analyze_application_logs, check_service_health)}
