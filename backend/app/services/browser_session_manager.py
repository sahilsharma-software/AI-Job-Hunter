
import copy
import queue
import secrets
import threading
import time

from concurrent.futures import Future
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional

from app.agents.application_form_assistant import (
    ApplicationFormAssistant,
)
from app.integrations.browser.browser_manager import BrowserManager


class BrowserSessionWorker:
    """
    Owns one ApplicationFormAssistant and its Playwright browser.

    All Playwright operations happen on this worker's dedicated thread.
    Other threads communicate with it through a command queue.
    """

    def __init__(
        self,
        assistant_factory: Optional[Callable] = None,
        startup_timeout_seconds: int = 30,
    ):
        self._assistant_factory = (
            assistant_factory or self._default_assistant_factory
        )

        self._commands = queue.Queue()
        self._state_lock = threading.Lock()
        self._accepting_commands = True
        self._ready = Future()

        self._thread = threading.Thread(
            target=self._run,
            name=f"browser-session-{secrets.token_hex(6)}",
            daemon=True,
        )

        self._thread.start()

        try:
            self._ready.result(timeout=startup_timeout_seconds)
        except Exception:
            self.close()
            raise

    @staticmethod
    def _default_assistant_factory():
        browser = BrowserManager(headless=True)

        return ApplicationFormAssistant(
            browser_manager=browser,
        )

    def _run(self):
        assistant = None

        try:
            assistant = self._assistant_factory()
            self._ready.set_result(True)

            while True:
                command = self._commands.get()

                if command is None:
                    break

                method_name, args, future = command

                if future.cancelled():
                    continue

                try:
                    if method_name == "inspect":
                        result = assistant.inspect_and_map(*args)

                    elif method_name == "fill":
                        result = assistant.fill_approved_fields(*args)

                    else:
                        raise ValueError("Unsupported browser command.")

                    future.set_result(result)

                except Exception as exc:
                    future.set_exception(exc)

        except Exception as exc:
            if not self._ready.done():
                self._ready.set_exception(exc)

        finally:
            if assistant is not None:
                try:
                    assistant.close()
                except Exception:
                    pass

    def _call(self, method_name, *args, timeout_seconds=60):
        future = Future()

        with self._state_lock:
            if not self._accepting_commands:
                raise RuntimeError("Browser session worker is closed.")

            if not self._thread.is_alive():
                raise RuntimeError("Browser session worker is not running.")

            self._commands.put(
                (method_name, args, future)
            )

        return future.result(timeout=timeout_seconds)

    def inspect(self, url, candidate):
        return self._call(
            "inspect",
            url,
            candidate,
        )

    def fill(self, approved_field_ids):
        return self._call(
            "fill",
            approved_field_ids,
        )

    def close(self):
        with self._state_lock:
            if self._accepting_commands:
                self._accepting_commands = False
                self._commands.put(None)

        if threading.current_thread() is not self._thread:
            self._thread.join(timeout=15)

        if self._thread.is_alive():
            raise RuntimeError(
                "Browser worker did not stop within the shutdown timeout."
            )


@dataclass
class BrowserSession:
    session_id: str
    application_id: int
    candidate_id: int
    user_id: int
    worker: BrowserSessionWorker
    inspection: dict
    mapping: dict

    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    last_activity: float = field(default_factory=time.monotonic)

    approved_field_ids: set = field(default_factory=set)

    operation_lock: threading.RLock = field(
        default_factory=threading.RLock
    )

    active: bool = True


class BrowserSessionManager:
    """
    Manages independent browser sessions in the current server process.

    Every session is bound to the user who created it. All public session
    operations require that same user ID.

    Session metadata and Playwright objects remain in server memory.
    No candidate values, mappings, or browser objects are accepted
    from the caller during the fill operation.
    """

    def __init__(
        self,
        assistant_factory=None,
        session_ttl_seconds=900,
        cleanup_interval_seconds=30,
    ):
        if session_ttl_seconds <= 0:
            raise ValueError("Session TTL must be positive.")

        if cleanup_interval_seconds < 0:
            raise ValueError("Cleanup interval cannot be negative.")

        self.session_ttl_seconds = session_ttl_seconds
        self.assistant_factory = assistant_factory

        self._sessions = {}
        self._lock = threading.RLock()
        self._shutdown_event = threading.Event()
        self._cleanup_thread = None

        if cleanup_interval_seconds > 0:
            self._cleanup_thread = threading.Thread(
                target=self._cleanup_loop,
                args=(cleanup_interval_seconds,),
                name="browser-session-cleanup",
                daemon=True,
            )
            self._cleanup_thread.start()

    def create_session(
        self,
        application_id: int,
        candidate,
        url: str,
        user_id: int,
    ) -> dict:
        if not isinstance(application_id, int) or application_id <= 0:
            raise ValueError("A valid application ID is required.")

        if not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("A valid user ID is required.")

        if candidate is None or not getattr(candidate, "id", None):
            raise ValueError("A valid candidate profile is required.")

        if not isinstance(url, str) or not url.strip():
            raise ValueError("A valid application URL is required.")

        worker = BrowserSessionWorker(
            assistant_factory=self.assistant_factory,
        )

        try:
            result = worker.inspect(url, candidate)

            inspection = result.get("inspection")
            mapping = result.get("mapping")

            if not isinstance(inspection, dict):
                raise ValueError("Form inspection returned invalid data.")

            if not isinstance(mapping, dict):
                raise ValueError("Candidate mapping returned invalid data.")

            if not isinstance(mapping.get("fields"), list):
                raise ValueError("Candidate mapping fields are invalid.")

            session = BrowserSession(
                session_id=secrets.token_urlsafe(32),
                application_id=application_id,
                candidate_id=candidate.id,
                user_id=user_id,
                worker=worker,
                inspection=copy.deepcopy(inspection),
                mapping=copy.deepcopy(mapping),
            )

            with self._lock:
                if self._shutdown_event.is_set():
                    raise RuntimeError(
                        "Browser session manager is shutting down."
                    )

                self._sessions[session.session_id] = session

            return self._snapshot(session)

        except Exception:
            worker.close()
            raise

    def _get_session(self, session_id, user_id):
        if (
            not isinstance(session_id, str)
            or not session_id
            or not isinstance(user_id, int)
            or user_id <= 0
        ):
            raise LookupError("Browser session not found.")

        with self._lock:
            session = self._sessions.get(session_id)

        if session is None or session.user_id != user_id:
            raise LookupError("Browser session not found.")

        return session

    def _snapshot(self, session):
        return {
            "session_id": session.session_id,
            "application_id": session.application_id,
            "candidate_id": session.candidate_id,
            "created_at": session.created_at.isoformat(),
            "expires_in_seconds": max(
                0,
                int(
                    self.session_ttl_seconds
                    - (time.monotonic() - session.last_activity)
                ),
            ),
            "inspection": copy.deepcopy(session.inspection),
            "mapping": copy.deepcopy(session.mapping),
            "approved_field_ids": sorted(
                session.approved_field_ids
            ),
            "submission_performed": False,
        }

    def get_session(self, session_id, user_id):
        session = self._get_session(session_id, user_id)

        with session.operation_lock:
            self._ensure_active(session)
            session.last_activity = time.monotonic()

            return self._snapshot(session)

    def approve_fields(self, session_id, field_ids, user_id):
        session = self._get_session(session_id, user_id)

        if not isinstance(field_ids, (list, tuple)):
            raise ValueError("Field IDs must be provided as a list.")

        if any(
            not isinstance(field_id, str) or not field_id.strip()
            for field_id in field_ids
        ):
            raise ValueError("Every field ID must be a non-empty string.")

        if len(field_ids) != len(set(field_ids)):
            raise ValueError("Duplicate field IDs are not allowed.")

        with session.operation_lock:
            self._ensure_active(session)

            mapped_fields = session.mapping.get("fields", [])

            matched_ids = {
                item.get("field", {}).get("field_id")
                for item in mapped_fields
                if isinstance(item, dict)
                and isinstance(item.get("field"), dict)
                and item.get("status") == "MATCHED"
            }

            invalid_ids = set(field_ids) - matched_ids

            if invalid_ids:
                raise ValueError(
                    "Only existing MATCHED fields can be approved."
                )

            session.approved_field_ids = set(field_ids)
            session.last_activity = time.monotonic()

            return {
                "session_id": session.session_id,
                "approved_field_ids": sorted(
                    session.approved_field_ids
                ),
                "approved_count": len(session.approved_field_ids),
                "submission_performed": False,
            }

    def fill_approved_fields(self, session_id, user_id):
        session = self._get_session(session_id, user_id)

        with session.operation_lock:
            self._ensure_active(session)

            if not session.approved_field_ids:
                raise ValueError(
                    "No fields have been explicitly approved."
                )

            approved_ids = sorted(session.approved_field_ids)

            # Consume approvals before filling. A failed operation
            # requires the user to approve the fields again.
            session.approved_field_ids.clear()
            session.last_activity = time.monotonic()

            result = session.worker.fill(approved_ids)

            result["submission_performed"] = False
            result["message"] = (
                "Approved fields were processed. Review the form "
                "manually. No buttons were clicked and no application "
                "was submitted."
            )

            return result

    def _ensure_active(self, session):
        if not session.active:
            raise LookupError("Browser session not found.")

        elapsed = time.monotonic() - session.last_activity

        if elapsed >= self.session_ttl_seconds:
            raise LookupError("Browser session has expired.")

    def close_session(self, session_id, user_id):
        session = self._get_session(session_id, user_id)

        return self._close_session(session, force=True)

    def _close_session(self, session, force=False):
        with session.operation_lock:
            with self._lock:
                current = self._sessions.get(session.session_id)

                if current is not session:
                    return False

                if not force:
                    elapsed = time.monotonic() - session.last_activity

                    if elapsed < self.session_ttl_seconds:
                        return False

                session.active = False
                session.approved_field_ids.clear()

                del self._sessions[session.session_id]

            session.worker.close()

            return True

    def cleanup_expired_sessions(self):
        with self._lock:
            sessions = list(self._sessions.values())

        closed_count = 0

        for session in sessions:
            try:
                if self._close_session(session, force=False):
                    closed_count += 1
            except Exception:
                # Continue cleaning other sessions if one worker fails.
                continue

        return closed_count

    def _cleanup_loop(self, interval_seconds):
        while not self._shutdown_event.wait(interval_seconds):
            self.cleanup_expired_sessions()

    def shutdown(self):
        self._shutdown_event.set()

        if (
            self._cleanup_thread is not None
            and threading.current_thread() is not self._cleanup_thread
        ):
            self._cleanup_thread.join(timeout=5)

        with self._lock:
            sessions = list(self._sessions.values())

        for session in sessions:
            try:
                self._close_session(session, force=True)
            except Exception:
                continue

    @property
    def active_session_count(self):
        with self._lock:
            return len(self._sessions)
