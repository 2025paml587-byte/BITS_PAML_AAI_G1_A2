"""Streamlit operator dashboard for the Role 2 workflow."""

import json
import os
import streamlit as st

from orchestrator.workflow import IncidentWorkflow
from shared.config import AUDIT_LOG_PATH, DATA_DIR

st.set_page_config(page_title="Incident Commander", layout="wide")
st.title("Production Incident Response Assistant")

@st.cache_data
def load_incidents():
    with open(os.path.join(DATA_DIR, "seeded_incidents.json"), encoding="utf-8") as handle:
        return json.load(handle)

if "workflow" not in st.session_state:
    st.session_state.workflow = IncidentWorkflow()
if "state" not in st.session_state:
    st.session_state.state = None

incidents = load_incidents()
selected_id = st.selectbox("Select alert", [x["incident_id"] for x in incidents], format_func=lambda key: f"{key} — {next(i['title'] for i in incidents if i['incident_id'] == key)}")
if st.button("Run diagnosis", type="primary"):
    st.session_state.state = st.session_state.workflow.run_diagnosis(selected_id)

state = st.session_state.state
if state:
    left, right = st.columns([2, 1])
    with left:
        st.subheader("Workflow state")
        st.json(state.model_dump(exclude={"postmortem_md"}))
        st.subheader("Stage trace")
        st.dataframe(st.session_state.workflow.trace, use_container_width=True)
    with right:
        st.metric("Proposed action", state.proposed_action.tool if state.proposed_action else "none")
        st.metric("Confidence", f"{state.confidence:.0%}")
        if state.execution_result.get("status") == "PENDING_APPROVAL":
            approver = st.text_input("Named human approver")
            if st.button("Approve and execute rollback"):
                try:
                    st.session_state.state = st.session_state.workflow.approve_and_execute(state.alert.incident_id, approver)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
    st.subheader("Grounded postmortem")
    st.markdown(state.postmortem_md) if state.postmortem_md else st.info("Generated after the approval decision.")

st.subheader("Guardrail audit viewer")
if os.path.exists(AUDIT_LOG_PATH):
    with open(AUDIT_LOG_PATH, encoding="utf-8") as handle:
        st.dataframe([json.loads(line) for line in handle if line.strip()], use_container_width=True)
else:
    st.caption("No guardrail audit events recorded yet.")
