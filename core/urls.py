from django.urls import path
from . import views

urlpatterns = [
    path('', views.landing, name='landing'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('setup/', views.setup, name='setup'),
    path('sync/', views.sync_page, name='sync'),
    path('sync/github/', views.sync_github, name='sync_github'),
    path('upload/linkedin/', views.upload_linkedin, name='upload_linkedin'),
    path('upload/resume/', views.upload_resume, name='upload_resume'),
    path('analyze/', views.analyze, name='analyze'),
    path('report/latest/', views.latest_report, name='latest_report'),
    path('report/<int:pk>/', views.report_detail, name='report_detail'),
    path('history/', views.history, name='history'),
]
