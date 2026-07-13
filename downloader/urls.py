# downloader\urls.py
from django.urls import path
from .views import (
    JobsView, JobDetailView, JobFileView, ProbeView,
    JobPauseView, JobResumeView, JobStopView
)

urlpatterns = [
    path("probe/", ProbeView.as_view()),
    path("jobs/", JobsView.as_view()),
    path("jobs/<int:job_id>/", JobDetailView.as_view()),
    path("jobs/<int:job_id>/file/", JobFileView.as_view()),

    path("jobs/<int:job_id>/pause/", JobPauseView.as_view()),
    path("jobs/<int:job_id>/resume/", JobResumeView.as_view()),
    path("jobs/<int:job_id>/stop/", JobStopView.as_view()),
]

