from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from .models import Blog, FAQ, Course, ApplicationSettings, ApplicationSubmission
import datetime

@override_settings(SECURE_SSL_REDIRECT=False)
class WTIPagesTestCase(TestCase):
    def setUp(self):
        # Create mock Blog posts
        Blog.objects.create(
            title="Admissions Officially Open for Next Intake",
            category="Announcements",
            date=datetime.date(2026, 3, 12),
            content="Applications are now actively being processed...",
            image_path="images/blog-1.jpg"
        )

        # Create mock FAQs
        FAQ.objects.create(
            question="Is Wama Training Institute registered and accredited?",
            answer="Yes, Wama Training Institute (WTI) is fully registered and accredited...",
            order=1
        )
        FAQ.objects.create(
            question="Where is Wama Training Institute located?",
            answer="We are conveniently located in Ongata Rongai...",
            order=2
        )

        # Create mock Course
        self.course = Course.objects.create(
            title="Perioperative Theatre Technology",
            description="Tuition is KES 45,000",
            level="Diploma",
        )

    def test_course_detail_page(self):
        """Test that course detail page displays information successfully."""
        response = self.client.get(reverse('course_detail', kwargs={'course_id': self.course.id}))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/course_detail.html')
        self.assertContains(response, self.course.title)
        self.assertContains(response, "Tuition is KES 45,000")

    VALID_APPLICATION = {
        'full_name': 'John Doe',
        'email': 'john@example.com',
        'phone': '0712345678',
        'date_of_birth': '2002-05-17',
        'gender': 'male',
        'national_id': '12345678',
        'address': 'Ongata Rongai',
        'kcse_grade': 'B+',
        'kin_name': 'Jane Doe',
        'kin_relationship': 'Mother',
        'kin_phone': '+254712345679',
        'kin_email': '',
        'kin_address': '',
    }

    def _apply_url(self):
        return reverse('apply', kwargs={'course_id': self.course.id})

    def test_apply_page_get_shows_both_sections(self):
        response = self.client.get(self._apply_url())
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/apply.html')
        self.assertContains(response, "Personal details")
        self.assertContains(response, "Next of kin")
        self.assertNotContains(response, "Paystack")

    def test_apply_post_saves_and_emails_admin(self):
        ApplicationSettings.objects.create(notification_email="admissions@wti.test")
        response = self.client.post(self._apply_url(), data=self.VALID_APPLICATION)
        self.assertRedirects(response, reverse('application_success', kwargs={'course_id': self.course.id}))

        submission = ApplicationSubmission.objects.get(course=self.course)
        self.assertEqual(submission.full_name, "John Doe")
        self.assertEqual(submission.kin_name, "Jane Doe")
        self.assertTrue(submission.email_sent)

        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["admissions@wti.test"])
        self.assertEqual(message.reply_to, ["john@example.com"])
        self.assertIn("PERSONAL DETAILS", message.body)
        self.assertIn("NEXT OF KIN", message.body)
        self.assertIn("Jane Doe", message.body)

    def test_apply_uses_fallback_email_when_admin_has_not_set_one(self):
        self.client.post(self._apply_url(), data=self.VALID_APPLICATION)
        self.assertEqual(mail.outbox[0].to, ["wamatraininginstitute@gmail.com"])

    def test_application_saved_even_if_email_fails(self):
        with override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
                               EMAIL_HOST='localhost', EMAIL_PORT=1), self.assertLogs('core', 'ERROR'):
            response = self.client.post(self._apply_url(), data=self.VALID_APPLICATION)
        self.assertEqual(response.status_code, 302)
        submission = ApplicationSubmission.objects.get(course=self.course)
        self.assertFalse(submission.email_sent)

    def test_kcse_grade_is_compulsory(self):
        data = dict(self.VALID_APPLICATION, kcse_grade='')
        response = self.client.post(self._apply_url(), data=data)
        self.assertEqual(response.status_code, 200)
        self.assertIn('kcse_grade', response.context['personal_form'].errors)
        self.assertEqual(response.context['error_step'], 1)
        self.assertEqual(ApplicationSubmission.objects.count(), 0)

    def test_kcse_grade_must_be_a_real_grade(self):
        data = dict(self.VALID_APPLICATION, kcse_grade='Z')
        response = self.client.post(self._apply_url(), data=data)
        self.assertIn('kcse_grade', response.context['personal_form'].errors)

    def test_kcse_grade_saved_and_emailed(self):
        self.client.post(self._apply_url(), data=self.VALID_APPLICATION)
        self.assertEqual(ApplicationSubmission.objects.get().kcse_grade, 'B+')
        self.assertIn("KCSE mean grade: B+", mail.outbox[0].body)

    def test_apply_honeypot_rejects_bots(self):
        data = dict(self.VALID_APPLICATION, website='http://spam.example')
        response = self.client.post(self._apply_url(), data=data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ApplicationSubmission.objects.count(), 0)

    def test_each_application_gets_a_unique_reference_shown_on_success_page(self):
        r1 = self.client.post(self._apply_url(), data=self.VALID_APPLICATION, follow=True)
        self.client.post(self._apply_url(), data=self.VALID_APPLICATION)
        refs = list(ApplicationSubmission.objects.values_list('reference', flat=True))
        self.assertEqual(len(set(refs)), 2)
        self.assertRegex(refs[0], r'^WTI-\d{4}-[A-Z2-9]{6}$')
        newest = ApplicationSubmission.objects.order_by('-id').first()
        # success page of the first applicant shows their own reference
        self.assertContains(r1, ApplicationSubmission.objects.order_by('id').first().reference)
        self.assertIn(newest.reference, mail.outbox[1].subject)

    def test_apply_rejects_missing_next_of_kin(self):
        data = dict(self.VALID_APPLICATION, kin_name='', kin_phone='')
        response = self.client.post(self._apply_url(), data=data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['error_step'], 2)
        self.assertEqual(ApplicationSubmission.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_apply_rejects_bad_personal_details(self):
        data = dict(self.VALID_APPLICATION, email='not-an-email', phone='abc',
                    date_of_birth='2999-01-01')
        response = self.client.post(self._apply_url(), data=data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['error_step'], 1)
        self.assertEqual(ApplicationSubmission.objects.count(), 0)

    def test_success_page(self):
        response = self.client.get(reverse('application_success', kwargs={'course_id': self.course.id}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.course.title)

    def test_payment_callback_url_is_gone(self):
        self.assertEqual(self.client.get(self._apply_url() + 'payment-callback/').status_code, 404)

    def test_contact_page_heading(self):
        """Test that the contact page displays the required heading."""
        response = self.client.get(reverse('contact'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "get in touch through the email: info@wamatraininginstitute.ac.ke or wamatraininginstitute@gmail.com , Phone Number : 0792082773 and Location: Ongata Rongai ,Tyme Suite, 5th Floor.")

    def test_contact_form_submission_success(self):
        """Test that submitting the contact form sends an email and displays success."""
        form_data = {
            'name': 'Jane Doe',
            'phone_number': '0792082773',
            'subject': 'Inquiry about level 5 courses',
            'message': 'Hello, I would like to get more information.'
        }
        response = self.client.post(reverse('contact'), data=form_data)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'core/contact.html')
        self.assertContains(response, "Your message has been sent successfully.")

        # Check that email was sent to console / test outbox
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "Contact Form Submission: Inquiry about level 5 courses")
        self.assertIn("Jane Doe", mail.outbox[0].body)
        self.assertIn("0792082773", mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].to, ["wamatraininginstitute@gmail.com"])

    def test_contact_form_submission_missing_fields(self):
        """Test that submitting the contact form with missing fields returns an error."""
        form_data = {
            'name': '',
            'phone_number': '0792082773',
            'subject': '',
            'message': 'Hello'
        }
        response = self.client.post(reverse('contact'), data=form_data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required.")
        self.assertEqual(len(mail.outbox), 0)

    def test_contact_form_validates_server_side(self):
        bad = {'name': 'J', 'phone_number': 'call me', 'subject': 'Hi', 'message': 'short'}
        response = self.client.post(reverse('contact'), data=bad)
        self.assertEqual(response.status_code, 200)
        form = response.context['form']
        for field in ('name', 'phone_number', 'subject', 'message'):
            self.assertIn(field, form.errors)
        self.assertEqual(len(mail.outbox), 0)

    def test_contact_form_blocks_header_injection(self):
        data = {'name': 'Jane', 'phone_number': '0792082773',
                'subject': 'Hello\nBcc: victim@example.com', 'message': 'A valid message body.'}
        response = self.client.post(reverse('contact'), data=data)
        self.assertIn('subject', response.context['form'].errors)
        self.assertEqual(len(mail.outbox), 0)

    def test_contact_honeypot_rejects_bots(self):
        data = {'name': 'Bot Bot', 'phone_number': '0792082773', 'subject': 'Buy now',
                'message': 'Cheap pills here, click now.', 'website': 'http://spam.example'}
        response = self.client.post(reverse('contact'), data=data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_contact_mail_failure_shows_generic_message(self):
        data = {'name': 'Jane Doe', 'phone_number': '0792082773',
                'subject': 'Inquiry', 'message': 'Hello, I would like more information.'}
        with override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
                               EMAIL_HOST='localhost', EMAIL_PORT=1), self.assertLogs('core', 'ERROR'):
            response = self.client.post(reverse('contact'), data=data)
        self.assertContains(response, "could not send your message")
        self.assertNotContains(response, "Connection refused")

    def test_homepage_contains_available_courses(self):
        """Test that the homepage context and template renders the available courses."""
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('courses', response.context)
        self.assertEqual(len(response.context['courses']), 1)
        self.assertContains(response, self.course.title)

    def test_course_detail_and_apply_for_closed_course(self):
        """Test that closed course displays closed status and prevents applications."""
        # Toggle course to closed
        self.course.is_open = False
        self.course.save()

        # Check detail page
        response_detail = self.client.get(reverse('course_detail', kwargs={'course_id': self.course.id}))
        self.assertEqual(response_detail.status_code, 200)
        self.assertContains(response_detail, "CLOSED")

        # Check apply page GET
        response_apply_get = self.client.get(reverse('apply', kwargs={'course_id': self.course.id}))
        self.assertEqual(response_apply_get.status_code, 200)
        self.assertContains(response_apply_get, "Applications are Closed")

        # Check apply page POST (should not save submission)
        response_apply_post = self.client.post(reverse('apply', kwargs={'course_id': self.course.id}), data=self.VALID_APPLICATION)
        self.assertEqual(response_apply_post.status_code, 200)
        self.assertContains(response_apply_post, "Applications are Closed")

        # Verify no submissions were created (the count should be 0)
        self.assertEqual(ApplicationSubmission.objects.filter(course=self.course).count(), 0)


@override_settings(SECURE_SSL_REDIRECT=False)
class ApplicationListTestCase(TestCase):
    def setUp(self):
        self.c1 = Course.objects.create(title="Phlebotomy", description="d")
        self.c2 = Course.objects.create(title="Health Support Services", description="d")
        base = dict(
            kcse_grade='C+', email='a@example.com', phone='0712345678', date_of_birth=datetime.date(2001, 1, 1),
            gender='female', national_id='1', address='Nairobi',
            kin_name='Kin', kin_relationship='Parent', kin_phone='0700000000',
        )
        ApplicationSubmission.objects.create(course=self.c1, full_name='Alice Wanjiru', **base)
        ApplicationSubmission.objects.create(course=self.c2, full_name='Brian Otieno', **base)
        ApplicationSubmission.objects.create(course=self.c2, full_name='=HYPERLINK("x")', **base)
        User = get_user_model()
        self.staff = User.objects.create_user('staff', password='pw', is_staff=True)
        self.regular = User.objects.create_user('student', password='pw')
        self.url = reverse('application_list')

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response['Location'])

    def test_non_staff_cannot_view(self):
        self.client.force_login(self.regular)
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_staff_sees_all_applicants(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Alice Wanjiru')
        self.assertContains(response, 'Brian Otieno')
        self.assertEqual(response.context['total'], 3)

    def test_filter_by_course_and_search(self):
        self.client.force_login(self.staff)
        r = self.client.get(self.url, {'course': self.c1.id})
        self.assertEqual(r.context['total'], 1)
        r = self.client.get(self.url, {'q': 'Brian'})
        self.assertEqual(r.context['total'], 1)

    def test_detail_page(self):
        self.client.force_login(self.staff)
        a = ApplicationSubmission.objects.get(full_name='Alice Wanjiru')
        r = self.client.get(reverse('application_detail', kwargs={'pk': a.pk}))
        self.assertContains(r, 'Next of kin')
        self.assertContains(r, 'Kin')

    def test_csv_export_is_staff_only_and_formula_safe(self):
        self.assertEqual(self.client.get(self.url, {'export': 'csv'}).status_code, 302)
        self.client.force_login(self.staff)
        r = self.client.get(self.url, {'export': 'csv'})
        self.assertEqual(r['Content-Type'], 'text/csv')
        body = r.content.decode()
        self.assertIn('Alice Wanjiru', body)
        self.assertIn("'=HYPERLINK", body)

    def test_settings_row_is_singleton(self):
        ApplicationSettings.objects.create(notification_email='a@x.com')
        ApplicationSettings.objects.create(notification_email='b@x.com')
        self.assertEqual(ApplicationSettings.objects.count(), 1)
        self.assertEqual(ApplicationSettings.load().notification_email, 'b@x.com')


class ModelTidyTestCase(TestCase):
    def test_courses_are_ordered_by_title(self):
        Course.objects.create(title="Zoology", description="d")
        Course.objects.create(title="Anatomy", description="d")
        self.assertEqual([c.title for c in Course.objects.all()], ["Anatomy", "Zoology"])

    def test_image_url_prefers_upload_then_static_then_blank(self):
        course = Course(title="C", description="d")
        self.assertEqual(course.image_url, "")
        course.image_path = "images/course.jpg"
        self.assertTrue(course.image_url.endswith("images/course.jpg"))

    def test_image_fields_validate_as_images(self):
        from django.db.models import ImageField
        self.assertIsInstance(Course._meta.get_field('image'), ImageField)
        self.assertIsInstance(Blog._meta.get_field('image'), ImageField)

    def test_fee_pdf_must_be_pdf(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        course = Course(title="C", description="d",
                        fees_structure_pdf=SimpleUploadedFile("fees.exe", b"x"))
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            course.full_clean()
