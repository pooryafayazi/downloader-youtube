# downloader/downloader.py
import os
import re
import threading
import time

import yt_dlp
from yt_dlp.utils import DownloadCancelled  
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings

from .models import DownloadJob

def safe_name(name: str) -> str:
    name = (name or "").strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1F]', "_", name) 
    name = re.sub(r"\s+", " ", name)
    return name[:180] if name else ""


def push(job_id: int, data: dict):
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"job_{job_id}",
        {"type": "job_update", "data": data},
    )


class JobControl:
    def __init__(self):
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self._paused_sent = False


_controls: dict[int, JobControl] = {}
_controls_lock = threading.Lock()


def _get_control(job_id: int) -> JobControl | None:
    with _controls_lock:
        return _controls.get(job_id)


def _set_control(job_id: int, ctrl: JobControl):
    with _controls_lock:
        _controls[job_id] = ctrl


def _remove_control(job_id: int):
    with _controls_lock:
        _controls.pop(job_id, None)


def pause_job(job_id: int) -> bool:
    ctrl = _get_control(job_id)
    if not ctrl:
        return False
    ctrl.pause_event.set()
    return True


def resume_job(job_id: int) -> bool:
    ctrl = _get_control(job_id)
    if not ctrl:
        return False
    ctrl._paused_sent = False
    ctrl.pause_event.clear()
    return True


def stop_job(job_id: int) -> bool:
    ctrl = _get_control(job_id)
    if not ctrl:
        return False
    ctrl.stop_event.set()
    ctrl.pause_event.clear()
    return True


def start_download(job_id: int):
    ctrl = JobControl()
    _set_control(job_id, ctrl)
    t = threading.Thread(target=_run_download, args=(job_id, ctrl), daemon=True)
    t.start()


def _run_download(job_id: int, ctrl: JobControl):
    job = DownloadJob.objects.get(id=job_id)
    job.status = "running"
    job.save(update_fields=["status"])
    push(job_id, {"status": "running", "progress": 0})

    os.makedirs(settings.DOWNLOAD_DIR, exist_ok=True)

    def hook(d):
        if ctrl.stop_event.is_set():
            raise DownloadCancelled("Stopped by user")

        if ctrl.pause_event.is_set():
            if not ctrl._paused_sent:
                ctrl._paused_sent = True
                try:
                    job.status = "paused"
                    job.save(update_fields=["status"])
                except Exception:
                    pass
                push(job_id, {"status": "paused"})
            while ctrl.pause_event.is_set():
                if ctrl.stop_event.is_set():
                    raise DownloadCancelled("Stopped by user")
                time.sleep(0.2)

            try:
                job.status = "running"
                job.save(update_fields=["status"])
            except Exception:
                pass
            push(job_id, {"status": "running"})

        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            p = (downloaded / total * 100.0) if total else 0.0

            payload = {
                "status": "running",
                "progress": round(p, 2),
                "speed": d.get("speed"),
                "eta": d.get("eta"),
            }
            job.progress = payload["progress"]
            job.save(update_fields=["progress"])
            push(job_id, payload)

        if d.get("status") == "finished":
            job.status = "merging"
            job.save(update_fields=["status"])
            push(job_id, {"status": "merging", "progress": 99.0})

    base = safe_name(job.output_name) if job.output_name else f"job_{job_id}_%(title)s"
    outtmpl = os.path.join(settings.DOWNLOAD_DIR, base + ".%(ext)s")

    ydl_opts = {
        "format": job.format_selector,
        "outtmpl": outtmpl,
        "merge_output_format": "mp4",
        "retries": 10,
        "fragment_retries": 10,
        "concurrent_fragment_downloads": 1,
        "noplaylist": True,
        "progress_hooks": [hook],

        "continuedl": True,

        "js_runtimes": {"node": {}},
        "remote_components": ["ejs:github"],
        
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        
        "extractor_args": {
            "youtube": {
                "player_client": ["android", "web"],
                "player_skip": ["webpage", "configs"],
            }
        },
        
        "force_ipv4": True,
    }

    if getattr(settings, "COOKIEFILE", None) and os.path.exists(settings.COOKIEFILE):
        ydl_opts["cookiefile"] = settings.COOKIEFILE

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(job.url, download=True)
            job.title = info.get("title") or ""

            real_path = ydl.prepare_filename(info)
            real_mp4 = os.path.splitext(real_path)[0] + ".mp4"

        if job.output_name:
            desired = os.path.join(settings.DOWNLOAD_DIR, safe_name(job.output_name) + ".mp4")
            if os.path.exists(real_mp4) and real_mp4 != desired:
                os.replace(real_mp4, desired)
                real_mp4 = desired

        job.filepath = real_mp4
        job.progress = 100.0
        job.status = "done"
        job.save(update_fields=["title", "filepath", "progress", "status"])
        push(job_id, {"status": "done", "progress": 100.0, "title": job.title, "filepath": job.filepath})

    except DownloadCancelled:
        job.status = "cancelled"
        job.save(update_fields=["status"])
        push(job_id, {"status": "cancelled"})
    except Exception as e:
        job.status = "failed"
        job.error = str(e)
        job.save(update_fields=["status", "error"])
        push(job_id, {"status": "failed", "error": job.error})
    finally:
        _remove_control(job_id)