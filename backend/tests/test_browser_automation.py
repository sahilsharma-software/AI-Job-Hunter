
from sqlalchemy.orm import Session, joinedload

from app.agents.application_form_assistant import ApplicationFormAssistant
from app.integrations.browser.browser_manager import BrowserManager
from app.models.application import Application
from app.models.candidate import Candidate


def _get_application_for_browser(
    db: Session,
    application_id: int,
    user_id: int,
):
    """
    Load an application only when it belongs to the requesting user.
    """
    application = (
        db.query(Application)
        .join(
            Candidate,
            Application.candidate_id == Candidate.id,
        )
        .options(
            joinedload(Application.candidate),
            joinedload(Application.job),
        )
        .filter(
            Application.id == application_id,
            Candidate.user_id == user_id,
        )
        .first()
    )

    if application is None:
        raise LookupError("Application not found")

    if application.candidate is None:
        raise ValueError("Candidate profile is not available")

    if application.job is None:
        raise ValueError("Job information is not available")

    if (
        not isinstance(application.job.job_url, str)
        or not application.job.job_url.strip()
    ):
        raise ValueError("Application job URL is missing")

    return application


def inspect_application_form(
    db: Session,
    application_id: int,
    user_id: int,
) -> dict:
    """
    Inspect an owned application form without filling fields or submitting.

    This legacy endpoint remains read-only and closes its browser after
    inspection. Use the session endpoints for a browser that stays open.
    """
    application = _get_application_for_browser(
        db=db,
        application_id=application_id,
        user_id=user_id,
    )

    browser_manager = BrowserManager(headless=True)
    assistant = ApplicationFormAssistant(
        browser_manager=browser_manager,
    )

    try:
        result = assistant.inspect_and_map(
            url=application.job.job_url,
            candidate=application.candidate,
        )

        return {
            "application_id": application.id,
            "job_title": application.job.title,
            "company": application.job.company,
            "result": result,
        }
    finally:
        assistant.close()


def create_browser_session(
    db: Session,
    application_id: int,
    user_id: int,
    session_manager,
) -> dict:
    """
    Create an inspected browser session for an owned saved application.

    The application URL and candidate profile are loaded from the database.
    """
    application = _get_application_for_browser(
        db=db,
        application_id=application_id,
        user_id=user_id,
    )

    result = session_manager.create_session(
        application_id=application.id,
        candidate=application.candidate,
        url=application.job.job_url,
        user_id=user_id,
    )

    return {
        **result,
        "job_title": application.job.title,
        "company": application.job.company,
    }
