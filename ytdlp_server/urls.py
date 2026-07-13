# ytdlp_server\urls.py
from django.contrib import admin
from django.urls import path, include
from downloader.ui import index_view

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", index_view),                 # UI
    path("api/", include("downloader.urls")),
]
