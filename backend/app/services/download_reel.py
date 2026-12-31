from datetime import datetime, timezone
from pathlib import Path
import subprocess
from urllib.parse import urlparse, urlunparse

import requests
import yt_dlp

from app.database.db import reels_collection


def _normalize_reel_url(url: str) -> str:
    """Strip tracking query params/fragments and normalize /reels/ -> /reel/."""
    parsed = urlparse(url.strip())
    path = parsed.path.replace("/reels/", "/reel/")
    if path and not path.endswith("/"):
        path += "/"
    return urlunparse((parsed.scheme, parsed.netloc.lower(), path, "", "", ""))


def _save_local_thumbnail(video_path: str, thumb_url: str | None) -> str | None:
    """Save a lightweight local thumbnail (<stem>_thumb.jpg) so UI never breaks when CDN URLs expire."""
    vp = Path(video_path)
    thumb_path = vp.parent / f"{vp.stem}_thumb.jpg"
    if thumb_path.is_file():
        return f"/downloads/{thumb_path.name}"

    if thumb_url:
        try:
            resp = requests.get(thumb_url, timeout=10)
            if resp.ok and resp.content:
                thumb_path.write_bytes(resp.content)
                return f"/downloads/{thumb_path.name}"
        except Exception:
            pass

    # Fallback: grab 1 frame from the downloaded mp4
    if vp.is_file():
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", str(vp),
                    "-vframes", "1",
                    "-vf", "scale=480:-2",
                    "-q:v", "3",
                    str(thumb_path),
                ],
                check=True,
                capture_output=True,
                timeout=30,
            )
            if thumb_path.is_file():
                return f"/downloads/{thumb_path.name}"
        except Exception as e:
            print("Thumbnail extraction failed:", repr(e))
    return None


def download_reel(url: str) -> dict:
    normalized_url = _normalize_reel_url(url)

    # Check if this reel is already saved and its video file still exists
    existing = reels_collection.find_one({"reel_url": {"$in": [normalized_url, url]}})
    if existing and existing.get("filename"):
        file_path = Path(existing["filename"])
        if file_path.is_file():
            reel_id = str(existing["_id"])
            existing["_id"] = reel_id
            return {"id": reel_id, "data": existing, "status": "existing"}

    download_dir = Path(__file__).resolve().parents[2] / "downloads"
    download_dir.mkdir(parents=True, exist_ok=True)

    ydl_opts = {
        "outtmpl": str(download_dir / "%(id)s.%(ext)s"),
        "format": "best[ext=mp4]/best",
        "quiet": True,
        # "cookiefile": "cookies.txt",  # enable if Instagram asks for login
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(normalized_url, download=True)
            filename = ydl.prepare_filename(info)

        uploader = (
            info.get("uploader")
            or info.get("channel")
            or info.get("uploader_id")
        )
        local_thumb = _save_local_thumbnail(filename, info.get("thumbnail"))

        reel_doc = {
            "title": info.get("title"),
            "uploader": uploader,
            "duration": info.get("duration"),
            "reel_url": normalized_url,
            "thumbnail": info.get("thumbnail"),
            "local_thumbnail": local_thumb,
            "filename": filename,
            "status": "processing",
            "created_at": datetime.now(timezone.utc),
        }

        # If previous document exists for this url without a valid file, update it; otherwise insert
        if existing:
            reels_collection.update_one({"_id": existing["_id"]}, {"$set": reel_doc})
            reel_id = str(existing["_id"])
        else:
            result = reels_collection.insert_one(reel_doc)
            reel_id = str(result.inserted_id)

        reel_doc["_id"] = reel_id
        return {"id": reel_id, "data": reel_doc, "status": "success"}

    except Exception as e:
        print("DOWNLOAD ERROR:", repr(e))
        raise RuntimeError(f"Failed to download reel: {e}") from e