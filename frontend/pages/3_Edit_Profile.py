import streamlit as st
from services.api_client import (
    APIError,
    get_my_candidate,
    update_candidate,
)
st.set_page_config(
    page_title="Edit Profile | AI Job Hunter",
    page_icon="👤",
    layout="wide",
)
st.title("👤 Edit Candidate Profile")
st.caption("Keep your candidate information accurate for better job matching.")
token = st.session_state.get("token")
if not token:
    st.warning("Please log in to edit your profile.")
    st.stop()
try:
    candidate = get_my_candidate(token)
except APIError as exc:
    st.error(f"Unable to load candidate profile: {exc}")
    st.stop()
st.info(
    "Review your education, university and CGPA carefully. "
    "Your profile information is used by the job matching engine."
)
def list_to_text(items):
    return ", ".join(items or [])
with st.form("edit_candidate_profile_form"):
    st.subheader("Personal Information")
    full_name = st.text_input(
        "Full Name",
        value=candidate.get("full_name") or "",
    )
    email = st.text_input(
        "Email",
        value=candidate.get("email") or "",
    )
    phone = st.text_input(
        "Phone Number",
        value=candidate.get("phone") or "",
    )
    st.subheader("Education")
    education = st.text_input(
        "Education / Degree",
        value=candidate.get("education") or "",
        help="Example: B.Tech Computer Science",
    )
    university = st.text_input(
        "University / Institution",
        value=candidate.get("university") or "",
    )
    graduation_year = st.number_input(
        "Graduation Year",
        min_value=2020,
        max_value=2040,
        value=int(candidate.get("graduation_year") or 2027),
        step=1,
    )
    cgpa = st.text_input(
        "CGPA",
        value=candidate.get("cgpa") or "",
        help="Enter your actual CGPA, for example 8.48.",
    )
    st.subheader("Professional Information")
    experience_years = st.number_input(
        "Experience (Years)",
        min_value=0,
        max_value=50,
        value=int(candidate.get("experience_years") or 0),
        step=1,
    )
    skills_input = st.text_input(
        "Skills",
        value=list_to_text(candidate.get("skills")),
        help="Separate skills using commas.",
    )
    roles_input = st.text_input(
        "Preferred Job Roles",
        value=list_to_text(candidate.get("preferred_roles")),
        help="Separate job roles using commas.",
    )
    locations_input = st.text_input(
        "Preferred Locations",
        value=list_to_text(candidate.get("preferred_locations")),
        help="Separate locations using commas.",
    )
    submitted = st.form_submit_button(
        "Save Profile Changes",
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
            update_candidate(
                token,
                candidate["id"],
                candidate_data,
            )
            st.success("Candidate profile updated successfully!")
            st.rerun()
        except APIError as exc:
            st.error(f"Unable to update candidate profile: {exc}")
st.divider()
st.caption(
    "Your changes are saved to your candidate profile "
    "and will be used in future job matching."
)
