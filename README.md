# OpsPilot: agentic IT support assistant

Support engineers lose time gathering the same evidence for every incident. OpsPilot classifies an issue, retrieves troubleshooting documents (RAG), inspects synthetic logs and simulated service health, recommends a fix and, with human approval, opens a ticket.

**All logs and health data are simulated.** Setup: [docs/RUN_PROJECT.md](docs/RUN_PROJECT.md). Your to-do list: [USER_ACTION_REQUIRED.md](USER_ACTION_REQUIRED.md).

## Features
Stateful LangGraph workflow with conditional routing; ChromaDB retrieval with source checking; five typed tools; approval interrupt persisted in SQLite; DRF API with OpenAPI docs; Streamlit dashboard; offline mock mode.

## Stack
Python 3.12, Django 5.2, DRF, drf-spectacular, LangGraph, LangChain, Gemini (optional), sentence-transformers, ChromaDB, Streamlit, SQLite, Pytest.

## Structure
    config/          settings, URLs
    core/            errors, permission, health
    conversations/   conversations, messages, investigation history
    tickets/         approvals, tickets
    agent/           graph, service, tools, LLM, agent API
    knowledge_base/  documents, RAG, index command
    frontend/        Streamlit app and API client
    data/            sample logs and health states
    tests/, docs/

## Quick start (after install)
    python manage.py migrate
    python manage.py index_knowledge_base
    python manage.py runserver
    streamlit run frontend/app.py      # second terminal

API docs: http://127.0.0.1:8000/api/docs/ and /api/redoc/. Tests: `pytest`. Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Screenshots
None yet. Add chat, approval and ticket views to `docs/screenshots/` after your first run.

## Verification status
27 tests pass in mock mode with hash embeddings on Linux. **Not yet run:** the live Gemini call, the sentence-transformers model, and any command on Windows.

## Limitations and future work
Single-process local demo; no user accounts; four fixed services; small knowledge base; keyword-based mock mode; no streaming. Next: authentication, PostgreSQL, retrieval evaluation set, real monitoring adapters.
