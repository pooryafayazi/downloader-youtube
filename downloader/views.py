# downloader/views.py
import os
import re

import yt_dlp
from django.conf import settings
from django.http import FileResponse, Http404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import DownloadJob
from .serializers import JobCreateSerializer, JobSerializer
from .downloader import start_download, safe_name, pause_job, resume_job, stop_job


class JobsView(APIView):
    def post(self, request):
        ser = JobCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        output_name = safe_name(ser.validated_data.get("output_name", ""))

        fmt = (ser.validated_data.get("format_selector") or "").strip()
        custom = (ser.validated_data.get("custom_format") or "").strip()

        if custom:
            fmt = custom
        if not fmt:
            fmt = "bv*[height<=1080]+ba/b[height<=1080]"

        job = DownloadJob.objects.create(
            url=ser.validated_data["url"],
            format_selector=fmt,
            output_name=output_name,
        )
        start_download(job.id)
        return Response({"job_id": job.id}, status=status.HTTP_201_CREATED)


class JobDetailView(APIView):
    def get(self, request, job_id: int):
        job = DownloadJob.objects.get(id=job_id)
        return Response(JobSerializer(job).data)


class JobFileView(APIView):
    def get(self, request, job_id: int):
        job = DownloadJob.objects.get(id=job_id)
        if job.status != "done":
            return Response({"detail": "Not ready"}, status=400)

        path = job.filepath
        if not path or not os.path.exists(path):
            raise Http404("File not found")

        return FileResponse(open(path, "rb"), as_attachment=True, filename=os.path.basename(path))


class JobPauseView(APIView):
    def post(self, request, job_id: int):
        job = DownloadJob.objects.get(id=job_id)
        if job.status != "running":
            return Response({"detail": f"Cannot pause from status={job.status}"}, status=400)

        if not pause_job(job_id):
            return Response({"detail": "Job not active"}, status=400)

        job.status = "paused"
        job.save(update_fields=["status"])
        return Response({"detail": "paused"})


class JobResumeView(APIView):
    def post(self, request, job_id: int):
        job = DownloadJob.objects.get(id=job_id)
        if job.status != "paused":
            return Response({"detail": f"Cannot resume from status={job.status}"}, status=400)

        if not resume_job(job_id):
            return Response({"detail": "Job not active"}, status=400)

        job.status = "running"
        job.save(update_fields=["status"])
        return Response({"detail": "running"})


class JobStopView(APIView):
    def post(self, request, job_id: int):
        job = DownloadJob.objects.get(id=job_id)
        if job.status not in ("running", "paused", "merging"):
            return Response({"detail": f"Cannot stop from status={job.status}"}, status=400)

        if not stop_job(job_id):
            return Response({"detail": "Job not active"}, status=400)

        job.status = "stopping"
        job.save(update_fields=["status"])
        return Response({"detail": "stopping"})
   

def _safe_name(name: str) -> str:
    name = (name or "").strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1F]', "_", name)
    name = re.sub(r"\s+", " ", name)
    return name[:180]


def _is_video_only(f: dict) -> bool:
    return f.get("vcodec") not in (None, "none") and f.get("acodec") in (None, "none")


def _is_audio_only(f: dict) -> bool:
    return f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")


def _pick_best_audio(formats: list[dict]) -> dict | None:
    audios = [f for f in formats if _is_audio_only(f)]
    if not audios:
        return None
    def key(f):
        abr = f.get("abr") or 0
        fs = f.get("filesize") or f.get("filesize_approx") or 0
        return (abr, fs)
    return max(audios, key=key)


def _pick_best_video_up_to(formats: list[dict], max_h: int) -> dict | None:
    videos = [f for f in formats if _is_video_only(f)]
    if not videos:
        return None

    capped = [f for f in videos if (f.get("height") or 0) <= max_h]
    if not capped:
        capped = videos

    def key(f):
        h = f.get("height") or 0
        fps = f.get("fps") or 0
        tbr = f.get("tbr") or 0
        fs = f.get("filesize") or f.get("filesize_approx") or 0
        return (h, fps, tbr, fs)

    return max(capped, key=key)


class ProbeView(APIView):
    def get(self, request):
        url = (request.query_params.get("url") or "").strip()
        if not url:
            return Response({"detail": "url is required"}, status=status.HTTP_400_BAD_REQUEST)

        ydl_opts = {
            "skip_download": True,
            "noplaylist": True,
            "force_ipv4": True,
            "quiet": True,

            "js_runtimes": {"node": {}},
            "remote_components": ["ejs:github"],
            "extractor_args": {"youtube": {"player_client": ["web", "tv"]}},
        }

        if getattr(settings, "COOKIEFILE", None) and os.path.exists(settings.COOKIEFILE):
            ydl_opts["cookiefile"] = settings.COOKIEFILE

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
        except Exception as e:
            return Response({"detail": str(e)}, status=400)

        title = info.get("title") or ""
        safe_title = _safe_name(title)

        formats = info.get("formats") or []

        cleaned = []
        for f in formats:
            fmt_id = str(f.get("format_id") or "")
            if fmt_id.startswith("sb"):
                continue
            vcodec = f.get("vcodec")
            acodec = f.get("acodec")
            if vcodec == "none" and acodec == "none":
                continue
            cleaned.append(f)

        recommended = [
            {"key": "auto_1080", "label": "خودکار تا 1080 (پیشنهادی)", "selector": "bv*[height<=1080]+ba/b[height<=1080]"},
            {"key": "auto_720",  "label": "خودکار تا 720",            "selector": "bv*[height<=720]+ba/b[height<=720]"},
            {"key": "best",      "label": "بهترین ممکن",              "selector": "bv*+ba/b"},
            {"key": "audio",     "label": "فقط صدا",                  "selector": "bestaudio/best"},
        ]

        best_audio = _pick_best_audio(cleaned)
        best_1080 = _pick_best_video_up_to(cleaned, 1080)
        best_720 = _pick_best_video_up_to(cleaned, 720)

        best_pairs = []
        def add_pair(key, label, v, a):
            if not v or not a:
                return
            best_pairs.append({
                "key": key,
                "label": label,
                "selector": f"{v.get('format_id')}+{a.get('format_id')}",
                "video": {
                    "id": str(v.get("format_id")),
                    "height": v.get("height"),
                    "fps": v.get("fps"),
                    "ext": v.get("ext"),
                },
                "audio": {
                    "id": str(a.get("format_id")),
                    "abr": a.get("abr"),
                    "ext": a.get("ext"),
                }
            })

        add_pair("pair_1080", "بهترین ترکیب تا 1080 (ID پیشنهادی)", best_1080, best_audio)
        add_pair("pair_720",  "بهترین ترکیب تا 720 (ID پیشنهادی)",  best_720, best_audio)

        formats_out = []
        for f in cleaned:
            formats_out.append({
                "id": str(f.get("format_id") or ""),
                "ext": f.get("ext"),
                "height": f.get("height"),
                "fps": f.get("fps"),
                "vcodec": f.get("vcodec"),
                "acodec": f.get("acodec"),
                "abr": f.get("abr"),
                "tbr": f.get("tbr"),
                "filesize": f.get("filesize") or f.get("filesize_approx"),
                "note": f.get("format_note"),
            })

        return Response({
            "title": title,
            "safe_title": safe_title,
            "recommended": recommended,
            "best_pairs": best_pairs,
            "formats": formats_out,
        })
    

