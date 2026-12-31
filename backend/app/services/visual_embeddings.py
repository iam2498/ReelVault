import torch
import torch.nn.functional as F
from PIL import Image
from transformers import AutoModel, AutoProcessor

MODEL_ID = "google/siglip2-base-patch16-224"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

_model = None
_processor = None


def get_siglip2():
    """Load SigLIP 2 model and processor once (singleton), using GPU if available else CPU."""
    global _model, _processor
    if _model is None or _processor is None:
        try:
            _processor = AutoProcessor.from_pretrained(MODEL_ID, local_files_only=True)
            _model = AutoModel.from_pretrained(MODEL_ID, local_files_only=True)
        except Exception:
            _processor = AutoProcessor.from_pretrained(MODEL_ID)
            _model = AutoModel.from_pretrained(MODEL_ID)
        _model = _model.to(DEVICE).eval()
    return _model, _processor


def _extract_tensor(features) -> torch.Tensor:
    if isinstance(features, torch.Tensor):
        return features
    if hasattr(features, "pooler_output") and features.pooler_output is not None:
        return features.pooler_output
    if hasattr(features, "last_hidden_state"):
        return features.last_hidden_state[:, 0]
    raise TypeError(f"Unexpected feature output type: {type(features)}")


def generate_image_embeddings_batch(image_paths: list[str], batch_size: int = 8) -> list[list[float]]:
    """Embed a list of frame image paths in batches using SigLIP 2."""
    if not image_paths:
        return []

    model, processor = get_siglip2()
    all_embeddings: list[list[float]] = []

    for start in range(0, len(image_paths), batch_size):
        batch_paths = image_paths[start : start + batch_size]
        images = []
        for path in batch_paths:
            with Image.open(path) as img:
                images.append(img.convert("RGB"))

        inputs = processor(images=images, return_tensors="pt").to(DEVICE)
        with torch.no_grad():
            feats = _extract_tensor(model.get_image_features(**inputs))
            feats = F.normalize(feats, p=2, dim=-1)

        all_embeddings.extend(feats.cpu().tolist())

    return all_embeddings


def generate_image_embedding(image_path: str) -> list[float]:
    return generate_image_embeddings_batch([image_path], batch_size=1)[0]


def generate_text_embedding(text: str) -> list[float]:
    """Embed a search query string with SigLIP 2."""
    model, processor = get_siglip2()
    inputs = processor(
        text=[text],
        padding="max_length",
        max_length=64,
        truncation=True,
        return_tensors="pt",
    ).to(DEVICE)

    with torch.no_grad():
        feats = _extract_tensor(model.get_text_features(**inputs))
        feats = F.normalize(feats, p=2, dim=-1)

    return feats[0].cpu().tolist()
