from django.contrib import admin
from .models import Blog, FAQ, Course, ApplicationSettings, ApplicationSubmission

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('title', 'level', 'is_open')
    search_fields = ('title', 'description')
    list_filter = ('level', 'is_open')
    list_editable = ('is_open',)

@admin.register(ApplicationSettings)
class ApplicationSettingsAdmin(admin.ModelAdmin):
    """One row only: the address that receives every new application."""
    list_display = ('notification_email',)

    def has_add_permission(self, request):
        return not ApplicationSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(ApplicationSubmission)
class ApplicationSubmissionAdmin(admin.ModelAdmin):
    list_display = ('reference', 'full_name', 'course', 'kcse_grade', 'email', 'phone', 'submitted_at', 'email_sent')
    list_filter = ('course', 'kcse_grade', 'submitted_at', 'email_sent')
    search_fields = ('reference', 'full_name', 'email', 'phone', 'national_id', 'kin_name')
    readonly_fields = ('reference', 'submitted_at', 'email_sent')
    date_hierarchy = 'submitted_at'
    fieldsets = (
        (None, {'fields': ('reference', 'course', 'submitted_at', 'email_sent')}),
        ('Personal details', {'fields': (
            'full_name', 'email', 'phone', 'date_of_birth', 'gender', 'national_id', 'address', 'kcse_grade')}),
        ('Next of kin', {'fields': (
            'kin_name', 'kin_relationship', 'kin_phone', 'kin_email', 'kin_address')}),
        ('Legacy data', {'fields': ('data',), 'classes': ('collapse',)}),
    )

@admin.register(Blog)
class BlogAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'date')
    list_filter = ('category', 'date')
    search_fields = ('title', 'category', 'content')
    date_hierarchy = 'date'
    ordering = ('-date',)
    fieldsets = (
        ('Article Information', {
            'fields': ('title', 'category', 'date', 'content')
        }),
        ('Media & Static References', {
            'fields': ('image', 'image_path'),
            'description': 'Upload a new blog image OR provide a static path reference.'
        }),
    )

@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ('question', 'order')
    search_fields = ('question', 'answer')
    ordering = ('order', 'id')
