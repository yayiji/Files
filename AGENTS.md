# Repository guide

## Writing style

- Use short, concise sentences.
- Present all content as lists.
- Keep `README.md` within 20 lines.
- Write most of `AGENTS.md` in English.

## Purpose

- Store books and videos for demos in other projects.
- Store videos in `clips-20mb/`.
- Store video metadata in root-level `videos.json`.

## Generate video metadata

- Install Python 3.8 or newer and FFmpeg.
- Ensure `ffmpeg` and `ffprobe` are on `PATH`.
- On macOS, install FFmpeg with `brew install ffmpeg`.
- Run `python3 scripts/generate_video_manifest.py` from the repository root.
- Run `python3 scripts/generate_video_manifest.py --help` for options.
- Supported formats are MP4, M4V, MOV, WebM, and MKV.
- The script scans video directories recursively.
- It saves covers under `clips-20mb/covers/`.
- It extracts each cover at 25% of the video duration.
- Covers are JPEG files up to 960 pixels wide.
- Cover names retain the video's relative path and extension.
- The script regenerates covers and `videos.json` on each run.
- Remove covers of deleted videos manually.
- Keep input, cover, and output paths inside the repository.
- Set `--base-url` to change the CDN base URL.
- Set `--video-dir`, `--cover-dir`, or `--output` to change paths.
- Commit and push videos, covers, and the manifest together.

## Manifest

- Default URL: `https://cdn.jsdelivr.net/gh/yayiji/Files@main/videos.json`.
- `schemaVersion` identifies the manifest format.
- `videos` contains entries sorted by relative path.
- `id` is the path relative to the video directory.
- Moving or renaming a video changes its `id`.
- `title` is the filename without its extension.
- `videoUrl` and `coverUrl` are URL-encoded CDN addresses.
- `durationSeconds` is the duration in seconds, rounded to three decimals.
- `width` and `height` are the video dimensions in pixels.
- `sizeBytes` is the video file size in bytes.
- `videoCodec` is the video codec.
- `hasAudio` indicates whether an audio stream exists.

## CDN

- The default URL uses the `main` branch.
- Make the repository public and push changes before requesting files.
- Branch URLs may be cached for approximately 12 hours.
- For a stable release, set `--base-url` to the planned tag URL.
- Commit the generated files, then tag and push that commit.
- Fetch the manifest from the same tag.
- Use a new tag for changes to fixed-version URLs.
- See [jsDelivr caching](https://github.com/jsdelivr/jsdelivr#caching).
- jsDelivr documents default limits of 20 MB per GitHub file and 150 MB per package.
- Check the current [jsDelivr restrictions](https://github.com/jsdelivr/jsdelivr#restrictions).
- Review the [terms of use](https://github.com/jsdelivr/jsdelivr/blob/master/Terms%20of%20Use.md) before hosting media.
- The terms restrict general-purpose media hosting, including large quantities of videos.
