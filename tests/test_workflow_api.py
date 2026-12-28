import pytest

from agent import llm, service, tools
from conversations.api import ConversationSerializer
from tickets.models import PendingApproval, SupportTicket

pytestmark = pytest.mark.django_db
HTTP_500 = "My application started returning HTTP 500 errors after deployment."
DB_DOWN = "The database is refusing connections and the app cannot load."


def submit(client, message, **extra):
    response = client.post("/api/issues/", {"message": message, **extra}, format="json")
    assert response.status_code == 201, response.data
    return response.data


def decide(client, approval_id, approved):
    return client.post(f"/api/approvals/{approval_id}/decision/", {"approved": approved}, format="json")


def test_resolved_without_escalation(client):
    run = submit(client, HTTP_500)
    result = run["result"]
    assert run["category"] == "http_500" and run["approval_id"] is None
    assert result["sources"] == ["http_500_errors.md"]
    assert "check_service_health" in result["tools_used"] and result["actions"]


def test_approval_creates_exactly_one_ticket(client):
    run = submit(client, DB_DOWN)
    assert run["result"]["escalation_status"] == "pending_approval"
    assert SupportTicket.objects.count() == 0
    assert client.get("/api/approvals/?status=pending").data["count"] == 1
    done = decide(client, run["approval_id"], True)
    assert done.status_code == 200 and done.data["result"]["ticket"]["reference"]
    ticket = SupportTicket.objects.get()
    assert str(ticket) == f"{ticket.reference} (open)"
    assert decide(client, run["approval_id"], True).status_code == 409
    assert client.post(f"/api/approvals/{run['approval_id']}/resume/").status_code == 200
    assert SupportTicket.objects.count() == 1
    assert client.get(f"/api/tickets/{ticket.pk}/").data["severity"] == "high"
    status = submit(client, f"What is the status of {ticket.reference}?")
    assert status["result"]["tools_used"] == ["get_ticket_status"]


def test_rejection_creates_no_ticket(client):
    run = submit(client, DB_DOWN)
    done = decide(client, run["approval_id"], False)
    assert done.data["result"]["escalation_status"] == "rejected"
    assert SupportTicket.objects.count() == 0


def test_interrupted_resume_can_be_retried(client, monkeypatch):
    run = submit(client, DB_DOWN)
    from tickets import services

    real = services.create_ticket
    def boom(_):
        raise OSError("disk problem")
    monkeypatch.setattr(services, "create_ticket", boom)
    approval = PendingApproval.objects.get(pk=run["approval_id"])
    with pytest.raises(OSError):
        service.decide(approval, True)
    monkeypatch.setattr(services, "create_ticket", real)
    response = client.post(f"/api/approvals/{approval.pk}/resume/")
    assert response.status_code == 200 and SupportTicket.objects.count() == 1


def test_ticket_needs_approval(client):
    run = submit(client, DB_DOWN)
    with pytest.raises(PermissionError):
        tools.create_support_ticket.invoke({"approval_id": run["approval_id"]})
    assert client.post(f"/api/approvals/{run['approval_id']}/resume/").status_code == 409


def test_vague_issue_asks_for_detail(client):
    result = submit(client, "it is broken")["result"]
    assert "more detail" in result["response"] and "documents" not in result


def test_failed_tool_and_llm_are_handled(client, monkeypatch, settings):
    settings.LLM_PROVIDER, settings.GOOGLE_API_KEY = "gemini", ""
    settings.DATA_DIR = settings.BASE_DIR / "missing"
    warnings = submit(client, HTTP_500)["result"]["warnings"]
    assert any("LLM" in w for w in warnings) and any("Tool" in w for w in warnings)


def test_llm_cannot_cite_unretrieved_source(client, monkeypatch):
    monkeypatch.setattr(llm, "resolve", lambda *a: llm.Resolution(
        summary="x", steps=["y"], cited_sources=["invented.md"]))
    assert submit(client, HTTP_500)["result"]["sources"] == []


def test_conversation_history_and_serializer(client):
    first = submit(client, HTTP_500)
    submit(client, "Login fails with 401 token expired", conversation_id=first["conversation_id"])
    detail = client.get(f"/api/conversations/{first['conversation_id']}/").data
    assert len(detail["messages"]) == 4 and len(detail["investigations"]) == 2
    assert set(ConversationSerializer().fields) == {"id", "title", "created_at", "updated_at"}


def test_validation_error_format(client):
    response = client.post("/api/issues/", {"message": "x"}, format="json")
    assert response.status_code == 400 and "message" in response.data["error"]["details"]


def test_token_protection(client, settings):
    settings.API_TOKEN = "t0ken"
    assert client.get("/api/tickets/").status_code == 403
    assert client.get("/api/tickets/", HTTP_X_API_TOKEN="t0ken").status_code == 200


@pytest.mark.parametrize("url", ["/api/health/", "/api/agent/status/", "/api/schema/",
                                 "/api/docs/", "/api/redoc/", "/api/conversations/"])
def test_get_endpoints(client, url):
    assert client.get(url).status_code == 200


def test_demo_limit_skips_llm(client, monkeypatch, settings):
    settings.DEMO_DAILY_LIMIT = 1
    calls = []
    monkeypatch.setattr(llm, "triage", lambda issue, history: calls.append(1) or llm.mock_triage(issue))
    submit(client, HTTP_500)
    result = submit(client, HTTP_500)["result"]
    assert len(calls) == 1 and "Daily demo limit" in result["warnings"][0]


def test_approvals_filter_by_conversation(client):
    mine, other = submit(client, DB_DOWN), submit(client, DB_DOWN)
    found = client.get(f"/api/approvals/?conversation={mine['conversation_id']}").data
    assert [a["id"] for a in found["results"]] == [mine["approval_id"]] and other["approval_id"]
    assert client.get("/api/approvals/?conversation=bad").data["count"] == 0
