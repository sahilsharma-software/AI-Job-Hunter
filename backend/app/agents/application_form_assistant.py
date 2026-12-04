
from app.agents.candidate_answer_mapper import CandidateAnswerMapper
from app.agents.form_field_filler import FormFieldFiller
from app.agents.form_inspector import FormInspector
from app.integrations.browser.browser_manager import BrowserManager


class ApplicationFormAssistant:
    """
    Coordinates browser navigation, form inspection, candidate mapping,
    and explicitly approved form-field filling.

    Safety boundaries:
    - Candidate profile data is read-only.
    - Only internally generated mappings can be used for filling.
    - Caller supplies approved field IDs, not arbitrary values.
    - Fields are re-inspected and revalidated before filling.
    - No buttons are clicked.
    - Applications are never submitted.
    """

    def __init__(
        self,
        browser_manager=None,
        form_inspector=None,
        answer_mapper=None,
        field_filler=None,
    ):
        self.browser = browser_manager or BrowserManager(headless=False)
        self.inspector = form_inspector or FormInspector()
        self.mapper = answer_mapper or CandidateAnswerMapper()

        self.filler = field_filler or FormFieldFiller(
            form_inspector=self.inspector
        )

        self._last_mapping = None
        self._last_page = None

    def inspect_and_map(self, url: str, candidate) -> dict:
        if not isinstance(url, str) or not url.strip():
            raise ValueError("A valid application URL is required")

        if candidate is None:
            raise ValueError("Candidate profile is required")

        # Invalidate previous approval context before navigation.
        self._last_mapping = None
        self._last_page = None

        if self.browser.page is None:
            self.browser.start()

        navigation = self.browser.open_url(url)
        inspection = self.inspector.inspect(self.browser.page)

        mapping = self.mapper.map_form(inspection, candidate)

        self._last_mapping = mapping
        self._last_page = self.browser.page

        return {
            "navigation": navigation,
            "inspection": inspection,
            "mapping": mapping,
            "submission_performed": False,
            "message": (
                "Form inspected and candidate suggestions prepared. "
                "Explicit field approval is required before filling. "
                "No application was submitted."
            ),
        }

    def fill_approved_fields(self, approved_field_ids) -> dict:
        """
        Fill only explicitly approved field IDs using the internally
        stored mapping from the latest inspection.
        """

        if self._last_mapping is None or self._last_page is None:
            raise ValueError(
                "Inspect and map an application form before filling."
            )

        if self.browser.page is None:
            raise ValueError(
                "The browser session is no longer active."
            )

        if self.browser.page is not self._last_page:
            raise ValueError(
                "The browser page changed after form inspection. "
                "Inspect the form again before filling."
            )

        result = self.filler.fill_approved_fields(
            page=self._last_page,
            mapping=self._last_mapping,
            approved_field_ids=approved_field_ids,
        )

        result["submission_performed"] = False
        result["message"] = (
            "Approved fields were processed. Review the form manually. "
            "No buttons were clicked and no application was submitted."
        )

        return result

    def close(self):
        """Closes the browser session and clears inspection state."""

        self._last_mapping = None
        self._last_page = None

        self.browser.close()
