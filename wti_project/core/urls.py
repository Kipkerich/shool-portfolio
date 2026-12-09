from django.urls import path
from . import views

urlpatterns = [
    path('', views.home_view, name='home'),
    path('about/', views.about_view, name='about'),
    path('courses/', views.courses_view, name='courses'),
    path('courses/<int:course_id>/', views.course_detail_view, name='course_detail'),
    path('courses/<int:course_id>/apply/', views.apply_view, name='apply'),
    path('courses/<int:course_id>/apply/success/', views.application_success_view, name='application_success'),
    path('blog/', views.blog_view, name='blog'),
    path('contact/', views.contact_view, name='contact'),
    path('manage/applications/', views.application_list_view, name='application_list'),
    path('manage/applications/<int:pk>/', views.application_detail_view, name='application_detail'),
]