import re
from datetime import date

from django import forms
from django.core.exceptions import ValidationError

from .models import ApplicationSubmission

PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-]{7,18}$")


def _input(placeholder="", **attrs):
    return forms.TextInput(attrs={"class": "form-control", "placeholder": placeholder, **attrs})


def validate_phone(value):
    if not PHONE_RE.match(value.strip()):
        raise ValidationError("Enter a valid phone number, e.g. 0712 345 678 or +254712345678.")


class HoneypotMixin(forms.Form):
    """A field real visitors never see (hidden with CSS). Bots tend to fill it in."""

    website = forms.CharField(
        required=False,
        label="Leave this field empty",
        widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}),
    )

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise ValidationError("Submission rejected.")
        return ""


def reject_line_breaks(value):
    """Protects email headers (subject/name) from header-injection attempts."""
    if "\n" in value or "\r" in value:
        raise ValidationError("Line breaks are not allowed here.")


class PersonalDetailsForm(HoneypotMixin):
    """Section 1 of the application."""

    GENDER_CHOICES = [("", "Select...")] + [
        ("female", "Female"),
        ("male", "Male"),
        ("other", "Other / prefer not to say"),
    ]

    full_name = forms.CharField(
        label="Full name", max_length=200, widget=_input("As on your ID / certificate")
    )
    email = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(attrs={"class": "form-control", "placeholder": "you@example.com"}),
    )
    phone = forms.CharField(
        label="Phone number", max_length=20, validators=[validate_phone], widget=_input("0712 345 678")
    )
    date_of_birth = forms.DateField(
        label="Date of birth",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    gender = forms.ChoiceField(
        label="Gender", choices=GENDER_CHOICES, widget=forms.Select(attrs={"class": "form-control"})
    )
    national_id = forms.CharField(
        label="ID / birth certificate number", max_length=50, widget=_input()
    )
    address = forms.CharField(
        label="Residence (county / town)", max_length=255, widget=_input("e.g. Kajiado, Ongata Rongai")
    )
    kcse_grade = forms.ChoiceField(
        label="KCSE mean grade",
        choices=[("", "Select your grade...")] + ApplicationSubmission.KCSE_GRADE_CHOICES,
        error_messages={"required": "Please select the mean grade you scored in KCSE."},
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def clean_date_of_birth(self):
        dob = self.cleaned_data["date_of_birth"]
        if dob >= date.today():
            raise ValidationError("Date of birth must be in the past.")
        return dob


class NextOfKinForm(forms.Form):
    """Section 2 of the application."""

    kin_name = forms.CharField(label="Full name", max_length=200, widget=_input())
    kin_relationship = forms.CharField(
        label="Relationship to you", max_length=100, widget=_input("e.g. Parent, Spouse, Sibling")
    )
    kin_phone = forms.CharField(
        label="Phone number", max_length=20, validators=[validate_phone], widget=_input("0712 345 678")
    )
    kin_email = forms.EmailField(
        label="Email address (optional)",
        required=False,
        widget=forms.EmailInput(attrs={"class": "form-control"}),
    )
    kin_address = forms.CharField(
        label="Address (optional)", max_length=255, required=False, widget=_input()
    )


class ContactForm(HoneypotMixin):
    """Public contact form: validated on the server before anything is emailed."""

    name = forms.CharField(
        label="Name", min_length=2, max_length=100,
        validators=[reject_line_breaks], widget=_input("Your Full Name"),
    )
    phone_number = forms.CharField(
        label="Phone Number", max_length=20, validators=[validate_phone],
        widget=forms.TextInput(attrs={"class": "form-control", "type": "tel", "placeholder": "e.g. 0792082773"}),
    )
    subject = forms.CharField(
        label="Subject", min_length=3, max_length=150,
        validators=[reject_line_breaks], widget=_input("Subject of your message"),
    )
    message = forms.CharField(
        label="Message", min_length=10, max_length=5000,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 5, "placeholder": "Write your message here..."}),
    )

    def clean(self):
        cleaned = super().clean()
        for field in ("name", "subject", "message"):
            if field in cleaned:
                cleaned[field] = cleaned[field].strip()
        return cleaned
