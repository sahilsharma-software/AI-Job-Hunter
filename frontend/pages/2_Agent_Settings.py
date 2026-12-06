import streamlit as st
from services.api_client import (
    APIError,
    get_my_candidate,
    get_agent_settings,
    create_agent_settings,
    update_agent_settings,
)
st.set_page_config(
    page_title="Agent Settings | AI Job Hunter",
    page_icon="⚙️",
    layout="wide",
)
st.title("⚙️ Agent Settings")
st.caption("Configure how your AI Job Hunter discovers and evaluates jobs.")
token = st.session_state.get("token")
if not token:
    st.warning("Please log in to access Agent Settings.")
    st.stop()
# Load candidate profile
try:
    candidate = get_my_candidate(token)
except APIError as exc:
    if str(exc).startswith("404:"):
        st.warning("Create your candidate profile before configuring Agent Settings.")
    else:
        st.error(f"Unable to load candidate profile: {exc}")
    st.stop()
candidate_id = candidate["id"]
# Load existing settings
settings = None
try:
    settings = get_agent_settings(token, candidate_id)
except APIError as exc:
    if not str(exc).startswith("404:"):
        st.error(f"Unable to load Agent Settings: {exc}")
        st.stop()
is_new = settings is None
if is_new:
    st.info("Your Agent Settings have not been configured yet.")
else:
    st.success("Your existing Agent Settings are loaded.")
st.divider()
st.subheader("Application Preferences")
st.write(
    "Control your daily application limit and the minimum job match "
    "score required for matching results."
)
# Final submission remains under candidate control.
st.checkbox(
    "Automatic final application submission",
    value=False,
    disabled=True,
)
st.caption(
    "Disabled for safety. The agent can assist with job discovery, "
    "matching and approved form filling, but you remain in control "
    "of final application submission."
)
# Preserve existing source values if additional source families exist.
source_options = ["manual", "freehire"]
if settings:
    for source in settings.get("allowed_job_sources", []):
        if source not in source_options:
            source_options.append(source)
with st.form("agent_settings_form"):
    st.markdown("### Daily Application Limit")
    daily_limit = st.number_input(
        "Maximum applications per day",
        min_value=1,
        max_value=50,
        value=int(settings["daily_application_limit"]) if settings else 5,
        step=1,
        help="Choose how many applications you want to manage per day.",
    )
    st.markdown("### Job Matching")
    minimum_score = st.slider(
        "Minimum Match Score (%)",
        min_value=0.0,
        max_value=100.0,
        value=float(settings["minimum_match_score"]) if settings else 75.0,
        step=1.0,
        help="Jobs below this score will not appear in matching results.",
    )
    st.markdown("### Job Sources")
    selected_sources = st.multiselect(
        "Allowed Job Sources",
        options=source_options,
        default=settings.get("allowed_job_sources", []) if settings else [],
        format_func=lambda source: {
            "manual": "Manual Jobs",
            "freehire": "FreeHire Jobs (all supported source families)",
        }.get(source, source),
        help=(
            "Choose which job source families are allowed for matching. "
            "Selecting no source means no source is allowed."
        ),
    )
    st.markdown("### AI Answer Approval")
    require_approval = st.checkbox(
        "Require approval for unknown application questions",
        value=(
            settings["require_approval_for_unknown_questions"]
            if settings
            else True
        ),
        help=(
            "When enabled, answers to questions without reliable "
            "candidate information require your approval."
        ),
    )
    submitted = st.form_submit_button(
        "Save Agent Settings",
        use_container_width=True,
    )
if submitted:
    settings_data = {
        "auto_submit_enabled": False,
        "daily_application_limit": int(daily_limit),
        "minimum_match_score": float(minimum_score),
        "require_approval_for_unknown_questions": require_approval,
        "allowed_job_sources": selected_sources,
    }
    try:
        if is_new:
            settings_data["candidate_id"] = candidate_id
            create_agent_settings(
                token,
                settings_data,
            )
            st.success("Agent Settings created successfully!")
        else:
            update_agent_settings(
                token,
                candidate_id,
                settings_data,
            )
            st.success("Agent Settings updated successfully!")
        st.rerun()
    except APIError as exc:
        st.error(f"Unable to save Agent Settings: {exc}")
st.divider()
st.subheader("Current Configuration")
if settings:
    col1, col2, col3 = st.columns(3)
    col1.metric(
        "Daily Application Limit",
        settings["daily_application_limit"],
    )
    col2.metric(
        "Minimum Match Score",
        f'{settings["minimum_match_score"]:.0f}%',
    )
    col3.metric(
        "Allowed Sources",
        len(settings["allowed_job_sources"]),
    )
    st.write("**Selected Sources:**")
    if settings["allowed_job_sources"]:
        for source in settings["allowed_job_sources"]:
            st.write(f"- {source}")
    else:
        st.info("No job sources are currently allowed.")
    st.write(
        "**Unknown Question Approval:**",
        "Required"
        if settings["require_approval_for_unknown_questions"]
        else "Not required",
    )
    st.write(
        "**Automatic Final Submission:** Disabled"
    )
else:
    st.info("Save your settings to see your current configuration here.")
