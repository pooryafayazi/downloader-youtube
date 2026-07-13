# downloader\models.py
from django.db import models

class DownloadJob(models.Model):
    STATUS = [
    ("queued", "queued"),
    ("running", "running"),
    ("paused", "paused"),     
    ("stopping", "stopping"),  
    ("cancelled", "cancelled"),
    ("merging", "merging"),
    ("done", "done"),
    ("failed", "failed"),
]
    url = models.URLField()
    status = models.CharField(max_length=16, choices=STATUS, default="queued")

    format_selector = models.CharField(max_length=200, default="bv*[height<=1080]+ba/b[height<=1080]")
    output_name = models.CharField(max_length=200, blank=True, default="")

    title = models.CharField(max_length=300, blank=True, default="")
    progress = models.FloatField(default=0.0)  # 0..100
    speed = models.CharField(max_length=64, blank=True, default="")
    eta = models.CharField(max_length=64, blank=True, default="")
    filepath = models.CharField(max_length=500, blank=True, default="")
    error = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
