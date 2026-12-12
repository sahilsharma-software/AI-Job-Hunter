
import streamlit as st

from services.api_client import (
    APIError,
    get_my_candidate,
    get_resume_library,
    create_library_resume,
    update_library_resume,
    get_resume_versions,
    add_resume_version,
)


st.set_page_config(
    page_title="Resume Management | AI Job Hunter",
    page_icon="📄",
    layout="wide",
)

st.title("Resume Management")
st.caption(
    "Manage multiple resumes, custom categories, immutable versions, "
    "and job-specific resume selection."
)


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

token = st.session_state.get("token")

if not token:
    st.warning("Please log in to manage your resumes.")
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
# HELPERS
# --------------------------------------------------

MAX_FILE_SIZE = 5 * 1024 * 1024


def validate_pdf(uploaded_file):
    if uploaded_file is None:
        return "Please select a PDF file."

    if uploaded_file.size == 0:
        return "The selected file is empty."

    if uploaded_file.size > MAX_FILE_SIZE:
        return "File size must not exceed 5 MB."

    if not uploaded_file.getvalue().startswith(b"%PDF-"):
        return "The selected file is not a valid PDF."

    return None


def load_library(include_archived=False):
    return get_resume_library(
        token,
        candidate_id,
        include_archived=include_archived,
    ) or []


def render_version(version):
    st.write(
        f"**Version {version.get('version_number')}**"
    )

    st.caption(
        f"File: {version.get('original_filename', 'Unknown')} | "
        f"Size: {version.get('file_size', 0) / 1024:.1f} KB"
    )

    st.caption(
        f"Created: {version.get('created_at', 'Unavailable')}"
    )

    if version.get("is_current"):
        st.success("Current Version")

    if version.get("sha256"):
        st.code(
            version["sha256"],
            language=None,
        )


# --------------------------------------------------
# LOAD LIBRARY
# --------------------------------------------------

st.subheader("Your Resume Library")

show_archived = st.checkbox(
    "Include archived resumes",
    value=False,
)

try:
    resumes = load_library(show_archived)

except APIError as exc:
    st.error(f"Unable to load resume library: {exc}")
    st.stop()


active_count = sum(
    1 for resume in resumes
    if not resume.get("is_archived")
)

archived_count = sum(
    1 for resume in resumes
    if resume.get("is_archived")
)

version_count = sum(
    len(resume.get("versions") or [])
    for resume in resumes
)

col1, col2, col3 = st.columns(3)

col1.metric("Resumes", len(resumes))
col2.metric("Total Versions", version_count)
col3.metric("Archived", archived_count)

st.caption(
    f"Active resumes: {active_count}"
)

st.divider()


# --------------------------------------------------
# CREATE NEW RESUME
# --------------------------------------------------

st.subheader("Create New Resume")

with st.form("create_library_resume_form"):

    resume_name = st.text_input(
        "Resume Name",
        placeholder="Example: Python Backend Resume",
        max_chars=200,
    )

    resume_category = st.text_input(
        "Category",
        placeholder="Example: backend, ai, data-science, general",
        value="general",
        max_chars=100,
    )

    new_resume_file = st.file_uploader(
        "Upload PDF",
        type=["pdf"],
        key="new_library_resume_file",
    )

    create_clicked = st.form_submit_button(
        "Create Resume",
        type="primary",
        use_container_width=True,
    )

    if create_clicked:

        if not resume_name.strip():
            st.error("Resume name is required.")

        elif not resume_category.strip():
            st.error("Resume category is required.")

        else:
            validation_error = validate_pdf(new_resume_file)

            if validation_error:
                st.error(validation_error)

            else:
                try:
                    result = create_library_resume(
                        token=token,
                        candidate_id=candidate_id,
                        name=resume_name.strip(),
                        category=resume_category.strip(),
                        uploaded_file=new_resume_file,
                    )

                    st.success(
                        f"Resume '{result.get('name')}' created successfully."
                    )

                    st.rerun()

                except APIError as exc:
                    st.error(f"Unable to create resume: {exc}")


st.divider()


# --------------------------------------------------
# MANAGE EXISTING RESUMES
# --------------------------------------------------

st.subheader("Manage Existing Resumes")

if not resumes:
    st.info(
        "No resumes found. Create your first resume above."
    )

else:

    for resume in resumes:

        resume_id = resume["id"]
        name = resume.get("name", "Unnamed Resume")
        category = resume.get("category", "general")
        archived = resume.get("is_archived", False)

        current_version = resume.get("current_version")
        versions = resume.get("versions") or []

        with st.container(border=True):

            header_col1, header_col2 = st.columns([3, 1])

            with header_col1:
                st.markdown(f"### {name}")
                st.caption(
                    f"Category: {category} | "
                    f"Resume ID: {resume_id}"
                )

            with header_col2:
                if archived:
                    st.warning("Archived")
                else:
                    st.success("Active")

            if current_version:

                st.write("**Current Version**")

                render_version(current_version)

            else:
                st.warning("No current version available.")

            st.caption(
                f"Total versions: {len(versions)}"
            )

            # --------------------------------------
            # VERSION HISTORY
            # --------------------------------------

            with st.expander("View Version History"):

                try:
                    version_history = get_resume_versions(
                        token,
                        candidate_id,
                        resume_id,
                    ) or []

                    if not version_history:
                        st.info("No versions available.")

                    else:
                        for version in version_history:
                            render_version(version)
                            st.divider()

                except APIError as exc:
                    st.error(
                        f"Unable to load version history: {exc}"
                    )

            # --------------------------------------
            # ADD NEW VERSION
            # --------------------------------------

            if not archived:

                with st.expander("Upload New Version"):

                    st.info(
                        "A new immutable version will be created. "
                        "Previous versions will remain available."
                    )

                    with st.form(
                        key=f"add_version_form_{resume_id}"
                    ):

                        version_file = st.file_uploader(
                            "Choose replacement PDF",
                            type=["pdf"],
                            key=f"version_file_{resume_id}",
                        )

                        upload_version_clicked = st.form_submit_button(
                            "Upload New Version",
                            type="primary",
                        )

                        if upload_version_clicked:

                            validation_error = validate_pdf(version_file)

                            if validation_error:
                                st.error(validation_error)

                            else:
                                try:
                                    result = add_resume_version(
                                        token,
                                        candidate_id,
                                        resume_id,
                                        version_file,
                                    )

                                    st.success(
                                        "New resume version uploaded successfully."
                                    )

                                    st.rerun()

                                except APIError as exc:
                                    st.error(
                                        f"Unable to upload new version: {exc}"
                                    )

            # --------------------------------------
            # EDIT RESUME DETAILS
            # --------------------------------------

            if not archived:

                with st.expander("Edit Resume Details"):

                    with st.form(
                        key=f"edit_resume_form_{resume_id}"
                    ):

                        updated_name = st.text_input(
                            "Resume Name",
                            value=name,
                            max_chars=200,
                            key=f"edit_name_{resume_id}",
                        )

                        updated_category = st.text_input(
                            "Category",
                            value=category,
                            max_chars=100,
                            key=f"edit_category_{resume_id}",
                        )

                        edit_clicked = st.form_submit_button(
                            "Save Changes"
                        )

                        if edit_clicked:

                            if (
                                not updated_name.strip()
                                or not updated_category.strip()
                            ):
                                st.error(
                                    "Name and category cannot be empty."
                                )

                            else:
                                try:
                                    update_library_resume(
                                        token,
                                        candidate_id,
                                        resume_id,
                                        {
                                            "name": updated_name.strip(),
                                            "category": updated_category.strip(),
                                        },
                                    )

                                    st.success(
                                        "Resume details updated."
                                    )

                                    st.rerun()

                                except APIError as exc:
                                    st.error(
                                        f"Unable to update resume: {exc}"
                                    )

            # --------------------------------------
            # ARCHIVE / UNARCHIVE
            # --------------------------------------

            archive_label = (
                "Unarchive Resume"
                if archived
                else "Archive Resume"
            )

            if st.button(
                archive_label,
                key=f"archive_resume_{resume_id}",
            ):

                try:
                    update_library_resume(
                        token,
                        candidate_id,
                        resume_id,
                        {"is_archived": not archived},
                    )

                    st.success(
                        "Resume archive status updated."
                    )

                    st.rerun()

                except APIError as exc:
                    st.error(
                        f"Unable to update archive status: {exc}"
                    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "AI Job Hunter | Resume versions are immutable. "
    "Only the authenticated candidate can manage their resume library."
)
