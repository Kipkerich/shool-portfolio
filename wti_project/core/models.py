import secrets

from django.core.validators import FileExtensionValidator
from django.db import models
from django.templatetags.static import static

REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no look-alikes (0/O, 1/I)


class ImageSourceMixin:
    """Gives templates one `image_url`: uploaded image first, then static path, else ''."""

    @property
    def image_url(self):
        if self.image:
            return self.image.url
        if self.image_path:
            return static(self.image_path)
        return ""


class Blog(ImageSourceMixin, models.Model):
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=100, default='General')
    date = models.DateField(null=True, blank=True)
    content = models.TextField()
    image = models.ImageField(upload_to='blogs/', null=True, blank=True, help_text="Upload blog image")
    image_path = models.CharField(max_length=200, blank=True, null=True, help_text="Path to static image (optional, e.g. 'images/blog-1.jpg')")

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-date']

class FAQ(models.Model):
    question = models.CharField(max_length=255)
    answer = models.TextField()
    order = models.IntegerField(default=0, help_text="Order of display (ascending)")

    def __str__(self):
        return self.question

    class Meta:
        ordering = ['order', 'id']


class Course(ImageSourceMixin, models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    level = models.CharField(
        max_length=100,
        default="Level 5 & 6",
        help_text="e.g. Level 5 & 6, Short Course",
    )
    image = models.ImageField(
        upload_to="courses/",
        blank=True,
        null=True,
        help_text="Upload course image",
    )
    image_path = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        help_text="Path to static image (optional, e.g. 'images/perioperative-img.jpg')",
    )
    fees_structure_pdf = models.FileField(
        upload_to="fees/",
        blank=True,
        null=True,
        validators=[FileExtensionValidator(allowed_extensions=["pdf"])],
        help_text="Upload PDF of the school fees structure",
    )
    fees_structure_text = models.TextField(
        blank=True,
        null=True,
        help_text="Manually write/update the school fees information",
    )
    is_open = models.BooleanField(
        default=True,
        verbose_name="Application Status (Open/Closed)",
        help_text="Toggle whether applications are currently open or closed for this course.",
    )

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class ApplicationSettings(models.Model):
    """Single-row settings editable by the admin (Admin > Application settings)."""

    notification_email = models.EmailField(
        help_text="Every new application is emailed to this address.",
    )

    class Meta:
        verbose_name = "Application settings"
        verbose_name_plural = "Application settings"

    def __str__(self):
        return f"Applications are sent to {self.notification_email}"

    def save(self, *args, **kwargs):
        self.pk = 1  # enforce a single row
        kwargs['force_insert'] = False  # a second create() updates the row instead of failing
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        return cls.objects.filter(pk=1).first()


class ApplicationSubmission(models.Model):
    GENDER_CHOICES = [
        ("female", "Female"),
        ("male", "Male"),
        ("other", "Other / prefer not to say"),
    ]
    KCSE_GRADE_CHOICES = [
        (g, g) for g in ("A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "E")
    ]

    reference = models.CharField(
        max_length=20,
        unique=True,
        editable=False,
        help_text="Unique application reference given to the applicant, e.g. WTI-2026-K7M2QX.",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="submissions",
    )
    submitted_at = models.DateTimeField(auto_now_add=True)

    # --- Section 1: personal details ---
    full_name = models.CharField(max_length=200, default="")
    email = models.EmailField(default="")
    phone = models.CharField(max_length=20, default="")
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True, default="")
    national_id = models.CharField(
        "ID / birth certificate number", max_length=50, blank=True, default=""
    )
    address = models.CharField("Residence (county / town)", max_length=255, blank=True, default="")
    kcse_grade = models.CharField(
        "KCSE mean grade", max_length=2, choices=KCSE_GRADE_CHOICES, blank=True, default=""
    )

    # --- Section 2: next of kin ---
    kin_name = models.CharField("Next of kin: full name", max_length=200, default="")
    kin_relationship = models.CharField("Next of kin: relationship", max_length=100, default="")
    kin_phone = models.CharField("Next of kin: phone", max_length=20, default="")
    kin_email = models.EmailField("Next of kin: email", blank=True, default="")
    kin_address = models.CharField("Next of kin: address", max_length=255, blank=True, default="")

    email_sent = models.BooleanField(
        default=False,
        help_text="Whether the notification email reached the mail server.",
    )
    data = models.JSONField(
        default=dict,
        blank=True,
        help_text="Legacy answers from the old dynamic form (read-only history).",
    )

    class Meta:
        ordering = ["-submitted_at"]
        indexes = [models.Index(fields=["course", "-submitted_at"])]

    def __str__(self):
        name = self.full_name or "Applicant"
        return f"{self.reference} - {name} - {self.course.title}"

    @staticmethod
    def new_reference(year=None):
        from django.utils import timezone

        year = year or timezone.now().year
        code = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(6))
        return f"WTI-{year}-{code}"

    def save(self, *args, **kwargs):
        if not self.reference:
            # 32^6 combinations per year; retry on the (very unlikely) collision
            for _ in range(10):
                candidate = self.new_reference()
                if not type(self).objects.filter(reference=candidate).exists():
                    self.reference = candidate
                    break
            else:  # pragma: no cover
                raise RuntimeError("Could not generate a unique application reference.")
        super().save(*args, **kwargs)
