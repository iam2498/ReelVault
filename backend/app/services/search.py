import os
import re
from pathlib import Path
from bson import ObjectId

from app.database.db import reels_collection
from app.rag.rag import retrieve_chunks
from app.rag.visual_rag import search_visual

MIN_TEXT_SIMILARITY = 0.25
MIN_VISUAL_SCORE = float(os.getenv("MIN_VISUAL_SCORE", "0.08"))
RRF_K = 60


def _resolve_fallback_thumbnail(doc: dict) -> str | None:
    fn = doc.get("filename")
    if not fn:
        return doc.get("local_thumbnail")
    stem = Path(fn).stem
    downloads_dir = Path(__file__).resolve().parent.parent.parent / "downloads"
    local_thumb = downloads_dir / f"{stem}_thumb.jpg"
    if local_thumb.is_file():
        return f"/downloads/{local_thumb.name}"
    frames_dir = downloads_dir / f"{stem}_frames"
    if frames_dir.exists():
        first_frame = next(frames_dir.glob("*.jpg"), None)
        if first_frame:
            return f"/downloads/{stem}_frames/{first_frame.name}"
    return doc.get("local_thumbnail")


def search_text(query: str, top_k: int) -> list[dict]:
    """Wraps retrieve_chunks from rag.py into a common format."""
    raw = retrieve_chunks(query, top_k)
    items = []

    if isinstance(raw, dict) and "documents" in raw:
        docs = raw["documents"][0]
        metas = raw["metadatas"][0]
        dists = (raw.get("distances") or [[None] * len(docs)])[0]
        for doc, meta, dist in zip(docs, metas, dists):
            items.append({
                "text": doc,
                "metadata": meta or {},
                "similarity": None if dist is None else 1 - dist,
            })
    elif isinstance(raw, list):
        items = [i for i in raw if isinstance(i, dict)]

    hits = []
    for item in items:
        meta = item.get("metadata") or {}
        video_id = item.get("video_id") or meta.get("video_id")
        if not video_id:
            continue

        if item.get("similarity") is not None:
            sim = item["similarity"]
        elif item.get("score") is not None:
            sim = item["score"]
        elif item.get("distance") is not None:
            sim = 1 - item["distance"]
        else:
            sim = 0.5

        sim = max(0.0, min(1.0, float(sim)))
        if sim < MIN_TEXT_SIMILARITY:
            continue

        hits.append({
            "video_id": str(video_id),
            "similarity": sim,
            "snippet": item.get("text") or item.get("document") or item.get("content") or "",
        })
    return hits


def _keyword_search(query: str) -> dict[str, dict]:
    """Fast local keyword match across MongoDB reel metadata and transcripts."""
    q = query.strip().lower()
    if not q:
        return {}

    terms = [t for t in re.split(r"\s+", q) if len(t) >= 2]
    if not terms:
        terms = [q]

    matches: dict[str, dict] = {}

    for doc in reels_collection.find():
        vid = str(doc["_id"])
        fields = [
            ("title", doc.get("title") or "", 1.0),
            ("uploader", doc.get("uploader") or "", 0.95),
            ("summary", doc.get("summary") or "", 0.9),
            ("transcript", doc.get("transcript") or "", 0.85),
        ]
        best_score = 0.0
        snippet = None
        for _, text, weight in fields:
            lower_text = text.lower()
            if not lower_text:
                continue
            if q in lower_text:
                is_word = bool(re.search(rf"\b{re.escape(q)}\b", lower_text))
                best_score = max(best_score, weight if is_word else weight * 0.55)
                snippet = snippet or text[:180]
            else:
                matched_terms = sum(1 for t in terms if t in lower_text)
                if matched_terms > 0:
                    ratio = matched_terms / len(terms)
                    best_score = max(best_score, weight * 0.75 * ratio)
                    snippet = snippet or text[:180]

        if best_score > 0:
            matches[vid] = {
                "keyword": best_score,
                "snippet": snippet,
            }

    return matches


def search_visual_grouped(query: str, limit: int = 10, min_score: float = MIN_VISUAL_SCORE) -> list[dict]:
    """
    Query SigLIP 2 frame embeddings, filter by min_score BEFORE ranking/fusion,
    group by reel (video_id), and rank by best frame score.
    """
    frame_hits = search_visual(query, top_k=max(limit * 8, 60), min_score=min_score)
    best_by_reel: dict[str, dict] = {}
    for hit in frame_hits:
        vid = hit["video_id"]
        prev = best_by_reel.get(vid)
        if prev is None or hit["similarity"] > prev["similarity"]:
            best_by_reel[vid] = hit

    return sorted(best_by_reel.values(), key=lambda h: h["similarity"], reverse=True)[:limit]


def search_reels(query: str, limit: int = 10, min_visual_score: float = MIN_VISUAL_SCORE) -> list[dict]:
    """
    Hybrid search combining local transcript/keyword search and SigLIP 2 visual frame search
    via Reciprocal Rank Fusion (RRF), without comparing raw scores across models.
    MIN_VISUAL_SCORE is applied before RRF so unrelated frames never enter results.
    """
    # 1. Text/Speech branch: keyword + MiniLM semantic transcript search
    text_pool: dict[str, dict] = {}
    for vid, kw in _keyword_search(query).items():
        text_pool[vid] = {"score": kw["keyword"], "snippet": kw.get("snippet")}

    for hit in search_text(query, limit * 3):
        vid = hit["video_id"]
        cur = text_pool.get(vid)
        if cur is None:
            text_pool[vid] = {"score": hit["similarity"], "snippet": hit.get("snippet")}
        else:
            cur["score"] = max(cur["score"], hit["similarity"])
            cur["snippet"] = cur["snippet"] or hit.get("snippet")

    text_ranked = sorted(text_pool.items(), key=lambda kv: kv[1]["score"], reverse=True)

    # 2. Visual branch: SigLIP 2 frames filtered by min_visual_score BEFORE RRF, grouped by reel
    visual_ranked = search_visual_grouped(query, limit=limit * 3, min_score=min_visual_score)

    # 3. Merge via Reciprocal Rank Fusion (rank-based, model-agnostic)
    fused: dict[str, dict] = {}

    for rank, (vid, data) in enumerate(text_ranked, start=1):
        entry = fused.setdefault(vid, {
            "rrf": 0.0,
            "has_text": False,
            "has_visual": False,
            "snippet": None,
            "timestamp": None,
            "visual_score": None,
        })
        entry["rrf"] += 1.0 / (RRF_K + rank)
        entry["has_text"] = True
        entry["snippet"] = data.get("snippet")

    for rank, hit in enumerate(visual_ranked, start=1):
        vid = hit["video_id"]
        entry = fused.setdefault(vid, {
            "rrf": 0.0,
            "has_text": False,
            "has_visual": False,
            "snippet": None,
            "timestamp": None,
            "visual_score": None,
        })
        entry["rrf"] += 1.0 / (RRF_K + rank)
        entry["has_visual"] = True
        entry["timestamp"] = hit.get("timestamp")
        entry["visual_score"] = hit.get("similarity")

    if not fused:
        return []

    ranked = sorted(fused.items(), key=lambda kv: kv[1]["rrf"], reverse=True)[:limit]
    max_possible_rrf = 2.0 / (RRF_K + 1)

    ids = [ObjectId(v) for v, _ in ranked if ObjectId.is_valid(v)]
    docs = {
        str(d["_id"]): d
        for d in reels_collection.find({"_id": {"$in": ids}})
    }

    results = []
    for video_id, e in ranked:
        doc = docs.get(video_id)
        if not doc:
            continue

        if e["has_text"] and e["has_visual"]:
            matched_on = "both"
        elif e["has_visual"]:
            matched_on = "visuals"
        else:
            matched_on = "speech"

        results.append({
            "id": video_id,
            "title": doc.get("title"),
            "thumbnail": doc.get("thumbnail"),
            "fallback_thumbnail": _resolve_fallback_thumbnail(doc),
            "summary": doc.get("summary"),
            "reel_url": doc.get("reel_url"),
            "duration": doc.get("duration"),
            "uploader": doc.get("uploader"),
            "status": doc.get("status"),
            "collection": doc.get("collection") or "General",
            "score": round((e["rrf"] / max_possible_rrf) * 100),
            "visual_score": e["visual_score"],
            "matched_on": matched_on,
            "snippet": e["snippet"],
            "timestamp": e["timestamp"],
        })
    return results


def list_reels(limit: int = 50, skip: int = 0) -> list[dict]:
    cursor = reels_collection.find().sort("_id", -1).skip(skip).limit(limit)
    return [
        {
            "id": str(d["_id"]),
            "title": d.get("title"),
            "thumbnail": d.get("thumbnail"),
            "fallback_thumbnail": _resolve_fallback_thumbnail(d),
            "summary": d.get("summary"),
            "reel_url": d.get("reel_url"),
            "duration": d.get("duration"),
            "uploader": d.get("uploader"),
            "status": d.get("status"),
            "collection": d.get("collection") or "General",
            "created_at": d["created_at"].isoformat() if d.get("created_at") else None,
        }
        for d in cursor
    ]
