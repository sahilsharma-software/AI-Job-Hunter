
import streamlit as st

from services.api_client import (
    APIError,
    get_my_candidate,
    get_applications,
    get_job,
    update_application_status,
    approve_application,
    get_application_history,
    get_resume_library,
    update_application_resume,
    request,
)


st.set_page_config(
    page_title="Application Tracking | AI Job Hunter",
    page_icon="📋",
    layout="wide",
)

st.title("Application Tracking")
st.caption(
    "Track applications, manage approval decisions, "
    "change selected resume versions, and maintain an audit history."
)


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

token = st.session_state.get("token")

if not token:
    st.warning("Please log in to access application tracking.")
    st.stop()


# --------------------------------------------------
# LOAD CANDIDATE
# --------------------------------------------------

try:
    candidate = get_my_candidate(token)

except APIError as exc:
    st.error(f"Unable to load candidate profile: {exc}")
    st.stop()


if not candidate:
    st.info("Please create your candidate profile first.")
    st.stop()


candidate_id = candidate["id"]


# --------------------------------------------------
# LOAD RESUME LIBRARY
# --------------------------------------------------

resume_library = []

try:
    resume_library = get_resume_library(
        token,
        candidate_id,
        include_archived=True,
    ) or []

except APIError as exc:
    st.warning(
        f"Resume Library is currently unavailable: {exc}. "
        "Application tracking will remain available, "
        "but resume changes are disabled."
    )


# Build version lookup and active version options.

version_lookup = {}
active_versions = {}

for resume in resume_library:

    resume_id = resume["id"]
    resume_name = resume.get("name", "Unnamed Resume")
    category = resume.get("category", "general")
    archived = resume.get("is_archived", False)

    for version in resume.get("versions") or []:

        version_id = version["id"]

        version_lookup[version_id] = {
            "resume_id": resume_id,
            "resume_name": resume_name,
            "category": category,
            "version_number": version.get("version_number"),
            "filename": version.get("original_filename"),
            "is_current": version.get("is_current", False),
            "is_archived": archived,
        }

        if not archived:
            active_versions[version_id] = version_lookup[version_id]


def resume_version_label(version_id):

    details = active_versions.get(version_id)

    if not details:
        return f"Resume Version #{version_id}"

    return (
        f'{details["resume_name"]} | '
        f'{details["category"]} | '
        f'v{details["version_number"]} | '
        f'{details["filename"] or "PDF"}'
    )


# --------------------------------------------------
# LOAD APPLICATIONS
# --------------------------------------------------

try:
    applications = get_applications(token, candidate_id)

except APIError as exc:
    st.error(f"Unable to load applications: {exc}")
    st.stop()


applications = applications or []


# --------------------------------------------------
# APPLICATION SUMMARY
# --------------------------------------------------

st.subheader("Application Overview")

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
        if application.get("status") == status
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

st.caption(f"Total applications: {len(applications)}")

st.divider()


# --------------------------------------------------
# FILTER APPLICATIONS
# --------------------------------------------------

st.subheader("Your Applications")

filter_options = ["ALL"] + statuses

selected_status = st.selectbox(
    "Filter by application status",
    filter_options,
)

filtered_applications = applications

if selected_status != "ALL":
    filtered_applications = [
        application
        for application in applications
        if application.get("status") == selected_status
    ]


if not filtered_applications:

    st.info("No applications found for this status.")

    if not applications:
        st.write(
            "You have not saved any applications yet. "
            "Visit Job Discovery to find and save suitable jobs."
        )

    st.stop()


# --------------------------------------------------
# APPLICATION CARDS
# --------------------------------------------------

for application in filtered_applications:

    application_id = application["id"]
    job_id = application["job_id"]
    status = application["status"]
    approval_status = application["approval_status"]

    current_version_id = application.get("resume_version_id")

    # Fetch related job details.

    try:
        job = get_job(token, job_id)

    except APIError:
        job = None

    if job:
        job_title = job.get("title", "Unknown Job")
        company = job.get("company", "Unknown Company")
        location = job.get("location") or "Location not specified"
        job_url = job.get("job_url")

    else:
        job_title = f"Job #{job_id}"
        company = "Job details unavailable"
        location = "Unknown"
        job_url = None

    with st.container(border=True):

        # ------------------------------------------
        # HEADER
        # ------------------------------------------

        header_col1, header_col2 = st.columns([3, 1])

        with header_col1:
            st.markdown(f"### {job_title}")
            st.write(f"**Company:** {company}")
            st.write(f"**Location:** {location}")

        with header_col2:
            st.metric("Application ID", application_id)

            st.write(
                f"**Status:** {status.replace('_', ' ').title()}"
            )

            st.write(
                f"**Approval:** "
                f"{approval_status.replace('_', ' ').title()}"
            )

        if job_url:
            st.link_button(
                "Open Original Job",
                job_url,
                key=f"job_link_{application_id}",
            )

        st.divider()

        # ------------------------------------------
        # APPLICATION DETAILS
        # ------------------------------------------

        detail_col1, detail_col2, detail_col3 = st.columns(3)

        with detail_col1:
            st.write(
                "**Resume Type:** "
                f'{application.get("resume_type") or "Library Resume"}'
            )

        with detail_col2:
            st.write(
                "**Created:** "
                f'{application.get("created_at") or "Unavailable"}'
            )

        with detail_col3:
            st.write(
                "**Applied At:** "
                f'{application.get("applied_at") or "Not submitted"}'
            )

        if application.get("external_application_id"):
            st.write(
                "**External Application ID:** "
                f'{application["external_application_id"]}'
            )

        if application.get("notes"):
            st.write(f'**Notes:** {application["notes"]}')

        # ------------------------------------------
        # CURRENT RESUME
        # ------------------------------------------

        st.markdown("#### Selected Resume")

        current_resume = version_lookup.get(current_version_id)

        if current_version_id and current_resume:

            st.write(
                f'**Resume:** {current_resume["resume_name"]}'
            )

            st.write(
                f'**Category:** {current_resume["category"]}'
            )

            st.write(
                f'**Version:** {current_resume["version_number"]}'
            )

            st.caption(
                f'File: {current_resume["filename"] or "Unavailable"}'
            )

            if current_resume["is_archived"]:
                st.warning(
                    "The selected resume is archived. "
                    "Choose an active resume version before requesting approval."
                )

        elif current_version_id:

            st.warning(
                f"Selected Resume Version ID: {current_version_id}. "
                "Its library details are unavailable."
            )

        elif application.get("resume_type"):

            st.write(
                f'Legacy Resume: {application["resume_type"].title()}'
            )

            st.caption(
                "This application uses the legacy resume selection format."
            )

        else:
            st.warning("No resume version is currently selected.")

        # ------------------------------------------
        # CHANGE RESUME
        # ------------------------------------------

        if status in {"SAVED", "PENDING_APPROVAL"}:

            with st.expander("Change Selected Resume"):

                if not resume_library:
                    st.warning(
                        "Resume Library is unavailable or empty. "
                        "Upload a resume from Resume Management first."
                    )

                elif not active_versions:
                    st.warning(
                        "No active resume versions are available. "
                        "Create or unarchive a resume first."
                    )

                else:

                    st.info(
                        "Select the exact resume version to use for "
                        "this application. Previous versions remain unchanged."
                    )

                    if status == "PENDING_APPROVAL":
                        st.warning(
                            "Changing the resume will reset this application "
                            "to SAVED and cancel its pending approval. "
                            "You must request approval again."
                        )

                    version_options = list(active_versions.keys())

                    if current_version_id in version_options:
                        default_index = version_options.index(
                            current_version_id
                        )
                    else:
                        default_index = 0

                    selected_version_id = st.selectbox(
                        "Choose Resume Version",
                        options=version_options,
                        index=default_index,
                        format_func=resume_version_label,
                        key=f"resume_selector_{application_id}",
                    )

                    if st.button(
                        "Update Application Resume",
                        key=f"change_resume_{application_id}",
                        type="primary",
                        disabled=(
                            selected_version_id == current_version_id
                        ),
                    ):

                        try:
                            update_application_resume(
                                token,
                                application_id,
                                selected_version_id,
                            )

                            st.success(
                                "Application resume updated successfully."
                            )

                            if status == "PENDING_APPROVAL":
                                st.info(
                                    "Approval was reset. "
                                    "Review the application and request approval again."
                                )

                            st.rerun()

                        except APIError as exc:
                            st.error(
                                f"Unable to change application resume: {exc}"
                            )

        else:
            st.caption(
                "Resume changes are locked for this application status."
            )

        # ------------------------------------------
        # STATUS-SPECIFIC ACTIONS
        # ------------------------------------------

        st.markdown("#### Available Actions")

        if status == "SAVED":

            st.info(
                "This application is saved. "
                "Request approval when you are ready."
            )

            if st.button(
                "Request Approval",
                key=f"request_approval_{application_id}",
                type="primary",
            ):

                if not current_version_id and not application.get(
                    "resume_type"
                ):
                    st.error(
                        "Select a resume before requesting approval."
                    )

                elif (
                    current_version_id
                    and current_version_id in version_lookup
                    and version_lookup[current_version_id]["is_archived"]
                ):
                    st.error(
                        "The selected resume is archived. "
                        "Change it to an active version first."
                    )

                else:
                    try:
                        update_application_status(
                            token,
                            application_id,
                            "PENDING_APPROVAL",
                            notes=application.get("notes"),
                        )

                        st.success(
                            "Approval requested successfully."
                        )

                        st.rerun()

                    except APIError as exc:
                        st.error(
                            f"Unable to request approval: {exc}"
                        )

        elif status == "PENDING_APPROVAL":

            st.warning(
                "This application is awaiting your approval decision."
            )

            action_col1, action_col2 = st.columns(2)

            with action_col1:

                if st.button(
                    "Approve Application",
                    key=f"approve_{application_id}",
                    type="primary",
                ):

                    try:
                        approve_application(
                            token,
                            application_id,
                        )

                        st.success(
                            "Application approved successfully. "
                            "It has NOT been submitted."
                        )

                        st.rerun()

                    except APIError as exc:
                        st.error(
                            f"Unable to approve application: {exc}"
                        )

            with action_col2:

                rejection_notes = st.text_input(
                    "Rejection reason (optional)",
                    key=f"rejection_notes_{application_id}",
                )

                if st.button(
                    "Reject Application",
                    key=f"reject_{application_id}",
                ):

                    try:
                        request(
                            "POST",
                            f"/applications/{application_id}/reject",
                            token=token,
                            params=(
                                {"notes": rejection_notes}
                                if rejection_notes.strip()
                                else None
                            ),
                        )

                        st.success("Application rejected.")
                        st.rerun()

                    except APIError as exc:
                        st.error(
                            f"Unable to reject application: {exc}"
                        )

        elif status == "APPROVED":

            st.success(
                "Approved! You may now proceed with the application "
                "on the employer's website."
            )

            st.warning(
                "This page will not submit the application for you. "
                "Only confirm submission after you have personally "
                "completed the external application."
            )

            with st.form(
                key=f"confirm_submission_form_{application_id}"
            ):

                st.markdown("**Confirm External Submission**")

                external_id = st.text_input(
                    "External Application ID (optional)",
                    max_chars=300,
                    help=(
                        "Enter the employer's application/reference ID "
                        "if available."
                    ),
                )

                confirmation_notes = st.text_area(
                    "Submission notes (optional)",
                    max_chars=2000,
                )

                personally_submitted = st.checkbox(
                    "I confirm that I personally submitted this application "
                    "on the employer's website.",
                    key=f"personal_confirmation_{application_id}",
                )

                confirm_clicked = st.form_submit_button(
                    "Confirm Application Submitted",
                    type="primary",
                )

                if confirm_clicked:

                    if not personally_submitted:

                        st.error(
                            "Please confirm that you personally submitted "
                            "the external application first."
                        )

                    else:

                        try:
                            request(
                                "POST",
                                f"/applications/{application_id}/confirm-submission",
                                token=token,
                                json={
                                    "external_application_id": (
                                        external_id.strip() or None
                                    ),
                                    "notes": (
                                        confirmation_notes.strip() or None
                                    ),
                                },
                            )

                            st.success(
                                "Submission confirmation recorded successfully."
                            )

                            st.rerun()

                        except APIError as exc:
                            st.error(
                                f"Unable to confirm submission: {exc}"
                            )

        elif status == "FAILED":

            st.error(
                "This application has failed. "
                "You can reset it to the saved state and retry."
            )

            if st.button(
                "Reset to Saved",
                key=f"reset_failed_{application_id}",
            ):

                try:
                    update_application_status(
                        token,
                        application_id,
                        "SAVED",
                        notes="Application reset for retry",
                    )

                    st.success("Application reset to SAVED.")
                    st.rerun()

                except APIError as exc:
                    st.error(
                        f"Unable to reset application: {exc}"
                    )

        elif status == "APPLIED":

            st.success(
                "Application submission has been confirmed."
            )

            st.caption(
                "Keep track of employer responses and interview updates "
                "outside this application workflow."
            )

        elif status == "REJECTED":

            st.error(
                "This application was rejected during the approval process."
            )

            st.caption(
                "Rejected applications cannot be reopened through "
                "the current backend workflow."
            )

        # ------------------------------------------
        # APPLICATION HISTORY
        # ------------------------------------------

        with st.expander("View Application History"):

            try:
                history = get_application_history(
                    token,
                    application_id,
                )

                if not history:
                    st.info("No status history available.")

                else:

                    for entry in history:

                        old_status = (
                            entry.get("old_status") or "INITIAL"
                        )

                        new_status = entry.get(
                            "new_status",
                            "UNKNOWN",
                        )

                        st.markdown(
                            f"**{old_status} → {new_status}**"
                        )

                        st.caption(
                            f'Changed at: '
                            f'{entry.get("changed_at", "Unavailable")}'
                        )

                        if entry.get("remarks"):
                            st.write(entry["remarks"])

                        st.divider()

            except APIError as exc:
                st.error(
                    f"Unable to load application history: {exc}"
                )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "AI Job Hunter | Application decisions remain under your control. "
    "Approval does not mean an application has been submitted."
)
