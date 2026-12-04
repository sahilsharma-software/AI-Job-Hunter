
import re
from typing import Any


class CandidateAnswerMapper:
    """
    Maps inspected application form fields to known candidate profile data.

    This module is read-only:
    - It does not modify the candidate.
    - It does not interact with a browser.
    - It does not generate or invent answers.
    - MATCHED is a suggestion, not authorization to fill.
    """

    FIELD_ALIASES = {
        "full_name": (
            "full name", "candidate name", "applicant name",
            "your name", "name",
        ),
        "email": ("email", "email address", "e mail"),
        "phone": (
            "phone", "phone number", "mobile",
            "mobile number", "contact number",
        ),
        "education": (
            "education", "degree", "qualification",
            "highest qualification",
        ),
        "university": ("university", "college", "institution"),
        "graduation_year": (
            "graduation year", "year of graduation", "passing year",
        ),
        "cgpa": ("cgpa", "gpa"),
        "skills": ("skills", "technical skills", "skill set"),
        "experience_years": (
            "years of experience", "total experience",
            "experience in years", "work experience years",
        ),
        "preferred_roles": (
            "preferred role", "desired role", "role preference",
        ),
        "preferred_locations": (
            "preferred location", "desired location",
            "preferred work location",
        ),
    }

    def _normalize(self, value: Any) -> str:
        if value is None:
            return ""

        value = str(value).lower().strip()
        value = re.sub(r"[_\-]+", " ", value)
        value = re.sub(r"[^a-z0-9\s]", " ", value)
        return re.sub(r"\s+", " ", value).strip()

    def _get_candidate_value(self, candidate, field_name):
        if isinstance(candidate, dict):
            return candidate.get(field_name)

        return getattr(candidate, field_name, None)

    def _get_candidate_source(self, candidate, field_name):
        return f"candidate.{field_name}"

    def _identify_candidate_field(self, form_field: dict) -> str | None:
        signals = [
            form_field.get("label"),
            form_field.get("name"),
            form_field.get("id"),
            form_field.get("placeholder"),
        ]

        signal_matches = []

        for raw_signal in signals:
            signal = self._normalize(raw_signal)

            if not signal:
                continue

            matches = []

            for candidate_field, aliases in self.FIELD_ALIASES.items():
                for alias in aliases:
                    normalized_alias = self._normalize(alias)

                    if not normalized_alias:
                        continue

                    if normalized_alias == "name" and signal != "name":
                        continue

                    if (
                        signal == normalized_alias
                        or normalized_alias in signal
                    ):
                        matches.append(
                            (len(normalized_alias), candidate_field)
                        )

            if not matches:
                continue

            longest_match = max(length for length, _ in matches)

            best_fields = {
                candidate_field
                for length, candidate_field in matches
                if length == longest_match
            }

            if len(best_fields) == 1:
                signal_matches.append(next(iter(best_fields)))
            else:
                return None

        unique_matches = set(signal_matches)

        if len(unique_matches) != 1:
            return None

        return next(iter(unique_matches))

    def _base_result(self, form_field: dict) -> dict:
        return {
            "field": {
                "field_id": form_field.get("field_id"),
                "dom_index": form_field.get("dom_index"),
                "tag": form_field.get("tag"),
                "type": form_field.get("type"),
                "name": form_field.get("name"),
                "id": form_field.get("id"),
                "label": form_field.get("label"),
                "required": bool(form_field.get("required", False)),
            },
            "candidate_field": None,
            "source": None,
            "value": None,
            "status": "NEEDS_INPUT",
            "reason": "No reliable candidate profile match was found.",
        }

    def _select_option_matches(self, candidate_value, options: list) -> bool:
        if isinstance(candidate_value, list):
            if len(candidate_value) != 1:
                return False
            candidate_value = candidate_value[0]

        if isinstance(candidate_value, dict):
            return False

        normalized_value = self._normalize(candidate_value)

        if not normalized_value:
            return False

        for option in options:
            if not isinstance(option, dict):
                continue

            option_value = self._normalize(option.get("value"))

            if normalized_value == option_value:
                return True

        return False

    def map_field(self, form_field: dict, candidate: Any) -> dict:
        if not isinstance(form_field, dict):
            raise ValueError("Form field must be a dictionary")

        result = self._base_result(form_field)
        candidate_field = self._identify_candidate_field(form_field)

        if candidate_field is None:
            if (form_field.get("tag") or "").lower() == "textarea":
                result["status"] = "DRAFT_REQUIRED"
                result["reason"] = (
                    "Open-ended answers require a separately prepared "
                    "and human-reviewed draft."
                )

            return result

        result["candidate_field"] = candidate_field

        candidate_value = self._get_candidate_value(
            candidate,
            candidate_field,
        )

        if candidate_value is None or candidate_value == "":
            result["reason"] = (
                f"Candidate profile does not contain {candidate_field}."
            )
            return result

        if isinstance(candidate_value, list) and not candidate_value:
            result["reason"] = (
                f"Candidate profile does not contain {candidate_field}."
            )
            return result

        result["source"] = self._get_candidate_source(
            candidate,
            candidate_field,
        )
        result["value"] = candidate_value

        tag = (form_field.get("tag") or "").lower()
        field_type = (form_field.get("type") or "").lower()

        if tag == "textarea":
            result["status"] = "DRAFT_REQUIRED"
            result["reason"] = (
                "This is an open-ended field. Candidate data may provide "
                "context, but a separate answer draft and human review "
                "are required."
            )
            return result

        if field_type in {"checkbox", "radio", "file", "date"}:
            result["status"] = "REVIEW_REQUIRED"
            result["reason"] = (
                "This field requires a human to verify the appropriate "
                "selection or uploaded document."
            )
            return result

        is_select = tag == "select" or field_type in {
            "select-one",
            "select-multiple",
        }

        if is_select:
            if field_type == "select-multiple":
                result["status"] = "REVIEW_REQUIRED"
                result["reason"] = (
                    "Multi-select fields require human verification."
                )
                return result

            options = form_field.get("options") or []

            if not self._select_option_matches(candidate_value, options):
                result["status"] = "REVIEW_REQUIRED"
                result["reason"] = (
                    "Candidate data was found, but it does not exactly "
                    "match an available dropdown option."
                )
                return result

        result["status"] = "MATCHED"
        result["reason"] = (
            "Matched using an explicit candidate profile field. "
            "Human approval is still required before filling."
        )

        return result

    def map_form(self, inspection: dict, candidate: Any) -> dict:
        if not isinstance(inspection, dict):
            raise ValueError("Form inspection must be a dictionary")

        if candidate is None:
            raise ValueError("Candidate profile is required")

        fields = inspection.get("fields")

        if not isinstance(fields, list):
            raise ValueError("Inspection fields must be a list")

        mapped_fields = [
            self.map_field(form_field, candidate)
            for form_field in fields
        ]

        summary = {
            "matched": 0,
            "review_required": 0,
            "needs_input": 0,
            "draft_required": 0,
        }

        status_keys = {
            "MATCHED": "matched",
            "REVIEW_REQUIRED": "review_required",
            "NEEDS_INPUT": "needs_input",
            "DRAFT_REQUIRED": "draft_required",
        }

        for item in mapped_fields:
            summary[status_keys[item["status"]]] += 1

        return {
            "fields": mapped_fields,
            "field_count": len(mapped_fields),
            "summary": summary,
        }
