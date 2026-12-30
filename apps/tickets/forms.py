from django import forms

from apps.accounts.models import User

from .models import Category, Priority, Status, Ticket


def _add_bootstrap_css(fields):
    for name, field in fields.items():
        if isinstance(field.widget, forms.CheckboxInput):
            css = "form-check-input"
        elif isinstance(field.widget, forms.Select):
            css = "form-select"
        else:
            css = "form-control"
        field.widget.attrs.setdefault("class", css)


class TicketForm(forms.Form):
    title = forms.CharField(
        max_length=140,
        label="Title",
        widget=forms.TextInput(attrs={"placeholder": "Short summary, e.g. Laptop does not start"}),
    )
    category = forms.ChoiceField(choices=Category.choices, label="Category")
    priority = forms.ChoiceField(choices=Priority.choices, label="Priority", initial=Priority.MEDIUM)
    description = forms.CharField(
        label="What happened?",
        widget=forms.Textarea(
            attrs={"rows": 5, "placeholder": "Describe the problem, error message, and what you already tried."}
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _add_bootstrap_css(self.fields)


class CommentForm(forms.Form):
    body = forms.CharField(
        label="Add a reply",
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Write a reply..."}),
    )
    is_internal = forms.BooleanField(
        label="Internal note (support staff only, hidden from the employee)",
        required=False,
    )

    def __init__(self, *args, can_internal=False, **kwargs):
        super().__init__(*args, **kwargs)
        _add_bootstrap_css(self.fields)
        if not can_internal:
            self.fields.pop("is_internal")


class AssignForm(forms.Form):
    agent = forms.ModelChoiceField(
        queryset=User.objects.none(),
        label="Assign to agent",
        empty_label="Choose an agent...",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["agent"].queryset = User.objects.filter(
            role__in=[User.Role.AGENT, User.Role.MANAGER], is_active=True
        ).order_by("full_name")
        _add_bootstrap_css(self.fields)


class PriorityForm(forms.Form):
    priority = forms.ChoiceField(choices=Priority.choices, label="Priority")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _add_bootstrap_css(self.fields)


class TicketFilterForm(forms.Form):
    q = forms.CharField(label="Search", required=False, widget=forms.TextInput(attrs={"placeholder": "Search title or text"}))
    status = forms.ChoiceField(label="Status", required=False, choices=[("", "All statuses")] + list(Status.choices))
    priority = forms.ChoiceField(label="Priority", required=False, choices=[("", "All priorities")] + list(Priority.choices))
    category = forms.ChoiceField(label="Category", required=False, choices=[("", "All categories")] + list(Category.choices))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _add_bootstrap_css(self.fields)
