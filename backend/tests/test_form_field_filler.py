
import copy

import pytest

from app.agents.form_field_filler import FormFieldFiller


def make_field(
    field_id="field-0",
    dom_index=0,
    tag="input",
    field_type="text",
    label="Full Name",
    name="full_name",
    element_id="full-name",
    **kwargs,
):
    return {
        "field_id": field_id,
        "dom_index": dom_index,
        "tag": tag,
        "type": field_type,
        "name": name,
        "id": element_id,
        "label": label,
        "placeholder": "",
        "required": False,
        "autocomplete": "",
        **kwargs,
    }


def make_mapping(field, value="Sahil Sharma", status="MATCHED"):
    return {
        "fields": [
            {
                "field": {
                    key: field.get(key)
                    for key in (
                        "field_id",
                        "dom_index",
                        "tag",
                        "type",
                        "name",
                        "id",
                        "label",
                        "required",
                    )
                },
                "candidate_field": "full_name",
                "source": "candidate.full_name",
                "value": value,
                "status": status,
                "reason": "Test mapping",
            }
        ]
    }


class FakeInspector:
    def __init__(self, fields):
        self.fields = copy.deepcopy(fields)

    def inspect(self, page):
        return {
            "fields": copy.deepcopy(self.fields),
            "actions": [],
            "field_count": len(self.fields),
            "action_count": 0,
        }


class FakeElementLocator:
    def __init__(self, element):
        self.element = element
        self.filled_value = None
        self.selected_value = None

    def evaluate(self, script):
        return {
            "tag": self.element["tag"],
            "type": self.element["type"],
            "name": self.element["name"],
            "id": self.element["id"],
            "disabled": False,
            "readOnly": False,
            "multiple": self.element.get("multiple", False),
            "visible": True,
        }

    def fill(self, value):
        self.filled_value = value

    def select_option(self, value):
        self.selected_value = value


class FakeCollectionLocator:
    def __init__(self, page):
        self.page = page

    def evaluate_all(self, script):
        return {
            "fields": copy.deepcopy(self.page.fields),
            "actions": [],
            "field_count": len(self.page.fields),
            "action_count": 0,
        }

    def nth(self, index):
        self.page.selected_index = index
        return self.page.element_locators[index]


class FakePage:
    def __init__(self, fields):
        self.fields = copy.deepcopy(fields)
        self.selected_index = None
        self.element_locators = [
            FakeElementLocator(field)
            for field in self.fields
        ]

    def locator(self, selector):
        return FakeCollectionLocator(self)


@pytest.fixture
def text_field():
    return make_field()


def test_fills_explicitly_approved_text_field(text_field):
    page = FakePage([text_field])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([text_field])
    )

    result = filler.fill_approved_fields(
        page,
        make_mapping(text_field),
        ["field-0"],
    )

    assert result["filled_count"] == 1
    assert result["rejected_count"] == 0
    assert result["failed_count"] == 0
    assert result["submission_performed"] is False

    assert page.selected_index == 0
    assert page.element_locators[0].filled_value == "Sahil Sharma"


def test_does_not_fill_unapproved_field(text_field):
    page = FakePage([text_field])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([text_field])
    )

    result = filler.fill_approved_fields(
        page,
        make_mapping(text_field),
        [],
    )

    assert result["filled_count"] == 0
    assert result["results"] == []
    assert page.selected_index is None
    assert page.element_locators[0].filled_value is None


def test_rejects_field_whose_identity_changed(text_field):
    changed_field = copy.deepcopy(text_field)
    changed_field["label"] = "Company Name"

    page = FakePage([changed_field])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([changed_field])
    )

    result = filler.fill_approved_fields(
        page,
        make_mapping(text_field),
        ["field-0"],
    )

    assert result["rejected_count"] == 1
    assert result["results"][0]["status"] == "REJECTED"
    assert page.selected_index is None


@pytest.mark.parametrize(
    "field_type",
    ["password", "file", "checkbox", "radio", "date", "hidden"],
)
def test_rejects_unsafe_input_types(text_field, field_type):
    unsafe_field = make_field(
        field_type=field_type,
    )

    page = FakePage([unsafe_field])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([unsafe_field])
    )

    result = filler.fill_approved_fields(
        page,
        make_mapping(unsafe_field),
        ["field-0"],
    )

    assert result["rejected_count"] == 1
    assert result["results"][0]["status"] == "REJECTED"
    assert page.selected_index is None


def test_rejects_textarea(text_field):
    textarea = make_field(
        tag="textarea",
        field_type="textarea",
    )

    page = FakePage([textarea])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([textarea])
    )

    result = filler.fill_approved_fields(
        page,
        make_mapping(textarea),
        ["field-0"],
    )

    assert result["rejected_count"] == 1
    assert page.selected_index is None


def test_rejects_list_value_for_text_field(text_field):
    page = FakePage([text_field])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([text_field])
    )

    result = filler.fill_approved_fields(
        page,
        make_mapping(
            text_field,
            value=["Python", "FastAPI", "SQL"],
        ),
        ["field-0"],
    )

    assert result["failed_count"] == 1
    assert result["results"][0]["status"] == "FAILED"
    assert page.element_locators[0].filled_value is None


def test_fills_exact_single_select_option():
    dropdown = make_field(
        tag="select",
        field_type="select-one",
        label="Experience",
        name="experience",
        element_id="experience",
        options=[
            {"label": "Fresher", "value": "0"},
            {"label": "1-2 years", "value": "1-2"},
        ],
        multiple=False,
    )

    page = FakePage([dropdown])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([dropdown])
    )

    result = filler.fill_approved_fields(
        page,
        make_mapping(dropdown, value="0"),
        ["field-0"],
    )

    assert result["filled_count"] == 1
    assert page.element_locators[0].selected_value == "0"


def test_rejects_select_value_not_in_options():
    dropdown = make_field(
        tag="select",
        field_type="select-one",
        label="Experience",
        name="experience",
        element_id="experience",
        options=[
            {"label": "Fresher", "value": "0"},
            {"label": "1-2 years", "value": "1-2"},
        ],
        multiple=False,
    )

    page = FakePage([dropdown])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([dropdown])
    )

    result = filler.fill_approved_fields(
        page,
        make_mapping(dropdown, value="5"),
        ["field-0"],
    )

    assert result["failed_count"] == 1
    assert page.element_locators[0].selected_value is None


def test_rejects_duplicate_approved_ids(text_field):
    page = FakePage([text_field])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([text_field])
    )

    with pytest.raises(ValueError, match="Duplicate"):
        filler.fill_approved_fields(
            page,
            make_mapping(text_field),
            ["field-0", "field-0"],
        )

    assert page.selected_index is None


def test_rejects_non_matched_suggestion(text_field):
    page = FakePage([text_field])

    filler = FormFieldFiller(
        form_inspector=FakeInspector([text_field])
    )

    result = filler.fill_approved_fields(
        page,
        make_mapping(text_field, status="REVIEW_REQUIRED"),
        ["field-0"],
    )

    assert result["rejected_count"] == 1
    assert page.selected_index is None


def test_rejects_missing_page(text_field):
    filler = FormFieldFiller(
        form_inspector=FakeInspector([text_field])
    )

    with pytest.raises(ValueError, match="browser page"):
        filler.fill_approved_fields(
            None,
            make_mapping(text_field),
            ["field-0"],
        )
