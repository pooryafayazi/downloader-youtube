# ytdl.py
import argparse
import os
import subprocess
import sys


def run(cmd: list[str]) -> int:
    print("\n> " + " ".join(cmd) + "\n")
    return subprocess.call(cmd)


def ensure_output_dir(out_template: str) -> None:
    out_template = out_template.replace("/", os.sep)

    out_dir = os.path.dirname(out_template)
    if not out_dir:
        out_dir = "downloads"
    os.makedirs(out_dir, exist_ok=True)


def main():
    parser = argparse.ArgumentParser(description="YouTube downloader (yt-dlp wrapper)")
    parser.add_argument("url", help="YouTube URL")
    parser.add_argument(
        "-o", "--out", default="downloads/%(title)s.%(ext)s", help="Output template"
    )
    parser.add_argument(
        "-q",
        "--quality",
        default="best",
        choices=["best", "1080", "720", "audio"],
        help="Quality preset",
    )
    parser.add_argument(
        "--cookies-from-browser",
        default=None,
        help="Use browser cookies. Example: chrome or edge or firefox",
    )
    parser.add_argument(
        "--sub", action="store_true", help="Download subtitles if available"
    )
    parser.add_argument(
        "--no-playlist",
        action="store_true",
        help="Download single video only (no playlist)",
    )
    args = parser.parse_args()

    ensure_output_dir(args.out)

    if args.quality == "best":
        fmt = "bv*+ba/b"
    elif args.quality == "1080":
        fmt = "bv*[height<=1080]+ba/b[height<=1080]"
    elif args.quality == "720":
        fmt = "bv*[height<=720]+ba/b[height<=720]"
    elif args.quality == "audio":
        fmt = "bestaudio/best"
    else:
        fmt = "bv*+ba/b"

    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        args.url,
        "-f",
        fmt,
        "-o",
        args.out,
        "--merge-output-format",
        "mp4",
        "--retries",
        "10",
        "--fragment-retries",
        "10",
        "--concurrent-fragments",
        "1",
    ]

    if args.no_playlist:
        cmd.append("--no-playlist")

    if args.sub:
        cmd += [
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs",
            "fa,en.*",
            "--convert-subs",
            "srt",
        ]

    if args.cookies_from_browser:
        cmd += ["--cookies-from-browser", args.cookies_from_browser]

    if args.quality == "audio":
        cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]

    return run(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
