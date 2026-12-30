from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class SignupForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("full_name", "email", "department")
        labels = {
            "full_name": "Full name",
            "email": "Work email",
            "department": "Department (optional)",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].required = False
        for name, field in self.fields.items():
            css = "form-check-input" if name == "is_internal" else "form-control"
            field.widget.attrs.setdefault("class", css)
        self.fields["full_name"].widget.attrs.setdefault("placeholder", "e.g. Asha Verma")
        self.fields["email"].widget.attrs.setdefault("placeholder", "you@company.com")
        self.fields["department"].widget.attrs.setdefault("placeholder", "e.g. Accounts")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.EMPLOYEE  # public signup is always an employee
        if commit:
            user.save()
        return user


class EmailLoginForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"autofocus": True, "class": "form-control", "placeholder": "you@company.com"}),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password", "class": "form-control"}),
    )
