
import streamlit as st

from services.api_client import (
    APIError,
    get_my_candidate,
    create_candidate,
    get_jobs,
    get_matching,
    get_agent_settings,
    get_applications,
)


st.set_page_config(
    page_title="Dashboard | AI Job Hunter",
    page_icon="🎯",
    layout="wide",
)


st.title("AI Job Hunter Dashboard")
st.caption("Your personal job discovery and application workspace")


# --------------------------------------------------
# AUTHENTICATION CHECK
# --------------------------------------------------

token = st.session_state.get("token")

if not token:
    st.warning("Please log in to access your dashboard.")
    st.stop()


# --------------------------------------------------
# LOAD CANDIDATE PROFILE
# --------------------------------------------------

try:
    candidate = get_my_candidate(token)

except APIError as exc:

    if exc.status_code == 401:
        st.session_state.token = None
        st.session_state.user = None
        st.warning("Your session has expired. Please log in again.")
        st.stop()

    elif exc.status_code == 404:

        st.warning("Your candidate profile has not been created yet.")

        st.subheader("Create Your Candidate Profile")

        st.write(
            "Complete your profile to unlock personalized job matching "
            "and application tracking."
        )

        current_user = st.session_state.get("user") or {}

        with st.form("candidate_profile_form"):

            st.markdown("### Personal Information")

            full_name = st.text_input("Full Name")

            email = st.text_input(
                "Email",
                value=current_user.get("email", ""),
            )

            phone = st.text_input("Phone Number")

            st.markdown("### Education")

            education = st.text_input("Education")

            university = st.text_input("University")

            graduation_year = st.number_input(
                "Graduation Year",
                min_value=2020,
                max_value=2040,
                value=2027,
                step=1,
            )

            cgpa = st.text_input("CGPA")

            st.markdown("### Professional Information")

            experience_years = st.number_input(
                "Experience (Years)",
                min_value=0,
                max_value=50,
                value=0,
                step=1,
            )

            skills_input = st.text_input(
                "Skills",
                placeholder="Python, C++, FastAPI, PostgreSQL",
            )

            roles_input = st.text_input(
                "Preferred Job Roles",
                placeholder="Python Backend Developer, AI Engineer",
            )

            locations_input = st.text_input(
                "Preferred Locations",
                placeholder="Bangalore, Mohali, Hyderabad",
            )

            submitted = st.form_submit_button(
                "Create My Profile",
                use_container_width=True,
            )

        if submitted:

            if not full_name.strip() or not education.strip():
                st.error("Full Name and Education are required.")

            else:

                candidate_data = {
                    "full_name": full_name.strip(),
                    "email": email.strip() or None,
                    "phone": phone.strip() or None,
                    "education": education.strip(),
                    "university": university.strip() or None,
                    "graduation_year": int(graduation_year),
                    "cgpa": cgpa.strip() or None,
                    "experience_years": int(experience_years),
                    "skills": [
                        item.strip()
                        for item in skills_input.split(",")
                        if item.strip()
                    ],
                    "preferred_roles": [
                        item.strip()
                        for item in roles_input.split(",")
                        if item.strip()
                    ],
                    "preferred_locations": [
                        item.strip()
                        for item in locations_input.split(",")
                        if item.strip()
                    ],
                }

                try:
                    create_candidate(token, candidate_data)

                    st.success("Candidate profile created successfully!")
                    st.rerun()

                except APIError as create_error:

                    if create_error.status_code == 401:
                        st.session_state.token = None
                        st.session_state.user = None
                        st.warning(
                            "Your session has expired. Please log in again."
                        )
                        st.stop()

                    st.error(
                        f"Unable to create candidate profile: {create_error}"
                    )

        st.stop()

    else:
        st.error(f"Unable to load candidate profile: {exc}")
        st.stop()


candidate_id = candidate["id"]


# --------------------------------------------------
# CANDIDATE OVERVIEW
# --------------------------------------------------

st.subheader("Candidate Overview")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Candidate", candidate["full_name"])

with col2:
    st.metric("Graduation Year", candidate["graduation_year"])

with col3:
    st.metric(
        "Experience",
        f'{candidate["experience_years"]} years',
    )

st.write(f'**Education:** {candidate.get("education") or "Not specified"}')
st.write(f'**University:** {candidate.get("university") or "Not specified"}')
st.write(f'**CGPA:** {candidate.get("cgpa") or "Not specified"}')

st.write("**Skills**")

skills = candidate.get("skills") or []
st.write(", ".join(skills) if skills else "No skills added")


st.divider()


# --------------------------------------------------
# RECENT JOBS
# --------------------------------------------------

st.subheader("Recent Jobs")

try:
    jobs = get_jobs(limit=5)

    if jobs:

        for job in jobs:

            with st.container(border=True):

                st.markdown(f'**{job["title"]}**')
                st.write(job["company"])

                location = job.get("location") or "Location not specified"
                st.caption(location)

                required_skills = job.get("required_skills") or []

                if required_skills:
                    st.write(
                        "Required skills:",
                        ", ".join(required_skills),
                    )

                job_url = job.get("job_url")

                if job_url:
                    st.link_button("View Job", job_url)

                else:
                    st.caption("External job link not available.")

    else:
        st.info("No jobs are currently available.")

except APIError as exc:
    st.error(f"Unable to load jobs: {exc}")


st.divider()


# --------------------------------------------------
# AGENT SETTINGS
# --------------------------------------------------

st.subheader("AI Agent Settings")

settings = None

try:
    settings = get_agent_settings(token, candidate_id)

    settings_col1, settings_col2, settings_col3 = st.columns(3)

    with settings_col1:
        st.metric(
            "Daily Application Limit",
            settings["daily_application_limit"],
        )

    with settings_col2:
        st.metric(
            "Minimum Match Score",
            f'{settings["minimum_match_score"]}%',
        )

    with settings_col3:
        st.metric(
            "Auto Submit Setting",
            "Enabled" if settings["auto_submit_enabled"] else "Disabled",
        )

    st.info(
        "Safety: AI Job Hunter never clicks the final application "
        "submission button. You remain in control of every submission."
    )

except APIError as exc:

    if exc.status_code == 404:
        st.info(
            "Agent settings are not configured yet. "
            "Configure them to activate personalized job matching."
        )

    else:
        st.error(f"Unable to load agent settings: {exc}")


st.divider()


# --------------------------------------------------
# JOB MATCHING
# --------------------------------------------------

st.subheader("AI Job Matching")

if settings is None:

    st.info("Configure your agent settings before viewing job matches.")

else:

    try:
        matching = get_matching(token, candidate_id)

        summary = matching.get("quality_summary") or {}

        metric1, metric2, metric3 = st.columns(3)

        with metric1:
            st.metric(
                "Eligible Jobs",
                summary.get("ELIGIBLE", 0),
            )

        with metric2:
            st.metric(
                "Review Required",
                summary.get("REVIEW_REQUIRED", 0),
            )

        with metric3:
            st.metric(
                "Rejected Jobs",
                summary.get("REJECTED", 0),
            )

        st.caption(
            f'{matching.get("total_jobs_evaluated", 0)} jobs evaluated '
            "against your candidate profile."
        )

        matched_jobs = matching.get("matched_jobs") or []

        if matched_jobs:

            for job in matched_jobs[:10]:

                with st.container(border=True):

                    st.markdown(
                        f'**{job["title"]} — {job["company"]}**'
                    )

                    st.metric(
                        "Match Score",
                        f'{job["match_score"]:.1f}%',
                    )

                    st.write(
                        f'**Eligibility:** {job["eligibility_status"]}'
                    )

                    st.write(
                        f'**Application Eligible:** '
                        f'{"Yes" if job["is_eligible_for_application"] else "No"}'
                    )

                    matched_skills = job.get("matched_skills") or []
                    missing_skills = job.get("missing_skills") or []
                    warnings = job.get("warnings") or []
                    rejection_reasons = job.get("rejection_reasons") or []

                    if matched_skills:
                        st.write(
                            "**Matched Skills:** "
                            + ", ".join(matched_skills)
                        )

                    if missing_skills:
                        st.write(
                            "**Missing Skills:** "
                            + ", ".join(missing_skills)
                        )

                    if warnings:
                        st.warning(
                            "Warnings: " + "; ".join(warnings)
                        )

                    if rejection_reasons:
                        st.error(
                            "Rejection reasons: "
                            + "; ".join(rejection_reasons)
                        )

                    job_url = job.get("job_url")

                    if job_url:
                        st.link_button("Open Job", job_url)

        else:
            st.info("No matching jobs are currently available.")

    except APIError as exc:
        st.error(f"Unable to load job matches: {exc}")


st.divider()


# --------------------------------------------------
# APPLICATION TRACKING
# --------------------------------------------------

st.subheader("Application Tracking")

try:
    applications = get_applications(token, candidate_id)

    statuses = [
        "SAVED",
        "PENDING_APPROVAL",
        "APPROVED",
        "APPLIED",
        "REJECTED",
        "FAILED",
    ]

    counts = {
        status: sum(
            1
            for application in applications
            if application["status"] == status
        )
        for status in statuses
    }

    columns = st.columns(3)

    for index, status in enumerate(statuses):

        with columns[index % 3]:
            st.metric(
                status.replace("_", " ").title(),
                counts[status],
            )

    if applications:

        st.markdown("**Recent Applications**")

        for application in applications[:10]:

            with st.container(border=True):

                st.write(f'Application ID: {application["id"]}')
                st.write(f'Status: {application["status"]}')

                st.write(
                    f'Approval: {application["approval_status"]}'
                )

                st.write(
                    f'Resume Type: '
                    f'{application.get("resume_type") or "Not selected"}'
                )

                resume_version_id = application.get("resume_version_id")

                if resume_version_id:
                    st.caption(
                        f"Selected Resume Version ID: {resume_version_id}"
                    )

    else:
        st.info("You have not created any applications yet.")

except APIError as exc:
    st.error(f"Unable to load applications: {exc}")


st.divider()

st.caption(
    "AI Job Hunter | Discover opportunities. Evaluate matches. "
    "Keep application decisions in your hands."
)
