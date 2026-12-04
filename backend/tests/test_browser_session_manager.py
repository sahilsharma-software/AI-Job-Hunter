import threading
import time
from types import SimpleNamespace

import pytest

from app.services.browser_session_manager import BrowserSessionManager


TEST_USER_ID = 1
OTHER_USER_ID = 2


class FakeAssistant:
    def __init__(self):
        self.thread_ids = {
            "created": threading.get_ident(),
        }
        self.closed = False
        self.filled_ids = []

    def inspect_and_map(self, url, candidate):
        self.thread_ids["inspect"] = threading.get_ident()

        return {
            "navigation": {
                "url": url,
                "title": "Test Application",
                "http_status": 200,
            },
            "inspection": {
                "fields": [
                    {
                        "field_id": "field-0",
                        "tag": "input",
                        "type": "text",
                    },
                    {
                        "field_id": "field-1",
                        "tag": "input",
                        "type": "text",
                    },
                ],
                "actions": [],
            },
            "mapping": {
                "fields": [
                    {
                        "field": {"field_id": "field-0"},
                        "status": "MATCHED",
                        "value": candidate.full_name,
                    },
                    {
                        "field": {"field_id": "field-1"},
                        "status": "REVIEW_REQUIRED",
                        "value": None,
                    },
                ],
                "summary": {
                    "matched": 1,
                    "review_required": 1,
                },
            },
            "submission_performed": False,
        }

    def fill_approved_fields(self, approved_field_ids):
        self.thread_ids["fill"] = threading.get_ident()
        self.filled_ids = list(approved_field_ids)

        return {
            "results": [
                {
                    "field_id": field_id,
                    "status": "FILLED",
                    "reason": "Test fill successful.",
                }
                for field_id in approved_field_ids
            ],
            "filled_count": len(approved_field_ids),
            "rejected_count": 0,
            "failed_count": 0,
            "submission_performed": False,
        }

    def close(self):
        self.thread_ids["closed"] = threading.get_ident()
        self.closed = True


@pytest.fixture
def candidate():
    return SimpleNamespace(
        id=101,
        full_name="Test Candidate",
    )


@pytest.fixture
def assistants():
    return []


@pytest.fixture
def manager(assistants):
    def factory():
        assistant = FakeAssistant()
        assistants.append(assistant)
        return assistant

    instance = BrowserSessionManager(
        assistant_factory=factory,
        session_ttl_seconds=60,
        cleanup_interval_seconds=0,
    )

    yield instance

    instance.shutdown()


def create_session(manager, candidate, user_id=TEST_USER_ID):
    return manager.create_session(
        application_id=501,
        candidate=candidate,
        url="https://example.com/application",
        user_id=user_id,
    )


def test_creates_independent_browser_session(manager, candidate):
    result = create_session(manager, candidate)

    assert result["session_id"]
    assert result["application_id"] == 501
    assert result["candidate_id"] == 101
    assert result["inspection"]["fields"]
    assert result["mapping"]["fields"]
    assert result["submission_performed"] is False
    assert manager.active_session_count == 1


def test_each_session_uses_a_different_worker_thread(
    manager,
    candidate,
    assistants,
):
    first = create_session(manager, candidate)
    second = create_session(manager, candidate)

    assert first["session_id"] != second["session_id"]

    first_thread = assistants[0].thread_ids["inspect"]
    second_thread = assistants[1].thread_ids["inspect"]

    assert first_thread != second_thread


def test_inspection_and_filling_run_on_same_worker_thread(
    manager,
    candidate,
    assistants,
):
    result = create_session(manager, candidate)

    manager.approve_fields(
        result["session_id"],
        ["field-0"],
        user_id=TEST_USER_ID,
    )

    manager.fill_approved_fields(
        result["session_id"],
        user_id=TEST_USER_ID,
    )

    assistant = assistants[0]

    assert assistant.thread_ids["inspect"] == assistant.thread_ids["fill"]
    assert assistant.thread_ids["fill"] == assistant.thread_ids["created"]


def test_rejects_approval_of_unmatched_field(manager, candidate):
    result = create_session(manager, candidate)

    with pytest.raises(ValueError, match="MATCHED"):
        manager.approve_fields(
            result["session_id"],
            ["field-1"],
            user_id=TEST_USER_ID,
        )


def test_rejects_unknown_field_id(manager, candidate):
    result = create_session(manager, candidate)

    with pytest.raises(ValueError, match="MATCHED"):
        manager.approve_fields(
            result["session_id"],
            ["unknown-field"],
            user_id=TEST_USER_ID,
        )


def test_rejects_duplicate_approval_ids(manager, candidate):
    result = create_session(manager, candidate)

    with pytest.raises(ValueError, match="Duplicate"):
        manager.approve_fields(
            result["session_id"],
            ["field-0", "field-0"],
            user_id=TEST_USER_ID,
        )


def test_requires_approval_before_filling(manager, candidate):
    result = create_session(manager, candidate)

    with pytest.raises(ValueError, match="explicitly approved"):
        manager.fill_approved_fields(
            result["session_id"],
            user_id=TEST_USER_ID,
        )


def test_fills_only_approved_fields(
    manager,
    candidate,
    assistants,
):
    result = create_session(manager, candidate)

    manager.approve_fields(
        result["session_id"],
        ["field-0"],
        user_id=TEST_USER_ID,
    )

    fill_result = manager.fill_approved_fields(
        result["session_id"],
        user_id=TEST_USER_ID,
    )

    assert assistants[0].filled_ids == ["field-0"]
    assert fill_result["filled_count"] == 1
    assert fill_result["submission_performed"] is False


def test_approval_is_consumed_after_fill(manager, candidate):
    result = create_session(manager, candidate)

    manager.approve_fields(
        result["session_id"],
        ["field-0"],
        user_id=TEST_USER_ID,
    )

    manager.fill_approved_fields(
        result["session_id"],
        user_id=TEST_USER_ID,
    )

    with pytest.raises(ValueError, match="explicitly approved"):
        manager.fill_approved_fields(
            result["session_id"],
            user_id=TEST_USER_ID,
        )


def test_sessions_are_isolated(manager, candidate):
    first = create_session(manager, candidate)
    second = create_session(manager, candidate)

    manager.approve_fields(
        first["session_id"],
        ["field-0"],
        user_id=TEST_USER_ID,
    )

    first_state = manager.get_session(
        first["session_id"],
        user_id=TEST_USER_ID,
    )
    second_state = manager.get_session(
        second["session_id"],
        user_id=TEST_USER_ID,
    )

    assert first_state["approved_field_ids"] == ["field-0"]
    assert second_state["approved_field_ids"] == []


def test_snapshot_changes_do_not_modify_server_state(manager, candidate):
    result = create_session(manager, candidate)

    result["mapping"]["fields"].clear()
    result["inspection"]["fields"].clear()

    saved = manager.get_session(
        result["session_id"],
        user_id=TEST_USER_ID,
    )

    assert len(saved["mapping"]["fields"]) == 2
    assert len(saved["inspection"]["fields"]) == 2


def test_closes_browser_session(manager, candidate, assistants):
    result = create_session(manager, candidate)

    closed = manager.close_session(
        result["session_id"],
        user_id=TEST_USER_ID,
    )

    assert closed is True
    assert assistants[0].closed is True
    assert manager.active_session_count == 0

    with pytest.raises(LookupError, match="not found"):
        manager.get_session(
            result["session_id"],
            user_id=TEST_USER_ID,
        )


def test_other_user_cannot_access_session(manager, candidate):
    result = create_session(manager, candidate)

    with pytest.raises(LookupError, match="not found"):
        manager.get_session(
            result["session_id"],
            user_id=OTHER_USER_ID,
        )

    # The real owner can still retrieve it.
    owner_session = manager.get_session(
        result["session_id"],
        user_id=TEST_USER_ID,
    )

    assert owner_session["session_id"] == result["session_id"]


def test_other_user_cannot_approve_session(manager, candidate):
    result = create_session(manager, candidate)

    with pytest.raises(LookupError, match="not found"):
        manager.approve_fields(
            result["session_id"],
            ["field-0"],
            user_id=OTHER_USER_ID,
        )

    owner_session = manager.get_session(
        result["session_id"],
        user_id=TEST_USER_ID,
    )

    assert owner_session["approved_field_ids"] == []


def test_other_user_cannot_fill_session(manager, candidate):
    result = create_session(manager, candidate)

    manager.approve_fields(
        result["session_id"],
        ["field-0"],
        user_id=TEST_USER_ID,
    )

    with pytest.raises(LookupError, match="not found"):
        manager.fill_approved_fields(
            result["session_id"],
            user_id=OTHER_USER_ID,
        )

    assert manager.get_session(
        result["session_id"],
        user_id=TEST_USER_ID,
    )["approved_field_ids"] == ["field-0"]


def test_other_user_cannot_close_session(
    manager,
    candidate,
    assistants,
):
    result = create_session(manager, candidate)

    with pytest.raises(LookupError, match="not found"):
        manager.close_session(
            result["session_id"],
            user_id=OTHER_USER_ID,
        )

    assert manager.active_session_count == 1
    assert assistants[0].closed is False

    assert manager.close_session(
        result["session_id"],
        user_id=TEST_USER_ID,
    ) is True


def test_rejects_invalid_user_id_when_creating_session(manager, candidate):
    with pytest.raises(ValueError):
        manager.create_session(
            application_id=501,
            candidate=candidate,
            url="https://example.com/application",
            user_id=0,
        )


def test_cleanup_closes_expired_sessions(candidate):
    assistants = []

    def factory():
        assistant = FakeAssistant()
        assistants.append(assistant)
        return assistant

    manager = BrowserSessionManager(
        assistant_factory=factory,
        session_ttl_seconds=0.05,
        cleanup_interval_seconds=0,
    )

    try:
        result = create_session(manager, candidate)

        time.sleep(0.08)

        closed_count = manager.cleanup_expired_sessions()

        assert closed_count == 1
        assert assistants[0].closed is True
        assert manager.active_session_count == 0

        with pytest.raises(LookupError, match="not found"):
            manager.get_session(
                result["session_id"],
                user_id=TEST_USER_ID,
            )

    finally:
        manager.shutdown()


def test_rejects_expired_session_access(candidate):
    manager = BrowserSessionManager(
        assistant_factory=FakeAssistant,
        session_ttl_seconds=0.05,
        cleanup_interval_seconds=0,
    )

    try:
        result = create_session(manager, candidate)

        time.sleep(0.08)

        with pytest.raises(LookupError, match="expired"):
            manager.get_session(
                result["session_id"],
                user_id=TEST_USER_ID,
            )

    finally:
        manager.shutdown()


def test_shutdown_closes_all_active_sessions(
    manager,
    candidate,
    assistants,
):
    create_session(manager, candidate)
    create_session(manager, candidate)

    manager.shutdown()

    assert manager.active_session_count == 0
    assert all(assistant.closed for assistant in assistants)