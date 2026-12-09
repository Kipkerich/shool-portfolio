from django.db import models

class Blog(models.Model):
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=100, default='General')
    date = models.DateField(null=True, blank=True)
    content = models.TextField()
    image = models.FileField(upload_to='blogs/', null=True, blank=True, help_text="Upload blog image")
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


class Course(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    level = models.CharField(
        max_length=100,
        default="Level 5 & 6",
        help_text="e.g. Level 5 & 6, Short Course",
    )
    image = models.FileField(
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

    def __str__(self):
        name = self.full_name or "Applicant"
        return f"{name} - {self.course.title} ({self.submitted_at:%Y-%m-%d})"
