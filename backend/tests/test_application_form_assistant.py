
from types import SimpleNamespace

import pytest

from app.agents.application_form_assistant import (
    ApplicationFormAssistant,
)


class FakeLocator:
    def __init__(self, result):
        self.result = result

    def evaluate_all(self, script):
        return self.result


class FakePage:
    def __init__(self, result):
        self.result = result
        self.locator_called = False

    def locator(self, selector):
        self.locator_called = True
        return FakeLocator(self.result)


class FakeBrowserManager:
    def __init__(self, page=None):
        self.page = page
        self.start_count = 0
        self.opened_urls = []
        self.close_called = False

    def start(self):
        self.start_count += 1
        self.page = FakePage(sample_inspection())
        return self

    def open_url(self, url):
        self.opened_urls.append(url)

        return {
            "url": url,
            "title": "Application Form",
            "http_status": 200,
        }

    def close(self):
        self.close_called = True
        self.page = None


class FakeFiller:
    def __init__(self):
        self.calls = []

    def fill_approved_fields(
        self,
        page,
        mapping,
        approved_field_ids,
    ):
        self.calls.append({
            "page": page,
            "mapping": mapping,
            "approved_field_ids": approved_field_ids,
        })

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


def sample_inspection():
    return {
        "fields": [
            {
                "field_id": "field-0",
                "dom_index": 0,
                "tag": "input",
                "type": "text",
                "name": "full_name",
                "id": "full-name",
                "label": "Full Name",
                "placeholder": "",
                "required": True,
                "autocomplete": "name",
            },
            {
                "field_id": "field-1",
                "dom_index": 1,
                "tag": "input",
                "type": "email",
                "name": "email",
                "id": "email",
                "label": "Email Address",
                "placeholder": "",
                "required": True,
                "autocomplete": "email",
            },
            {
                "field_id": "field-2",
                "dom_index": 2,
                "tag": "textarea",
                "type": "textarea",
                "name": "cover_letter",
                "id": "cover-letter",
                "label": "Why should we hire you?",
                "placeholder": "",
                "required": False,
                "autocomplete": "",
            },
        ],
        "actions": [
            {
                "tag": "button",
                "type": "submit",
                "text": "Submit Application",
                "name": "",
                "id": "submit",
                "is_submit": True,
            }
        ],
        "field_count": 3,
        "action_count": 1,
    }


@pytest.fixture
def candidate():
    return SimpleNamespace(
        full_name="Sahil Sharma",
        email="sahil@example.com",
        phone="9876543210",
        education="B.Tech Computer Science",
        university="Sardar Beant Singh State University",
        graduation_year=2027,
        cgpa="8.48",
        skills=["Python", "FastAPI", "SQL"],
        experience_years=0,
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore", "Mohali"],
    )


@pytest.fixture
def assistant():
    browser = FakeBrowserManager()
    filler = FakeFiller()

    instance = ApplicationFormAssistant(
        browser_manager=browser,
        field_filler=filler,
    )

    return instance, browser, filler


def test_inspects_and_maps_application_form(assistant, candidate):
    instance, browser, filler = assistant

    result = instance.inspect_and_map(
        "https://example.com/careers",
        candidate,
    )

    assert browser.start_count == 1
    assert browser.opened_urls == [
        "https://example.com/careers"
    ]

    assert result["inspection"]["field_count"] == 3

    assert result["mapping"]["summary"] == {
        "matched": 2,
        "review_required": 0,
        "needs_input": 0,
        "draft_required": 1,
    }

    assert result["mapping"]["fields"][0]["value"] == "Sahil Sharma"
    assert result["mapping"]["fields"][1]["value"] == "sahil@example.com"

    assert filler.calls == []


def test_does_not_submit_application(assistant, candidate):
    instance, browser, filler = assistant

    result = instance.inspect_and_map(
        "https://example.com/careers",
        candidate,
    )

    assert result["submission_performed"] is False
    assert result["inspection"]["actions"][0]["is_submit"] is True

    assert browser.opened_urls == [
        "https://example.com/careers"
    ]

    assert filler.calls == []


def test_reuses_existing_browser_session(assistant, candidate):
    instance, browser, filler = assistant

    browser.page = FakePage(sample_inspection())

    instance.inspect_and_map(
        "https://example.com/careers",
        candidate,
    )

    assert browser.start_count == 0


def test_rejects_missing_candidate(assistant):
    instance, browser, filler = assistant

    with pytest.raises(
        ValueError,
        match="Candidate profile is required",
    ):
        instance.inspect_and_map(
            "https://example.com/careers",
            None,
        )

    assert browser.start_count == 0
    assert browser.opened_urls == []


def test_rejects_empty_url(assistant, candidate):
    instance, browser, filler = assistant

    with pytest.raises(
        ValueError,
        match="application URL is required",
    ):
        instance.inspect_and_map("", candidate)

    assert browser.start_count == 0


def test_closes_browser_session(assistant):
    instance, browser, filler = assistant

    instance.close()

    assert browser.close_called is True


def test_fills_only_explicitly_approved_field_ids(
    assistant,
    candidate,
):
    instance, browser, filler = assistant

    instance.inspect_and_map(
        "https://example.com/careers",
        candidate,
    )

    result = instance.fill_approved_fields(
        ["field-0"]
    )

    assert len(filler.calls) == 1

    call = filler.calls[0]

    assert call["page"] is browser.page
    assert call["approved_field_ids"] == ["field-0"]

    assert result["filled_count"] == 1
    assert result["submission_performed"] is False


def test_does_not_accept_mapping_from_caller(
    assistant,
    candidate,
):
    instance, browser, filler = assistant

    instance.inspect_and_map(
        "https://example.com/careers",
        candidate,
    )

    result = instance.fill_approved_fields(
        ["field-1"]
    )

    assert result["filled_count"] == 1

    # The internally generated mapping is used.
    assert filler.calls[0]["mapping"] is instance._last_mapping


def test_rejects_filling_before_inspection(assistant):
    instance, browser, filler = assistant

    with pytest.raises(
        ValueError,
        match="Inspect and map",
    ):
        instance.fill_approved_fields(["field-0"])

    assert filler.calls == []


def test_rejects_filling_after_browser_page_changes(
    assistant,
    candidate,
):
    instance, browser, filler = assistant

    instance.inspect_and_map(
        "https://example.com/careers",
        candidate,
    )

    browser.page = FakePage(sample_inspection())

    with pytest.raises(
        ValueError,
        match="browser page changed",
    ):
        instance.fill_approved_fields(["field-0"])

    assert filler.calls == []


def test_clears_inspection_state_when_browser_closes(
    assistant,
    candidate,
):
    instance, browser, filler = assistant

    instance.inspect_and_map(
        "https://example.com/careers",
        candidate,
    )

    instance.close()

    with pytest.raises(
        ValueError,
        match="Inspect and map",
    ):
        instance.fill_approved_fields(["field-0"])

    assert browser.close_called is True
    assert filler.calls == []
