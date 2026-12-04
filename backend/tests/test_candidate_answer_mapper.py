
from types import SimpleNamespace

import pytest

from app.agents.candidate_answer_mapper import CandidateAnswerMapper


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
        skills=["Python", "FastAPI", "SQL", "C++"],
        experience_years=0,
        preferred_roles=["Python Backend Developer"],
        preferred_locations=["Bangalore", "Mohali"],
    )


@pytest.fixture
def mapper():
    return CandidateAnswerMapper()


def make_field(
    label,
    name=None,
    tag="input",
    field_type="text",
    required=False,
    **kwargs,
):
    return {
        "tag": tag,
        "type": field_type,
        "name": name or "",
        "id": "",
        "label": label,
        "placeholder": "",
        "required": required,
        **kwargs,
    }


def test_maps_full_name(mapper, candidate):
    result = mapper.map_field(
        make_field("Full Name", "full_name"), candidate
    )
    assert result["candidate_field"] == "full_name"
    assert result["value"] == "Sahil Sharma"
    assert result["status"] == "MATCHED"


def test_maps_email(mapper, candidate):
    result = mapper.map_field(
        make_field("Email Address", "email", field_type="email"),
        candidate,
    )
    assert result["value"] == "sahil@example.com"
    assert result["status"] == "MATCHED"


def test_maps_phone(mapper, candidate):
    result = mapper.map_field(
        make_field("Mobile Number", "phone", field_type="tel"),
        candidate,
    )
    assert result["value"] == "9876543210"
    assert result["status"] == "MATCHED"


def test_maps_education_and_university(mapper, candidate):
    education = mapper.map_field(
        make_field("Highest Qualification"), candidate
    )
    university = mapper.map_field(
        make_field("University Name"), candidate
    )
    assert education["value"] == "B.Tech Computer Science"
    assert university["value"] == "Sardar Beant Singh State University"


def test_maps_graduation_year_and_cgpa(mapper, candidate):
    graduation = mapper.map_field(
        make_field("Year of Graduation"), candidate
    )
    cgpa = mapper.map_field(make_field("CGPA"), candidate)
    assert graduation["value"] == 2027
    assert cgpa["value"] == "8.48"


def test_maps_skills(mapper, candidate):
    result = mapper.map_field(
        make_field("Technical Skills"), candidate
    )
    assert result["value"] == ["Python", "FastAPI", "SQL", "C++"]
    assert result["status"] == "MATCHED"


def test_zero_experience_is_a_valid_value(mapper, candidate):
    result = mapper.map_field(
        make_field("Years of Experience"), candidate
    )
    assert result["value"] == 0
    assert result["status"] == "MATCHED"


def test_maps_preferred_role(mapper, candidate):
    result = mapper.map_field(
        make_field("Preferred Role"), candidate
    )
    assert result["value"] == ["Python Backend Developer"]
    assert result["status"] == "MATCHED"


def test_select_requires_exact_option_match(mapper, candidate):
    field = make_field(
        "University",
        tag="select",
        field_type="select-one",
        options=[
            {
                "label": "Sardar Beant Singh State University",
                "value": "sbssu",
            },
            {"label": "Other", "value": "other"},
        ],
    )
    result = mapper.map_field(field, candidate)
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["value"] == "Sardar Beant Singh State University"


def test_select_matches_exact_option_value(mapper, candidate):
    field = make_field(
        "Preferred Role",
        tag="select",
        field_type="select-one",
        options=[
            {
                "label": "Python Backend Developer",
                "value": "Python Backend Developer",
            },
        ],
    )
    result = mapper.map_field(field, candidate)
    assert result["status"] == "MATCHED"


def test_unknown_field_needs_input(mapper, candidate):
    result = mapper.map_field(
        make_field("Current Company"), candidate
    )
    assert result["status"] == "NEEDS_INPUT"
    assert result["value"] is None


def test_open_ended_field_requires_draft(mapper, candidate):
    result = mapper.map_field(
        make_field(
            "Why should we hire you?",
            tag="textarea",
            field_type="textarea",
        ),
        candidate,
    )
    assert result["status"] == "DRAFT_REQUIRED"
    assert result["value"] is None


def test_conflicting_field_signals_require_review(mapper, candidate):
    result = mapper.map_field(
        make_field(
            "Email Address",
            name="phone",
            field_type="email",
        ),
        candidate,
    )
    assert result["status"] == "NEEDS_INPUT"
    assert result["value"] is None


def test_missing_candidate_value_needs_input(mapper):
    incomplete_candidate = SimpleNamespace(
        full_name="Sahil Sharma",
        email=None,
    )
    result = mapper.map_field(
        make_field("Email Address"), incomplete_candidate
    )
    assert result["status"] == "NEEDS_INPUT"
    assert result["value"] is None


def test_map_form_returns_summary(mapper, candidate):
    inspection = {
        "fields": [
            make_field("Full Name"),
            make_field("Email Address"),
            make_field("Current Company"),
            make_field(
                "Why should we hire you?",
                tag="textarea",
                field_type="textarea",
            ),
        ]
    }
    result = mapper.map_form(inspection, candidate)
    assert result["field_count"] == 4
    assert result["summary"] == {
        "matched": 2,
        "review_required": 0,
        "needs_input": 1,
        "draft_required": 1,
    }


def test_map_form_rejects_missing_candidate(mapper):
    with pytest.raises(ValueError, match="Candidate profile"):
        mapper.map_form({"fields": []}, None)


def test_map_form_rejects_invalid_fields(mapper, candidate):
    with pytest.raises(ValueError, match="fields must be a list"):
        mapper.map_form({"fields": None}, candidate)


def test_mapper_does_not_modify_candidate(mapper, candidate):
    original_name = candidate.full_name
    original_skills = list(candidate.skills)

    mapper.map_form(
        {
            "fields": [
                make_field("Full Name"),
                make_field("Technical Skills"),
            ]
        },
        candidate,
    )

    assert candidate.full_name == original_name
    assert candidate.skills == original_skills
