from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def production_config_check(app_configs, **kwargs):
    """Flags production settings that would silently lose email or uploads."""
    issues = []
    if 'smtp' in settings.EMAIL_BACKEND and not (settings.EMAIL_HOST and settings.EMAIL_HOST_USER):
        issues.append(Warning(
            "SMTP email is enabled but EMAIL_HOST / EMAIL_HOST_USER are not set, so "
            "application and contact emails will fail.",
            hint="Set EMAIL_HOST, EMAIL_HOST_USER and EMAIL_HOST_PASSWORD (see .env.example).",
            id='core.W001',
        ))
    if 'console' in settings.EMAIL_BACKEND:
        issues.append(Warning(
            "Emails are only printed to the console, never delivered.",
            hint="Use django.core.mail.backends.smtp.EmailBackend in production.",
            id='core.W002',
        ))
    if not getattr(settings, 'USE_AWS', False):
        issues.append(Warning(
            "Uploads (course/blog images, fee PDFs) are stored on local disk and are lost "
            "when the container is rebuilt.",
            hint="Set USE_AWS=True and AWS_STORAGE_BUCKET_NAME to store media in S3.",
            id='core.W003',
        ))
    return issues
