
import re
from html.parser import HTMLParser

import streamlit as st

from services.api_client import (
    APIError,
    get_my_candidate,
    get_jobs,
    get_matching,
    create_application,
)


class JobDescriptionParser(HTMLParser):
    BLOCK_TAGS = {
        "p", "div", "br", "li", "ul", "ol",
        "h1", "h2", "h3", "h4", "tr",
    }

    def __init__(self):
        super().__init__()
        self.parts = []
        self.ignored_tag = None

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.ignored_tag = tag
            return

        if self.ignored_tag is None and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == self.ignored_tag:
            self.ignored_tag = None
            return

        if self.ignored_tag is None and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.ignored_tag is None:
            self.parts.append(data)


def clean_job_description(raw_description):
    parser = JobDescriptionParser()
    parser.feed(str(raw_description))
    parser.close()

    raw_text = "".join(parser.parts)

    lines = [
        re.sub(r"[ \t]+", " ", line).strip()
        for line in raw_text.splitlines()
    ]

    return "\n".join(line for line in lines if line)


st.set_page_config(
    page_title="Job Discovery | AI Job Hunter",
    page_icon="🔎",
    layout="wide",
)

st.title("🔎 Job Discovery")
st.caption(
    "Discover jobs, evaluate your match, and save suitable opportunities."
)


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

token = st.session_state.get("token")

if not token:
    st.warning("Please login first.")
    st.stop()

try:
    candidate = get_my_candidate(token)

except APIError as exc:
    if exc.status_code == 401:
        st.session_state.pop("token", None)
        st.session_state.pop("user", None)
        st.error("Your session has expired. Please login again.")
    else:
        st.error(f"Unable to load candidate profile: {exc}")

    st.stop()

if not candidate:
    st.warning(
        "Create your candidate profile from the Dashboard first."
    )
    st.stop()

candidate_id = candidate["id"]


# --------------------------------------------------
# SEARCH FILTERS
# --------------------------------------------------

saved_filters = st.session_state.get(
    "job_discovery_filters",
    {},
)

st.subheader("Search and Filter Jobs")

with st.form("job_search_form"):

    col1, col2 = st.columns(2)

    with col1:
        title = st.text_input(
            "Job Title",
            value=saved_filters.get("title", ""),
            placeholder="Python Backend Developer",
        )

        company = st.text_input(
            "Company",
            value=saved_filters.get("company", ""),
            placeholder="Company name",
        )

        location = st.text_input(
            "Location",
            value=saved_filters.get("location", ""),
            placeholder="Bangalore, Mohali, Remote...",
        )

    with col2:
        remote_options = ["Any", "Remote", "On-site"]

        saved_remote = saved_filters.get("remote", "Any")

        remote_index = (
            remote_options.index(saved_remote)
            if saved_remote in remote_options
            else 0
        )

        remote = st.selectbox(
            "Work Mode",
            remote_options,
            index=remote_index,
        )

        employment_type = st.text_input(
            "Employment Type",
            value=saved_filters.get("employment_type", ""),
            placeholder="Full-time, Internship, Contract...",
        )

        page_size_options = [10, 20, 50, 100]

        saved_page_size = saved_filters.get("page_size", 20)

        page_size_index = (
            page_size_options.index(saved_page_size)
            if saved_page_size in page_size_options
            else 1
        )

        page_size = st.selectbox(
            "Jobs Per Page",
            page_size_options,
            index=page_size_index,
        )

    page = st.number_input(
        "Page Number",
        min_value=1,
        value=max(1, int(saved_filters.get("page", 1))),
        step=1,
    )

    search_clicked = st.form_submit_button(
        "🔍 Search Jobs",
        use_container_width=True,
    )

if search_clicked:
    st.session_state["job_discovery_filters"] = {
        "title": title.strip(),
        "company": company.strip(),
        "location": location.strip(),
        "remote": remote,
        "employment_type": employment_type.strip(),
        "page_size": page_size,
        "page": int(page),
    }

    st.rerun()


# Always use the last submitted filters.

filters = st.session_state.get(
    "job_discovery_filters",
    {},
)


# --------------------------------------------------
# FETCH JOBS
# --------------------------------------------------

params = {
    "skip": (
        (filters.get("page", 1) - 1)
        * filters.get("page_size", 20)
    ),
    "limit": filters.get("page_size", 20),
}

for field in (
    "title",
    "company",
    "location",
    "employment_type",
):
    value = filters.get(field)

    if value:
        params[field] = value

remote_filter = filters.get("remote", "Any")

if remote_filter == "Remote":
    params["is_remote"] = True

elif remote_filter == "On-site":
    params["is_remote"] = False

try:
    jobs = get_jobs(token, **params)

except APIError as exc:
    st.error(f"Unable to fetch jobs: {exc}")
    st.stop()


# --------------------------------------------------
# FETCH MATCHING RESULTS
# --------------------------------------------------

matching_by_job = {}
matching_available = False
matching = {}

try:
    matching = get_matching(token, candidate_id)

    matching_by_job = {
        item["job_id"]: item
        for item in matching.get("matched_jobs", [])
    }

    matching_available = True

except APIError as exc:
    if exc.status_code == 401:
        st.session_state.pop("token", None)
        st.session_state.pop("user", None)
        st.error("Your session has expired. Please login again.")
        st.stop()

    st.warning(
        "Job matching is currently unavailable. "
        "Check that your Agent Settings are configured. "
        f"Details: {exc}"
    )


# --------------------------------------------------
# RESULTS SUMMARY
# --------------------------------------------------

st.divider()
st.subheader("Job Results")

if matching_available:

    summary = matching.get("quality_summary", {})

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Jobs Found", len(jobs))

    col2.metric(
        "All Evaluated: Eligible",
        summary.get("ELIGIBLE", 0),
    )

    col3.metric(
        "All Evaluated: Review Required",
        summary.get("REVIEW_REQUIRED", 0),
    )

    col4.metric(
        "All Evaluated: Rejected",
        summary.get("REJECTED", 0),
    )

    st.caption(
        "Quality counts cover all evaluated active jobs, "
        "not only jobs displayed on this page."
    )

else:
    st.metric("Jobs Found", len(jobs))


if not jobs:
    st.info("No jobs found. Try changing your search filters.")
    st.stop()


st.caption(
    f"Showing page {filters.get('page', 1)} · "
    f"{len(jobs)} jobs displayed"
)


# --------------------------------------------------
# JOB CARDS
# --------------------------------------------------

for job in jobs:

    job_id = job["id"]
    match = matching_by_job.get(job_id)

    with st.container(border=True):

        st.markdown(
            f"### {job.get('title', 'Untitled Job')}"
        )

        st.write(
            f"**Company:** {job.get('company', 'Not specified')}"
        )

        col1, col2, col3 = st.columns(3)

        col1.write(
            f"📍 {job.get('location') or 'Location not specified'}"
        )

        col2.write(
            "🌐 Remote"
            if job.get("is_remote")
            else "🏢 On-site / Not specified"
        )

        col3.write(
            f"💼 {job.get('employment_type') or 'Not specified'}"
        )

        st.caption(
            f"Source: {job.get('source', 'Unknown')} · "
            f"Job ID: {job_id}"
        )

        if job.get("min_experience") is not None:

            experience = f"{job['min_experience']}+ years"

            if job.get("max_experience") is not None:
                experience = (
                    f"{job['min_experience']}–"
                    f"{job['max_experience']} years"
                )

            st.write(f"**Experience:** {experience}")

        else:
            st.write("**Experience:** Not specified")

        skills = job.get("required_skills") or []

        if skills:
            st.write(
                "**Required Skills:** " + ", ".join(skills)
            )

        # ------------------------------------------
        # MATCH ANALYSIS
        # ------------------------------------------

        if match:

            st.divider()
            st.markdown("#### 🤖 Your Match Analysis")

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Match Score",
                f"{match.get('match_score', 0):.1f}%",
            )

            col2.write("**Eligibility**")
            col2.write(
                match.get("eligibility_status", "Unknown")
            )

            col3.write("**Experience Check**")
            col3.write(
                "Meets requirement"
                if match.get("meets_experience_requirement")
                else "Does not meet / unverified"
            )

            matched_skills = match.get("matched_skills", [])
            missing_skills = match.get("missing_skills", [])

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

            # --------------------------------------
            # POSSIBLE DUPLICATE WARNING
            # --------------------------------------

            if match.get("possible_duplicate", False):

                duplicate_ids = match.get(
                    "duplicate_job_ids",
                    [],
                )

                duplicate_id_text = (
                    ", ".join(map(str, duplicate_ids))
                    if duplicate_ids
                    else "Not available"
                )

                st.warning(
                    "⚠️ Possible duplicate listing detected. "
                    f"Related Job IDs: {duplicate_id_text}. "
                    "Compare the original postings before applying. "
                    "No job has been automatically removed or merged."
                )

            warnings = match.get("warnings", [])
            rejection_reasons = match.get(
                "rejection_reasons",
                [],
            )

            for warning in warnings:
                if not warning.startswith("Possible duplicate listing."):
                    st.warning(warning)

            for reason in rejection_reasons:
                st.error(reason)

        # ------------------------------------------
        # JOB DESCRIPTION
        # ------------------------------------------

        with st.expander("View Job Description"):

            description = job.get("description")

            if description:
                readable_description = clean_job_description(
                    description
                )

                st.text(readable_description)

            else:
                st.info("No job description available.")

            breakdown = (
                match.get("score_breakdown")
                if match
                else None
            )

            if breakdown:
                st.write("**Match Score Breakdown**")
                st.json(breakdown)

        # ------------------------------------------
        # ORIGINAL JOB LINK
        # ------------------------------------------

        st.link_button(
            "Open Original Job",
            job["job_url"],
            use_container_width=False,
        )

        # ------------------------------------------
        # SAVE APPLICATION
        # ------------------------------------------

        can_save = (
            matching_available
            and match is not None
            and match.get("is_eligible_for_application", False)
            and match.get("source_allowed", False)
            and job.get("is_active", False)
        )

        resume_choice = st.selectbox(
            "Resume Selection",
            [
                "Automatic Selection",
                "Backend Resume",
                "AI Resume",
            ],
            key=f"resume_choice_{job_id}",
        )

        resume_mapping = {
            "Automatic Selection": None,
            "Backend Resume": "backend",
            "AI Resume": "ai",
        }

        if not can_save:
            st.caption(
                "Application saving is disabled because this job is "
                "not currently eligible, its source is not allowed, "
                "matching is unavailable, or the job is inactive."
            )

        if st.button(
            "💾 Save Job / Application",
            key=f"save_job_{job_id}",
            disabled=not can_save,
            use_container_width=True,
        ):

            application_data = {
                "candidate_id": candidate_id,
                "job_id": job_id,
                "resume_type": resume_mapping[resume_choice],
                "notes": "Saved through AI Job Hunter frontend.",
            }

            try:
                result = create_application(
                    token,
                    application_data,
                )

                st.success(
                    f"Application saved successfully! "
                    f"Application ID: {result['id']} · "
                    f"Status: {result['status']}"
                )

                st.info(
                    "This only saves the application. "
                    "It does not approve or submit it."
                )

            except APIError as exc:
                if exc.status_code == 401:
                    st.session_state.pop("token", None)
                    st.session_state.pop("user", None)
                    st.error(
                        "Your session has expired. Please login again."
                    )
                else:
                    st.error(
                        f"Could not save application: {exc}"
                    )


# --------------------------------------------------
# PAGINATION
# --------------------------------------------------

st.divider()

if len(jobs) == filters.get("page_size", 20):

    if st.button("Next Page →"):

        updated_filters = filters.copy()
        updated_filters["page"] = (
            filters.get("page", 1) + 1
        )

        st.session_state["job_discovery_filters"] = (
            updated_filters
        )

        st.rerun()


if filters.get("page", 1) > 1:

    if st.button("← Previous Page"):

        updated_filters = filters.copy()
        updated_filters["page"] = (
            filters.get("page", 1) - 1
        )

        st.session_state["job_discovery_filters"] = (
            updated_filters
        )

        st.rerun()
