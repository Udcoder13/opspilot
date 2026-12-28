import os

import pytest

from agent import llm, tools
from knowledge_base import rag


def test_log_analysis_finds_patterns():
    out = tools.analyze_application_logs.invoke({"service": "web-app"})
    assert out["patterns"]["HTTP 500"] == 2 and "Missing configuration key" in out["patterns"]


def test_logs_are_redacted():
    out = tools.analyze_application_logs.invoke({"service": "database"})
    assert "demo-secret" not in str(out) and "[REDACTED]" in str(out)


def test_tool_rejects_unknown_service():
    with pytest.raises(ValueError):
        tools.analyze_application_logs.invoke({"service": "../../.env"})


def test_health_is_marked_simulated():
    out = tools.check_service_health.invoke({"service": "database"})
    assert out["status"] == "down" and out["simulated"]


def test_retrieval_finds_right_document():
    assert rag.search("HTTP 500 internal server error after deployment")[0]["source"] == "http_500_errors.md"


def test_retrieval_drops_irrelevant_text():
    assert rag.search("zzzz qqqq wwww") == []


def test_gemini_without_key_is_reported(settings):
    settings.LLM_PROVIDER, settings.GOOGLE_API_KEY = "gemini", ""
    assert "GOOGLE_API_KEY" in llm.provider_problem()


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("RUN_INTEGRATION") != "1", reason="needs a real key")
def test_live_gemini_triage(settings):
    settings.LLM_PROVIDER = "gemini"
    assert llm.triage("HTTP 500 after deployment on web-app", []).category
