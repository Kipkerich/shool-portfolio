import re
from datetime import date

from django import forms
from django.core.exceptions import ValidationError

PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-]{7,18}$")


def _input(placeholder="", **attrs):
    return forms.TextInput(attrs={"class": "form-control", "placeholder": placeholder, **attrs})


def validate_phone(value):
    if not PHONE_RE.match(value.strip()):
        raise ValidationError("Enter a valid phone number, e.g. 0712 345 678 or +254712345678.")


class PersonalDetailsForm(forms.Form):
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
