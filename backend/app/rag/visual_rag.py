from pathlib import Path
import shutil

import chromadb

from app.services.visual_embeddings import (
    generate_image_embeddings_batch,
    generate_text_embedding,
)

# Absolute path: same database no matter where the server starts
CHROMA_PATH = Path(__file__).resolve().parents[2] / "chroma_db"

client = chromadb.PersistentClient(path=str(CHROMA_PATH))

# New SigLIP 2 cosine collection (old reel_visual_gemini collection is left untouched)
visual_collection = client.get_or_create_collection(
    name="reel_visual_siglip2",
    metadata={"hnsw:space": "cosine"},
)


def get_legacy_visual_collection():
    """Access legacy reel_visual_gemini collection without creating it if absent."""
    try:
        return client.get_collection(name="reel_visual_gemini")
    except Exception:
        return None


FRAME_INTERVAL_SECONDS = 2  # must match extract_frames fps=0.5 setting


def store_visual_frames(
    frame_paths: list[str],
    video_id: str,
    timestamps: list[int] | None = None,
    batch_size: int = 8,
) -> int:
    if not frame_paths:
        return 0

    embeddings = generate_image_embeddings_batch(frame_paths, batch_size=batch_size)

    ids, metadatas, documents = [], [], []
    for index, frame_path in enumerate(frame_paths):
        ts = timestamps[index] if timestamps and index < len(timestamps) else index * FRAME_INTERVAL_SECONDS
        ids.append(f"{video_id}_frame_{index}")
        documents.append(f"frame_{index}")
        metadatas.append({
            "video_id": str(video_id),
            "frame_path": str(frame_path),
            "timestamp": int(ts),
        })

    if ids:
        # Remove any stale frames for this reel if frame count shrank on re-index
        try:
            visual_collection.delete(where={"video_id": str(video_id)})
        except Exception:
            pass

        visual_collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

        # Clean up extracted frame images from disk only after ChromaDB upsert succeeds
        frame_dirs = set()
        for frame_path in frame_paths:
            fp = Path(frame_path)
            frame_dirs.add(fp.parent)
            try:
                fp.unlink(missing_ok=True)
            except Exception as e:
                print(f"Warning: could not delete frame {fp}: {e}")

        for fdir in frame_dirs:
            if fdir.is_dir() and fdir.name.endswith("_frames"):
                try:
                    shutil.rmtree(fdir, ignore_errors=True)
                except Exception as e:
                    print(f"Warning: could not remove frame directory {fdir}: {e}")

    return len(ids)


def search_visual(
    query: str,
    top_k: int = 5,
    video_id: str | None = None,
    min_score: float | None = None,
) -> list[dict]:
    total = visual_collection.count()
    if total == 0:
        return []

    n_results = max(1, min(top_k, total))
    query_embedding = generate_text_embedding(query)

    results = visual_collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        where={"video_id": video_id} if video_id else None,
        include=["metadatas", "distances"],
    )

    metas = (results.get("metadatas") or [[]])[0]
    dists = (results.get("distances") or [[]])[0]

    hits = []
    for meta, dist in zip(metas, dists):
        similarity = round(1.0 - float(dist), 4)
        if min_score is not None and similarity < min_score:
            continue
        hits.append({
            "video_id": meta["video_id"],
            "timestamp": meta.get("timestamp"),
            "similarity": similarity,
            "frame_path": meta["frame_path"],
        })
    return hits
