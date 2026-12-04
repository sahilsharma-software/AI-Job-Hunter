
from app.agents.form_inspector import FormInspector


class FormFieldFiller:
    """
    Fills only explicitly approved, revalidated application fields.

    Safety boundaries:
    - Only text, email, tel, number and exact single-select fields.
    - Requires explicit field IDs from the approval step.
    - Re-inspects the page before filling.
    - Verifies field identity and DOM attributes again.
    - Never clicks buttons or submits applications.
    """

    ALLOWED_INPUT_TYPES = {
        "text",
        "email",
        "tel",
        "number",
    }

    def __init__(self, form_inspector=None):
        self.inspector = form_inspector or FormInspector()

    @staticmethod
    def _identity_matches(original: dict, current: dict) -> bool:
        identity_keys = (
            "field_id",
            "dom_index",
            "tag",
            "type",
            "name",
            "id",
            "label",
        )

        return all(
            original.get(key) == current.get(key)
            for key in identity_keys
        )

    @staticmethod
    def _prepare_scalar(value, field_type):
        if isinstance(value, bool):
            raise ValueError("Boolean values are not supported.")

        if isinstance(value, list) or isinstance(value, dict):
            raise ValueError("Only scalar values can be filled.")

        if value is None:
            raise ValueError("Field value is empty.")

        if field_type == "number":
            if not isinstance(value, (int, float)):
                raise ValueError("Number fields require numeric values.")

            return str(value)

        if not isinstance(value, str):
            raise ValueError("This field requires a string value.")

        if not value.strip():
            raise ValueError("Field value is empty.")

        return value

    @staticmethod
    def _verify_live_element(locator, expected):
        live = locator.evaluate(
            """
            element => ({
                tag: element.tagName.toLowerCase(),
                type: (
                    element.getAttribute("type") ||
                    (element.tagName.toLowerCase() === "select"
                        ? element.type
                        : "text")
                ).toLowerCase(),
                name: element.getAttribute("name") || "",
                id: element.id || "",
                disabled: element.disabled,
                readOnly: Boolean(element.readOnly),
                multiple: Boolean(element.multiple),
                visible: (
                    element.getClientRects().length > 0 &&
                    getComputedStyle(element).display !== "none" &&
                    getComputedStyle(element).visibility !== "hidden"
                )
            })
            """
        )

        if not isinstance(live, dict):
            raise ValueError("Could not verify the live form field.")

        for key in ("tag", "type", "name", "id"):
            if live.get(key) != expected.get(key):
                raise ValueError("The inspected field has changed.")

        if live.get("disabled") or live.get("readOnly"):
            raise ValueError("The field is disabled or read-only.")

        if not live.get("visible"):
            raise ValueError("The field is no longer visible.")

        return live

    def fill_approved_fields(
        self,
        page,
        mapping: dict,
        approved_field_ids,
    ) -> dict:
        if page is None:
            raise ValueError("A valid browser page is required.")

        if not isinstance(mapping, dict):
            raise ValueError("A valid field mapping is required.")

        mapped_fields = mapping.get("fields")

        if not isinstance(mapped_fields, list):
            raise ValueError("Mapping fields must be a list.")

        if not isinstance(approved_field_ids, (list, tuple, set)):
            raise ValueError("Approved field IDs must be a list.")

        approved_ids = list(approved_field_ids)

        if any(
            not isinstance(field_id, str) or not field_id.strip()
            for field_id in approved_ids
        ):
            raise ValueError("Every approved field ID must be valid.")

        if len(approved_ids) != len(set(approved_ids)):
            raise ValueError("Duplicate approved field IDs are not allowed.")

        # Always inspect the current page again before interacting.
        current_inspection = self.inspector.inspect(page)
        current_fields = current_inspection.get("fields", [])

        current_by_id = {
            field.get("field_id"): field
            for field in current_fields
            if field.get("field_id")
        }

        mapped_by_id = {
            item.get("field", {}).get("field_id"): item
            for item in mapped_fields
            if isinstance(item, dict)
            and isinstance(item.get("field"), dict)
            and item.get("field", {}).get("field_id")
        }

        results = []

        for field_id in approved_ids:
            item = mapped_by_id.get(field_id)
            current = current_by_id.get(field_id)

            if item is None or current is None:
                results.append({
                    "field_id": field_id,
                    "status": "REJECTED",
                    "reason": "Approved field was not found.",
                })
                continue

            original = item["field"]

            if not self._identity_matches(original, current):
                results.append({
                    "field_id": field_id,
                    "status": "REJECTED",
                    "reason": "Field identity changed after approval.",
                })
                continue

            if item.get("status") != "MATCHED":
                results.append({
                    "field_id": field_id,
                    "status": "REJECTED",
                    "reason": "Only MATCHED suggestions can be filled.",
                })
                continue

            tag = (current.get("tag") or "").lower()
            field_type = (current.get("type") or "").lower()

            if tag == "input":
                if field_type not in self.ALLOWED_INPUT_TYPES:
                    results.append({
                        "field_id": field_id,
                        "status": "REJECTED",
                        "reason": "Input type is not allowlisted.",
                    })
                    continue

            elif tag == "select":
                if field_type != "select-one" or current.get("multiple"):
                    results.append({
                        "field_id": field_id,
                        "status": "REJECTED",
                        "reason": "Only single-select dropdowns are supported.",
                    })
                    continue

            else:
                results.append({
                    "field_id": field_id,
                    "status": "REJECTED",
                    "reason": "This element type is not supported.",
                })
                continue

            try:
                value = item.get("value")

                if tag == "select" and isinstance(value, list):
                    if len(value) != 1:
                        raise ValueError(
                            "Dropdown requires exactly one candidate value."
                        )
                    value = value[0]

                prepared_value = self._prepare_scalar(
                    value,
                    field_type,
                )

                if tag == "select":
                    available_values = {
                        option.get("value")
                        for option in current.get("options", [])
                        if isinstance(option, dict)
                    }

                    if prepared_value not in available_values:
                        raise ValueError(
                            "Value does not exactly match a dropdown option."
                        )

                dom_index = current.get("dom_index")

                if not isinstance(dom_index, int) or dom_index < 0:
                    raise ValueError("Invalid DOM field position.")

                locator = page.locator(
                    FormInspector.ELEMENT_SELECTOR
                ).nth(dom_index)

                self._verify_live_element(locator, current)

                if tag == "select":
                    locator.select_option(value=prepared_value)
                else:
                    locator.fill(prepared_value)

                results.append({
                    "field_id": field_id,
                    "status": "FILLED",
                    "reason": "Approved field filled successfully.",
                })

            except Exception as exc:
                results.append({
                    "field_id": field_id,
                    "status": "FAILED",
                    "reason": str(exc),
                })

        return {
            "results": results,
            "filled_count": sum(
                result["status"] == "FILLED"
                for result in results
            ),
            "rejected_count": sum(
                result["status"] == "REJECTED"
                for result in results
            ),
            "failed_count": sum(
                result["status"] == "FAILED"
                for result in results
            ),
            "submission_performed": False,
        }
