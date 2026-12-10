import csv
import logging

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect

from .emails import send_application_email
from .forms import ContactForm, NextOfKinForm, PersonalDetailsForm
from .models import Blog, FAQ, Course, ApplicationSubmission

logger = logging.getLogger(__name__)


def home_view(request):
    blogs = Blog.objects.all()[:3]  # original static page had exactly 3 blogs on the home page
    faqs = FAQ.objects.all()
    courses = Course.objects.all()
    return render(request, 'core/index.html', {
        'blogs': blogs,
        'faqs': faqs,
        'courses': courses,
    })

def about_view(request):
    return render(request, 'core/about.html')

def courses_view(request):
    courses = Course.objects.all()
    return render(request, 'core/courses.html', {'courses': courses})

def course_detail_view(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    return render(request, 'core/course_detail.html', {'course': course})

def apply_view(request, course_id):
    course = get_object_or_404(Course, id=course_id)

    if not course.is_open:
        return render(request, 'core/apply.html', {
            'course': course,
            'error': "Applications for this course are currently closed.",
        })

    if request.method == 'POST':
        personal_form = PersonalDetailsForm(request.POST)
        kin_form = NextOfKinForm(request.POST)

        if personal_form.is_valid() and kin_form.is_valid():
            personal = {k: v for k, v in personal_form.cleaned_data.items() if k != 'website'}
            submission = ApplicationSubmission.objects.create(
                course=course, **personal, **kin_form.cleaned_data,
            )
            if send_application_email(submission):
                submission.email_sent = True
                submission.save(update_fields=['email_sent'])
            request.session['last_application_ref'] = submission.reference
            return redirect('application_success', course_id=course.id)
    else:
        personal_form = PersonalDetailsForm()
        kin_form = NextOfKinForm()

    return render(request, 'core/apply.html', {
        'course': course,
        'personal_form': personal_form,
        'kin_form': kin_form,
        # lets the template open the section that contains the first error
        'error_step': 1 if personal_form.errors else (2 if kin_form.errors else None),
    })

def application_success_view(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    return render(request, 'core/application_success.html', {
        'course': course,
        'reference': request.session.get('last_application_ref'),
    })

def blog_view(request):
    blogs = Blog.objects.all()
    return render(request, 'core/blog.html', {'blogs': blogs})

def contact_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            body = (
                f"Name: {data['name']}\nPhone Number: {data['phone_number']}\n\n"
                f"Message:\n{data['message']}"
            )
            try:
                send_mail(
                    subject=f"Contact Form Submission: {data['subject']}",
                    message=body,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[settings.CONTACT_EMAIL],
                    fail_silently=False,
                )
            except Exception:
                logger.exception("Contact form email failed")
                form.add_error(None, "We could not send your message right now. "
                                     "Please try again shortly or call us on 0792082773.")
            else:
                # fresh, empty form + success banner
                return render(request, 'core/contact.html', {'form': ContactForm(), 'success': True})
        return render(request, 'core/contact.html', {'form': form})

    return render(request, 'core/contact.html', {'form': ContactForm()})


# --- Staff-only: applications overview -------------------------------------

def _filtered_applications(request):
    applications = ApplicationSubmission.objects.select_related('course')
    course_id = request.GET.get('course', '').strip()
    query = request.GET.get('q', '').strip()
    if course_id.isdigit():
        applications = applications.filter(course_id=course_id)
    if query:
        applications = applications.filter(
            Q(full_name__icontains=query)
            | Q(reference__icontains=query)
            | Q(email__icontains=query)
            | Q(phone__icontains=query)
            | Q(national_id__icontains=query)
        )
    return applications, course_id, query


def _csv_safe(value):
    """Stop spreadsheet apps from running user input that starts like a formula."""
    value = '' if value is None else str(value)
    return "'" + value if value[:1] in ('=', '+', '-', '@') else value


@staff_member_required
def application_list_view(request):
    applications, course_id, query = _filtered_applications(request)

    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="applications.csv"'
        writer = csv.writer(response)
        writer.writerow([
            'Reference', 'Submitted', 'Course', 'Full name', 'Email', 'Phone', 'Date of birth',
            'Gender', 'KCSE grade', 'ID / birth cert no.', 'Residence', 'Next of kin',
            'Relationship', 'Kin phone', 'Kin email', 'Kin address',
        ])
        for a in applications:
            writer.writerow([_csv_safe(v) for v in (
                a.reference, a.submitted_at.strftime('%Y-%m-%d %H:%M'), a.course.title, a.full_name,
                a.email, a.phone, a.date_of_birth, a.get_gender_display(), a.kcse_grade, a.national_id,
                a.address, a.kin_name, a.kin_relationship, a.kin_phone, a.kin_email,
                a.kin_address,
            )])
        return response

    page = Paginator(applications, 25).get_page(request.GET.get('page'))
    return render(request, 'core/application_list.html', {
        'page': page,
        'total': page.paginator.count,
        'courses': Course.objects.all(),
        'selected_course': course_id,
        'query': query,
    })


@staff_member_required
def application_detail_view(request, pk):
    application = get_object_or_404(ApplicationSubmission.objects.select_related('course'), pk=pk)
    return render(request, 'core/application_detail.html', {'a': application})
