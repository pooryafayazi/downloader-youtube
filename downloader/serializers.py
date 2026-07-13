# downloader\serializers.py
from rest_framework import serializers
from .models import DownloadJob


class JobCreateSerializer(serializers.Serializer):
    url = serializers.URLField()
    format_selector = serializers.CharField(required=False, allow_blank=True)
    custom_format = serializers.CharField(required=False, allow_blank=True)
    output_name = serializers.CharField(required=False, allow_blank=True)

class JobSerializer(serializers.ModelSerializer):
    class Meta:
        model = DownloadJob
        fields = "__all__"


