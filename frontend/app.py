
import streamlit as st

from services.api_client import (
    APIError,
    login,
    register,
    get_current_user,
)


st.set_page_config(
    page_title="AI Job Hunter",
    page_icon="🎯",
    layout="wide",
)


# SESSION STATE

if "token" not in st.session_state:
    st.session_state.token = None

if "user" not in st.session_state:
    st.session_state.user = None


# APPLICATION HEADER

st.title("🎯 AI Job Hunter")
st.caption(
    "Your AI-powered job discovery and application assistant"
)


# AUTHENTICATED USER

if st.session_state.token:

    try:
        user = get_current_user(st.session_state.token)
        st.session_state.user = user

        st.success(f"Welcome, {user['email']}!")

        if st.button("Logout"):
            st.session_state.token = None
            st.session_state.user = None
            st.rerun()

        st.info(
            "Use the Dashboard page from the sidebar "
            "to access your job search workspace."
        )

    except APIError as exc:
        st.session_state.token = None
        st.session_state.user = None

        st.error(f"Session validation failed: {exc}")
        st.rerun()


# LOGIN AND REGISTRATION

else:

    login_tab, register_tab = st.tabs(
        ["Login", "Register"]
    )

    # LOGIN

    with login_tab:

        st.subheader("Welcome Back")

        with st.form("login_form"):

            email = st.text_input("Email")

            password = st.text_input(
                "Password",
                type="password",
            )

            submitted = st.form_submit_button(
                "Login",
                use_container_width=True,
            )

        if submitted:

            if not email or not password:
                st.error("Please enter email and password.")

            else:

                try:
                    result = login(email, password)

                    st.session_state.token = result["access_token"]

                    st.rerun()

                except APIError as exc:
                    st.error(str(exc))


    # REGISTRATION

    with register_tab:

        st.subheader("Create Your Account")

        with st.form("register_form"):

            new_email = st.text_input("Email Address")

            new_password = st.text_input(
                "Password",
                type="password",
            )

            confirm_password = st.text_input(
                "Confirm Password",
                type="password",
            )

            submitted = st.form_submit_button(
                "Create Account",
                use_container_width=True,
            )

        if submitted:

            if not new_email or not new_password:
                st.error("Please fill in all required fields.")

            elif new_password != confirm_password:
                st.error("Passwords do not match.")

            elif len(new_password) < 8:
                st.error(
                    "Password must contain at least 8 characters."
                )

            else:

                try:
                    register(new_email, new_password)

                    st.success(
                        "Account created successfully! "
                        "Please log in."
                    )

                except APIError as exc:
                    st.error(str(exc))
