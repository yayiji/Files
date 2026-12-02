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
        raise RuntimeError(f"命令执行失败：{command[0]}\n{detail}") from exc


def repo_relative(path):
    try:
        return path.resolve().relative_to(ROOT)
    except ValueError as exc:
        raise ValueError(f"路径必须位于仓库内：{path}") from exc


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
        raise ValueError(f"未找到视频流：{path}")
    try:
        duration = float(data["format"]["duration"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"无法读取视频时长：{path}") from exc
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError(f"视频时长无效：{path}")
    return duration, video, any(s.get("codec_type") == "audio" for s in streams)


def main():
    parser = argparse.ArgumentParser(description="为仓库中的视频生成封面和 JSON 清单")
    parser.add_argument("--video-dir", type=Path, default=ROOT / "clips-20mb", help="视频目录（默认：clips-20mb）")
    parser.add_argument("--cover-dir", type=Path, default=ROOT / "clips-20mb" / "covers", help="封面目录（默认：clips-20mb/covers）")
    parser.add_argument("--output", type=Path, default=ROOT / "videos.json", help="清单文件（默认：videos.json）")
    parser.add_argument("--base-url", default="https://cdn.jsdelivr.net/gh/yayiji/Files@main", help="仓库根目录的 CDN 地址")
    args = parser.parse_args()

    for executable in ("ffmpeg", "ffprobe"):
        if not shutil.which(executable):
            parser.error(f"找不到 {executable}，请先安装 FFmpeg 并加入 PATH")
    for path in (args.video_dir, args.cover_dir, args.output):
        repo_relative(path)
    if not args.video_dir.is_dir():
        parser.error(f"视频目录不存在：{args.video_dir}")
    if not args.base_url.startswith(("https://", "http://")):
        parser.error("--base-url 必须以 https:// 或 http:// 开头")

    videos = sorted((p for p in args.video_dir.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS), key=lambda p: p.relative_to(args.video_dir).as_posix())
    if not videos:
        parser.error(f"未找到视频：{args.video_dir}")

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
        print(f"已处理：{relative}")
        if path.stat().st_size > 20_000_000:
            print(f"警告：{relative} 超过 20 MB，可能无法通过 jsDelivr 访问", file=sys.stderr)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary_manifest = args.output.with_name(args.output.name + ".tmp")
    try:
        temporary_manifest.write_text(json.dumps({"schemaVersion": 1, "videos": entries}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary_manifest.replace(args.output)
    finally:
        temporary_manifest.unlink(missing_ok=True)
    print(f"已生成 {len(entries)} 条视频信息：{args.output}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        sys.exit(1)
