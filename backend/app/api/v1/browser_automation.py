
from fastapi import APIRouter, Depends, HTTPException, Request
from playwright.sync_api import Error as PlaywrightError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.browser_automation import BrowserSessionApproveRequest
from app.services.browser_automation_service import (
    create_browser_session,
    inspect_application_form,
)


router = APIRouter(
    prefix="/browser-automation",
    tags=["Browser Automation"],
)


def _get_session_manager(request: Request):
    manager = getattr(
        request.app.state,
        "browser_session_manager",
        None,
    )

    if manager is None:
        raise HTTPException(
            status_code=503,
            detail="Browser session manager is not available",
        )

    return manager


@router.post("/{application_id}/inspect-form")
def inspect_form(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Legacy read-only inspection endpoint; it does not fill or submit."""
    try:
        return inspect_application_form(
            db=db,
            application_id=application_id,
            user_id=current_user.id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except PlaywrightError as exc:
        raise HTTPException(
            status_code=502,
            detail="Unable to inspect the external application page",
        ) from exc


@router.post("/{application_id}/sessions")
def create_session(
    application_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Inspect an owned application and keep its browser session open."""
    manager = _get_session_manager(request)

    try:
        return create_browser_session(
            db=db,
            application_id=application_id,
            user_id=current_user.id,
            session_manager=manager,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except PlaywrightError as exc:
        raise HTTPException(
            status_code=502,
            detail="Unable to inspect the external application page",
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to start the browser session",
        ) from exc


@router.get("/sessions/{session_id}")
def get_session(
    session_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Return the current inspection and field mapping for an owned session."""
    manager = _get_session_manager(request)

    try:
        return manager.get_session(
            session_id=session_id,
            user_id=current_user.id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc


@router.post("/sessions/{session_id}/approve")
def approve_session_fields(
    session_id: str,
    body: BrowserSessionApproveRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Approve only existing MATCHED field IDs for the next fill operation."""
    manager = _get_session_manager(request)

    try:
        return manager.approve_fields(
            session_id=session_id,
            field_ids=body.field_ids,
            user_id=current_user.id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


@router.post("/sessions/{session_id}/fill")
def fill_session_fields(
    session_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Fill approved fields only; never click buttons or submit the form."""
    manager = _get_session_manager(request)

    try:
        return manager.fill_approved_fields(
            session_id=session_id,
            user_id=current_user.id,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except PlaywrightError as exc:
        raise HTTPException(
            status_code=502,
            detail="Unable to fill the approved form fields",
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Browser session operation failed",
        ) from exc


@router.delete("/sessions/{session_id}")
def close_session(
    session_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Close an owned browser session and release its resources."""
    manager = _get_session_manager(request)

    try:
        closed = manager.close_session(
            session_id=session_id,
            user_id=current_user.id,
        )

        return {
            "session_id": session_id,
            "closed": closed,
            "submission_performed": False,
        }
    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to close the browser session",
        ) from exc
