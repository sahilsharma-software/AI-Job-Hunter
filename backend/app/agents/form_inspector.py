
class FormInspector:
    """
    Read-only inspector for job application forms.

    Assigns a field ID based on its position in the inspected DOM.
    The ID is valid only for the current inspection and must be
    revalidated before any field interaction.
    """

    ELEMENT_SELECTOR = "input, textarea, select, button"

    INSPECTION_SCRIPT = """
    elements => {
        const clean = value =>
            (value || "").replace(/\\s+/g, " ").trim();

        const isVisible = element => {
            const style = window.getComputedStyle(element);

            return (
                !element.hidden &&
                style.display !== "none" &&
                style.visibility !== "hidden" &&
                element.getClientRects().length > 0
            );
        };

        const getLabel = element => {
            if (element.labels && element.labels.length > 0) {
                const labels = Array.from(element.labels)
                    .map(label => clean(label.innerText || label.textContent))
                    .filter(Boolean);

                if (labels.length > 0) {
                    return labels.join(" ");
                }
            }

            const ariaLabel = element.getAttribute("aria-label");

            if (ariaLabel) {
                return clean(ariaLabel);
            }

            const labelledBy = element.getAttribute("aria-labelledby");

            if (labelledBy) {
                const text = labelledBy
                    .split(/\\s+/)
                    .map(id => document.getElementById(id))
                    .filter(Boolean)
                    .map(node => clean(node.innerText || node.textContent))
                    .filter(Boolean)
                    .join(" ");

                if (text) {
                    return text;
                }
            }

            const parentLabel = element.closest("label");

            if (parentLabel) {
                return clean(parentLabel.innerText || parentLabel.textContent);
            }

            return "";
        };

        const fields = [];
        const actions = [];

        for (let index = 0; index < elements.length; index++) {
            const element = elements[index];

            if (!isVisible(element) || element.disabled) {
                continue;
            }

            const tag = element.tagName.toLowerCase();

            let type;

            if (tag === "select") {
                type = element.type.toLowerCase();
            } else if (tag === "textarea") {
                type = "textarea";
            } else {
                type = (
                    element.getAttribute("type") ||
                    (tag === "button" ? element.type : "text")
                ).toLowerCase();
            }

            const name = element.getAttribute("name") || "";
            const id = element.id || "";
            const label = getLabel(element);

            const isAction =
                tag === "button" ||
                (
                    tag === "input" &&
                    ["submit", "button", "reset", "image"].includes(type)
                );

            if (isAction) {
                actions.push({
                    tag,
                    type,
                    text: clean(element.innerText || element.value || ""),
                    name,
                    id,
                    is_submit: type === "submit"
                });

                continue;
            }

            if (!["input", "textarea", "select"].includes(tag)) {
                continue;
            }

            if (tag === "input" && type === "hidden") {
                continue;
            }

            const field = {
                field_id: `field-${index}`,
                dom_index: index,
                tag,
                type,
                name,
                id,
                label,
                placeholder: element.getAttribute("placeholder") || "",
                required: (
                    element.required ||
                    element.getAttribute("aria-required") === "true"
                ),
                autocomplete: element.getAttribute("autocomplete") || ""
            };

            if (tag === "select") {
                field.multiple = element.multiple;

                field.options = Array.from(element.options)
                    .filter(option => !option.disabled)
                    .map(option => ({
                        label: clean(option.textContent),
                        value: option.value
                    }));
            }

            fields.push(field);
        }

        return {
            fields,
            actions,
            field_count: fields.length,
            action_count: actions.length
        };
    }
    """

    def inspect(self, page) -> dict:
        if page is None:
            raise ValueError("A valid browser page is required")

        result = page.locator(
            self.ELEMENT_SELECTOR
        ).evaluate_all(self.INSPECTION_SCRIPT)

        if not isinstance(result, dict):
            raise RuntimeError("Unexpected form inspection result")

        return result
