"""OpsPilot dashboard. Run: streamlit run frontend/app.py"""
import os
import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from frontend.api_client import ApiClient, ApiError  # noqa: E402

st.set_page_config(page_title="OpsPilot", layout="wide")
api = ApiClient(token=os.getenv("OPSPILOT_API_TOKEN"))
DEMO = os.getenv("PUBLIC_DEMO", "").lower() == "true"
SESSION_LIMIT = int(os.getenv("DEMO_SESSION_LIMIT", "10"))
EXAMPLES = {
    "HTTP 500 after deployment": "My application started returning HTTP 500 errors after deployment.",
    "Database down": "The database is refusing connections and the app cannot load.",
    "Login failures": "Users cannot log in and get 401 token expired errors.",
}


def show_run(run: dict) -> None:
    result = run["result"]
    cols = st.columns(3)
    cols[0].markdown(f"**Category:** {run['category'] or 'n/a'}")
    cols[1].markdown(f"**Severity:** {run['severity'] or 'n/a'}")
    cols[2].markdown(f"**Escalation:** {result.get('escalation_status', 'n/a').replace('_', ' ')}")
    for warning in result.get("warnings", []):
        st.warning(warning)
    with st.expander("Investigation details"):
        st.markdown("\n".join(f"{i}. {s}" for i, s in enumerate(result.get("steps", []), 1)))
        st.caption("Tools: " + (", ".join(result.get("tools_used", [])) or "none"))
        for item in result.get("tool_results", []):
            st.caption(f"{item['tool']} (simulated)")
            st.json(item["output"])
        for doc in result.get("documents", []):
            st.markdown(f"**{doc['title']}** (`{doc['source']}`)")
            st.text(doc["content"])


def decide(approval_id: str, approved: bool) -> None:
    with st.spinner("Resuming the workflow"):
        api.request("POST", f"approvals/{approval_id}/decision/", timeout=60, json={"approved": approved})
    st.rerun()


def approvals_panel() -> None:
    scope = ""
    if DEMO:  # visitors only see and decide their own requests
        conversation_id = st.session_state.get("conversation_id")
        if not conversation_id:
            st.info("No escalations are waiting for you.")
            return
        scope = f"&conversation={conversation_id}"
    pending = api.request("GET", f"approvals/?status=pending{scope}")["results"]
    unfinished = [a for s in ("approved", "rejected")
                  for a in api.request("GET", f"approvals/?status={s}{scope}")["results"] if not a["completed_at"]]
    if not pending and not unfinished:
        st.info("No escalations are waiting for you.")
    for item in pending:
        with st.container(border=True):
            st.markdown(f"**Escalate because {item['reason']}**")
            st.json(item["proposed_ticket"])
            yes, no = st.columns(2)
            if yes.button("Approve ticket", key=f"y{item['id']}", type="primary"):
                decide(item["id"], True)
            if no.button("Reject", key=f"n{item['id']}"):
                decide(item["id"], False)
    for item in unfinished:
        st.warning(f"A workflow was interrupted after it was {item['status']}.")
        if st.button("Resume workflow", key=f"r{item['id']}"):
            api.request("POST", f"approvals/{item['id']}/resume/", timeout=60)
            st.rerun()


def chat_page() -> None:
    conversation_id = st.session_state.get("conversation_id")
    if conversation_id:
        data = api.request("GET", f"conversations/{conversation_id}/")
        runs = iter(data["investigations"])
        for message in data["messages"]:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
            if message["role"] == "user" and (run := next(runs, None)):
                show_run(run)
    else:
        st.info("Describe a problem, for example: My application returns HTTP 500 after deployment.")
    example = None
    if not conversation_id:
        for column, (label, issue) in zip(st.columns(len(EXAMPLES)), EXAMPLES.items()):
            if column.button(label):
                example = issue
    if text := st.chat_input("Describe the technical problem") or example:
        if DEMO and st.session_state.get("sent", 0) >= SESSION_LIMIT:
            st.error("This demo session has reached its request limit.")
            return
        if len(text.strip()) < 5:
            st.error("Enter at least 5 characters.")
            return
        with st.spinner("Investigating"):
            run = api.request("POST", "issues/", timeout=300,
                              json={"message": text, "conversation_id": conversation_id})
        st.session_state.sent = st.session_state.get("sent", 0) + 1
        st.session_state.conversation_id = run["conversation_id"]
        st.rerun()


st.title("OpsPilot")
st.caption("IT support investigations. Logs and service health are simulated.")
if DEMO:
    st.caption("Public demo: do not enter real or confidential information.")
try:
    with st.sidebar:
        page = st.radio("View", ["Chat", "Approvals", "Tickets"])
        if st.button("New conversation"):
            st.session_state.pop("conversation_id", None)
        history = [] if DEMO else api.request("GET", "conversations/")["results"][:10]
        for item in history:
            if st.button(item["title"][:40], key=item["id"]):
                st.session_state.conversation_id = item["id"]
    if page == "Chat":
        chat_page()
        approvals_panel()
    elif page == "Approvals":
        approvals_panel()
    else:
        if not DEMO:
            tickets = api.request("GET", "tickets/")["results"]
        else:
            tickets = []
            if current := st.session_state.get("conversation_id"):
                runs = api.request("GET", f"conversations/{current}/")["investigations"]
                tickets = [api.request("GET", f"tickets/{r['result']['ticket']['ticket_id']}/")
                           for r in runs if r["result"].get("ticket")]
        if tickets:
            st.dataframe([{k: t[k] for k in ("reference", "status", "severity", "category",
                                             "description", "created_at")} for t in tickets])
        else:
            st.info("No tickets yet. Approved escalations appear here.")
except ApiError as exc:
    st.error(str(exc))
