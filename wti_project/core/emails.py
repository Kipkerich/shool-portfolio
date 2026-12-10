import logging

from django.conf import settings
from django.core.mail import EmailMessage

from .models import ApplicationSettings

logger = logging.getLogger(__name__)


def get_notification_email():
    """Admin-chosen address, falling back to settings.APPLICATIONS_FALLBACK_EMAIL."""
    config = ApplicationSettings.load()
    return config.notification_email if config else settings.APPLICATIONS_FALLBACK_EMAIL


def send_application_email(submission):
    """Email a submitted application to the admin. Returns True on success.

    Never raises: the application is already saved, so a mail failure must not
    lose it or show the applicant an error. Failures are logged and the
    submission stays flagged email_sent=False.
    """
    s = submission
    body = (
        f"New application for: {s.course.title}\n"
        f"Reference: {s.reference}\n"
        f"Submitted: {s.submitted_at:%d %b %Y %H:%M} UTC\n\n"
        "PERSONAL DETAILS\n"
        "----------------\n"
        f"Full name: {s.full_name}\n"
        f"Email: {s.email}\n"
        f"Phone: {s.phone}\n"
        f"Date of birth: {s.date_of_birth:%d %b %Y}\n"
        f"Gender: {s.get_gender_display()}\n"
        f"ID / birth certificate no.: {s.national_id}\n"
        f"Residence: {s.address}\n"
        f"KCSE mean grade: {s.kcse_grade}\n\n"
        "NEXT OF KIN\n"
        "-----------\n"
        f"Full name: {s.kin_name}\n"
        f"Relationship: {s.kin_relationship}\n"
        f"Phone: {s.kin_phone}\n"
        f"Email: {s.kin_email or '-'}\n"
        f"Address: {s.kin_address or '-'}\n"
    )
    message = EmailMessage(
        subject=f"New application {s.reference}: {s.full_name} - {s.course.title}",
        body=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[get_notification_email()],
        reply_to=[s.email],
    )
    try:
        message.send(fail_silently=False)
    except Exception:
        logger.exception("Could not send application email for submission %s", s.pk)
        return False
    return True
