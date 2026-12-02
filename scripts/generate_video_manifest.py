#!/usr/bin/env python3
"""Generate video covers and a jsDelivr-ready manifest using FFmpeg."""

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
VIDEO_EXTENSIONS = {".mp4", ".m4v", ".mov", ".webm", ".mkv"}


def run(command):
    try:
        return subprocess.run(command, check=True, capture_output=True, text=True).stdout
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() or str(exc)
        raise RuntimeError(f"Command failed: {command[0]}\n{detail}") from exc


def repo_relative(path):
    try:
        return path.resolve().relative_to(ROOT)
    except ValueError as exc:
        raise ValueError(f"Path must be inside the repository: {path}") from exc


def cdn_url(base_url, path):
    return base_url.rstrip("/") + "/" + quote(repo_relative(path).as_posix(), safe="/")


def probe(path):
    data = json.loads(run([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height:stream_disposition=attached_pic",
        "-of", "json", str(path),
    ]))
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if not video:
        raise ValueError(f"No video stream found: {path}")
    try:
        duration = float(data["format"]["duration"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Could not read video duration: {path}") from exc
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError(f"Invalid video duration: {path}")
    return duration, video, any(s.get("codec_type") == "audio" for s in streams)


def main():
    parser = argparse.ArgumentParser(description="Generate video covers and a JSON manifest")
    parser.add_argument("--video-dir", type=Path, default=ROOT / "clips-20mb", help="Video directory (default: clips-20mb)")
    parser.add_argument("--cover-dir", type=Path, default=ROOT / "clips-20mb" / "covers", help="Cover directory (default: clips-20mb/covers)")
    parser.add_argument("--output", type=Path, default=ROOT / "videos.json", help="Manifest file (default: videos.json)")
    parser.add_argument("--base-url", default="https://cdn.jsdelivr.net/gh/yayiji/Files@main", help="CDN base URL for the repository root")
    args = parser.parse_args()

    for executable in ("ffmpeg", "ffprobe"):
        if not shutil.which(executable):
            parser.error(f"{executable} not found; install FFmpeg and add it to PATH")
    for path in (args.video_dir, args.cover_dir, args.output):
        repo_relative(path)
    if not args.video_dir.is_dir():
        parser.error(f"Video directory does not exist: {args.video_dir}")
    if not args.base_url.startswith(("https://", "http://")):
        parser.error("--base-url must start with https:// or http://")

    videos = sorted((p for p in args.video_dir.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS), key=lambda p: p.relative_to(args.video_dir).as_posix())
    if not videos:
        parser.error(f"No videos found: {args.video_dir}")

    entries = []
    for path in videos:
        relative = path.relative_to(args.video_dir)
        # Keep the original extension in the cover name to avoid collisions.
        cover = args.cover_dir / relative.parent / (relative.name + ".jpg")
        repo_relative(cover)
        duration, stream, has_audio = probe(path)
        cover.parent.mkdir(parents=True, exist_ok=True)
        temporary = cover.with_name(cover.name + ".tmp.jpg")
        try:
            run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-ss", f"{duration * 0.25:.3f}", "-i", str(path),
                "-map", "0:V:0", "-frames:v", "1", "-vf", "scale='min(960,iw)':-2",
                "-q:v", "3", str(temporary),
            ])
            temporary.replace(cover)
        finally:
            temporary.unlink(missing_ok=True)
        entries.append({
            "id": relative.as_posix(),
            "title": path.stem,
            "videoUrl": cdn_url(args.base_url, path),
            "coverUrl": cdn_url(args.base_url, cover),
            "durationSeconds": round(duration, 3),
            "width": stream.get("width"),
            "height": stream.get("height"),
            "sizeBytes": path.stat().st_size,
            "videoCodec": stream.get("codec_name"),
            "hasAudio": has_audio,
        })
        print(f"Processed: {relative}")
        if path.stat().st_size > 20_000_000:
            print(f"Warning: {relative} exceeds 20 MB and may not be available through jsDelivr", file=sys.stderr)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary_manifest = args.output.with_name(args.output.name + ".tmp")
    try:
        temporary_manifest.write_text(json.dumps({"schemaVersion": 1, "videos": entries}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary_manifest.replace(args.output)
    finally:
        temporary_manifest.unlink(missing_ok=True)
    print(f"Generated {len(entries)} video entries: {args.output}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
