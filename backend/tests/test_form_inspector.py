
import pytest

from app.agents.form_inspector import FormInspector


class FakeLocator:
    def __init__(self, result):
        self.result = result
        self.selector = None
        self.script = None

    def evaluate_all(self, script):
        self.script = script
        return self.result


class FakePage:
    def __init__(self, result):
        self.result = result
        self.locator_instance = None

    def locator(self, selector):
        self.locator_instance = FakeLocator(self.result)
        self.locator_instance.selector = selector
        return self.locator_instance


def sample_result():
    return {
        "fields": [
            {
                "tag": "input",
                "type": "text",
                "name": "full_name",
                "id": "full-name",
                "label": "Full Name",
                "placeholder": "Enter your name",
                "required": True,
                "autocomplete": "name"
            },
            {
                "tag": "input",
                "type": "email",
                "name": "email",
                "id": "email",
                "label": "Email Address",
                "placeholder": "",
                "required": True,
                "autocomplete": "email"
            },
            {
                "tag": "textarea",
                "type": "textarea",
                "name": "cover_letter",
                "id": "cover-letter",
                "label": "Cover Letter",
                "placeholder": "Write here",
                "required": False,
                "autocomplete": ""
            },
            {
                "tag": "select",
                "type": "select-one",
                "name": "experience",
                "id": "experience",
                "label": "Experience",
                "placeholder": "",
                "required": True,
                "autocomplete": "",
                "multiple": False,
                "options": [
                    {"label": "Fresher", "value": "0"},
                    {"label": "1-2 years", "value": "1-2"}
                ]
            }
        ],
        "actions": [
            {
                "tag": "button",
                "type": "submit",
                "text": "Submit Application",
                "name": "",
                "id": "submit",
                "is_submit": True
            }
        ],
        "field_count": 4,
        "action_count": 1
    }


def test_inspects_form_fields():
    page = FakePage(sample_result())

    result = FormInspector().inspect(page)

    assert result["field_count"] == 4
    assert result["action_count"] == 1
    assert result["fields"][0]["name"] == "full_name"
    assert result["fields"][0]["required"] is True


def test_detects_input_types():
    page = FakePage(sample_result())

    result = FormInspector().inspect(page)

    types = [field["type"] for field in result["fields"]]

    assert "text" in types
    assert "email" in types
    assert "textarea" in types
    assert "select-one" in types


def test_extracts_dropdown_options():
    page = FakePage(sample_result())

    result = FormInspector().inspect(page)

    dropdown = next(
        field for field in result["fields"]
        if field["tag"] == "select"
    )

    assert len(dropdown["options"]) == 2
    assert dropdown["options"][0]["value"] == "0"


def test_identifies_submit_button_without_clicking():
    page = FakePage(sample_result())

    result = FormInspector().inspect(page)

    assert result["actions"][0]["is_submit"] is True
    assert result["actions"][0]["text"] == "Submit Application"


def test_uses_expected_dom_selector():
    page = FakePage(sample_result())

    FormInspector().inspect(page)

    assert page.locator_instance.selector == (
        "input, textarea, select, button"
    )


def test_handles_empty_form():
    empty_result = {
        "fields": [],
        "actions": [],
        "field_count": 0,
        "action_count": 0
    }

    result = FormInspector().inspect(FakePage(empty_result))

    assert result["fields"] == []
    assert result["actions"] == []
    assert result["field_count"] == 0


def test_rejects_missing_page():
    with pytest.raises(ValueError, match="valid browser page"):
        FormInspector().inspect(None)


def test_rejects_unexpected_inspection_result():
    page = FakePage(None)

    with pytest.raises(
        RuntimeError,
        match="Unexpected form inspection result"
    ):
        FormInspector().inspect(page)
