# downloader\routing.py
from django.urls import re_path
from .consumers import JobConsumer

websocket_urlpatterns = [
    re_path(r"ws/jobs/(?P<job_id>\d+)/$", JobConsumer.as_asgi()),
]