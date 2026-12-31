import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from pathlib import Path
import re
from bson import ObjectId

from app.database.db import reels_collection
from app.rag.rag import retrieve_chunks
from app.rag.visual_rag import search_visual, visual_collection

TEXT_WEIGHT = 0.55     # speech/transcript semantic match
VISUAL_WEIGHT = 0.35   # visual vector match
KEYWORD_WEIGHT = 0.70  # direct keyword match across title, uploader, summary, transcript, visual notes

MIN_TEXT_SIMILARITY = 0.25
MIN_VISUAL_SIMILARITY = 0.42
VISUAL_SEARCH_TIMEOUT_SEC = 2.0
VISUAL_COOLDOWN_SEC = 60.0

_visual_executor = ThreadPoolExecutor(max_workers=1)
_visual_cooldown_until = 0.0


def _resolve_fallback_thumbnail(doc: dict) -> str | None:
    fn = doc.get("filename")
    if not fn:
        return None
    stem = Path(fn).stem
    downloads_dir = Path(__file__).resolve().parent.parent.parent / "downloads"
    frames_dir = downloads_dir / f"{stem}_frames"
    if frames_dir.exists():
        first_frame = next(frames_dir.glob("*.jpg"), None)
        if first_frame:
            return f"/downloads/{stem}_frames/{first_frame.name}"
    return None


def search_text(query: str, top_k: int) -> list[dict]:
    """Wraps retrieve_chunks from rag.py into a simple common format."""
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


def _search_visual_safe(query: str, top_k: int) -> list[dict]:
    """Run visual vector search with a strict timeout and cooldown so UI search never hangs."""
    global _visual_cooldown_until
    now = time.monotonic()
    if now < _visual_cooldown_until:
        return []

    future = _visual_executor.submit(search_visual, query, top_k)
    try:
        hits = future.result(timeout=VISUAL_SEARCH_TIMEOUT_SEC)
        return [h for h in hits if h.get("similarity", 0) >= MIN_VISUAL_SIMILARITY]
    except (FuturesTimeoutError, Exception) as e:
        _visual_cooldown_until = time.monotonic() + VISUAL_COOLDOWN_SEC
        print("Visual search skipped/timed out (cooldown 60s):", repr(e))
        return []


def _keyword_search(query: str) -> dict[str, dict]:
    """Fast local keyword match across MongoDB fields and ChromaDB visual frame metadata."""
    q = query.strip().lower()
    if not q:
        return {}

    terms = [t for t in re.split(r"\s+", q) if len(t) >= 2]
    if not terms:
        terms = [q]

    matches: dict[str, dict] = {}

    # 1. Search MongoDB reels (title, uploader, summary, transcript)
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
                # Boost whole-word matches above mid-word substrings (e.g. "art" in "party")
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
                "timestamp": None,
                "frame_note": None,
            }

    # 2. Search local ChromaDB visual frame descriptions, visible_text, scene, objects
    try:
        vis_data = visual_collection.get(include=["documents", "metadatas"])
        for doc_text, meta in zip(vis_data.get("documents") or [], vis_data.get("metadatas") or []):
            if not isinstance(meta, dict):
                continue
            vid = str(meta.get("video_id") or "")
            if not vid:
                continue
            combined = " ".join([
                str(doc_text or ""),
                str(meta.get("scene") or ""),
                str(meta.get("visible_text") or ""),
                str(meta.get("objects") or ""),
                str(meta.get("activities") or ""),
            ])
            lower_combined = combined.lower()
            if not lower_combined or lower_combined.strip() == "frame could not be analyzed.":
                continue

            vis_kw_score = 0.0
            if q in lower_combined:
                vis_kw_score = 0.9
            else:
                matched_terms = sum(1 for t in terms if t in lower_combined)
                if matched_terms > 0:
                    vis_kw_score = 0.7 * (matched_terms / len(terms))

            if vis_kw_score > 0:
                entry = matches.setdefault(vid, {
                    "keyword": 0.0,
                    "snippet": None,
                    "timestamp": None,
                    "frame_note": None,
                })
                if vis_kw_score > entry["keyword"]:
                    entry["keyword"] = vis_kw_score
                if entry["frame_note"] is None:
                    entry["timestamp"] = meta.get("timestamp")
                    entry["frame_note"] = doc_text or meta.get("scene")
    except Exception as e:
        print("Visual keyword scan error:", repr(e))

    return matches


def search_reels(query: str, limit: int = 10) -> list[dict]:
    pool: dict[str, dict] = {}

    def entry(video_id: str) -> dict:
        return pool.setdefault(video_id, {
            "text": 0.0, "visual": 0.0, "keyword": 0.0,
            "snippet": None, "timestamp": None, "frame_note": None,
        })

    # 1. Fast keyword & metadata search (always instant)
    for vid, kw in _keyword_search(query).items():
        e = entry(vid)
        e["keyword"] = kw["keyword"]
        if kw.get("snippet"):
            e["snippet"] = kw["snippet"]
        if kw.get("frame_note"):
            e["timestamp"] = kw.get("timestamp")
            e["frame_note"] = kw["frame_note"]

    # 2. Local semantic speech search (~70ms)
    for hit in search_text(query, limit * 3):
        e = entry(hit["video_id"])
        if hit["similarity"] > e["text"]:
            e["text"] = hit["similarity"]
            e["snippet"] = e["snippet"] or hit.get("snippet")

    # 3. Visual vector search (bounded by timeout)
    for hit in _search_visual_safe(query, limit * 3):
        e = entry(hit["video_id"])
        if hit["similarity"] > e["visual"]:
            e["visual"] = hit["similarity"]
            e["timestamp"] = hit["timestamp"]
            e["frame_note"] = hit["description"]

    def _total_score(item: dict) -> float:
        return max(
            KEYWORD_WEIGHT * item["keyword"],
            TEXT_WEIGHT * item["text"] + VISUAL_WEIGHT * item["visual"],
        ) + 0.15 * min(item["keyword"], item["text"] + item["visual"])

    ranked = sorted(
        ((vid, data) for vid, data in pool.items() if _total_score(data) > 0),
        key=lambda kv: _total_score(kv[1]),
        reverse=True,
    )[:limit]

    ids = [ObjectId(v) for v, _ in ranked if ObjectId.is_valid(v)]
    docs = {
        str(d["_id"]): d
        for d in reels_collection.find({"_id": {"$in": ids}})
    }

    results = []
    for video_id, e in ranked:
        doc = docs.get(video_id)
        if not doc:
            continue  # vector exists but the reel was deleted from Mongo

        if (e["text"] or e["keyword"]) and (e["visual"] or e["frame_note"]):
            matched_on = "both"
        elif e["visual"] or e["frame_note"]:
            matched_on = "visuals"
        else:
            matched_on = "speech"

        score = min(1.0, _total_score(e))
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
            "score": round(score * 100),
            "matched_on": matched_on,
            "snippet": e["snippet"],
            "timestamp": e["timestamp"],
            "frame_note": e["frame_note"],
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
            "created_at": d["created_at"].isoformat() if d.get("created_at") else None,
        }
        for d in cursor
    ]
