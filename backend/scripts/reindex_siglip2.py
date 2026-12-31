"""
Re-index all existing reels' extracted frames into the SigLIP 2 ChromaDB collection
(`reel_visual_siglip2`), copying timestamps from the legacy `reel_visual_gemini`
collection when available. Safe to run multiple times (uses upsert).
"""

import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(dotenv_path=BACKEND_ROOT / ".env")

from app.database.db import reels_collection  # noqa: E402
from app.rag.visual_rag import (  # noqa: E402
    FRAME_INTERVAL_SECONDS,
    get_legacy_visual_collection,
    store_visual_frames,
)
from app.services.extract_frames import extract_frames  # noqa: E402


def _legacy_timestamps_for_reel(legacy_col, video_id: str) -> dict[str, int]:
    """Return a map of resolved frame_path -> timestamp from the legacy collection."""
    ts_map: dict[str, int] = {}
    if legacy_col is None:
        return ts_map
    try:
        items = legacy_col.get(where={"video_id": video_id})
        for meta in items.get("metadatas") or []:
            if not isinstance(meta, dict):
                continue
            fpath = meta.get("frame_path")
            ts = meta.get("timestamp")
            if fpath and ts is not None:
                ts_map[str(Path(fpath).resolve())] = int(ts)
                ts_map[Path(fpath).name] = int(ts)
    except Exception as e:
        print(f"  Warning reading legacy metadata for {video_id}: {e}")
    return ts_map


def main():
    legacy_col = get_legacy_visual_collection()
    reels = list(reels_collection.find().sort("_id", 1))
    print(f"Found {len(reels)} reel(s) in MongoDB.")

    total_indexed = 0
    for doc in reels:
        video_id = str(doc["_id"])
        title = doc.get("title") or "Untitled"
        video_path_str = doc.get("filename")
        if not video_path_str:
            print(f"[SKIP] {video_id} ({title}): no video filename")
            continue

        video_path = Path(video_path_str)
        frames_dir = video_path.parent / f"{video_path.stem}_frames"
        frame_paths = [str(p) for p in sorted(frames_dir.glob("frame_*.jpg"))] if frames_dir.is_dir() else []

        if not frame_paths and video_path.is_file():
            print(f"[EXTRACT] {video_id} ({title}): extracting frames from {video_path.name}...")
            frame_paths = extract_frames(str(video_path))

        if not frame_paths:
            print(f"[SKIP] {video_id} ({title}): no frames on disk")
            continue

        legacy_ts = _legacy_timestamps_for_reel(legacy_col, video_id)
        timestamps = []
        for idx, fp in enumerate(frame_paths):
            resolved = str(Path(fp).resolve())
            name = Path(fp).name
            ts = legacy_ts.get(resolved, legacy_ts.get(name, idx * FRAME_INTERVAL_SECONDS))
            timestamps.append(ts)

        count = store_visual_frames(frame_paths, video_id=video_id, timestamps=timestamps)
        total_indexed += count
        print(f"[OK] {video_id} ({title}): indexed {count} frames into reel_visual_siglip2")

    print(f"Done. Total frames indexed: {total_indexed}")


if __name__ == "__main__":
    main()
