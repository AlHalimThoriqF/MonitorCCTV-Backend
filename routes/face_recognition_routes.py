import os
import cv2
import numpy as np
from datetime import datetime
from fastapi import APIRouter, Depends, Request, File, UploadFile, Form
from sqlalchemy.orm import Session
from extensions import get_db
from models import FaceEmbedding, User
from routes.auth_routes import require_auth
from routes.route_utils import (
    _clean,
    _get_or_404,
    _parse_datetime,
    _bool
)
from schemas.face import (
    FaceEmbeddingListResponse, FaceEmbeddingDetailResponse, 
    FaceUploadResponse
)

import requests
import base64
router = APIRouter(tags=["face-recognition"])

from core.config import settings
MAX_FACE_REFERENCES_PER_USER = 5
DEFAULT_MODEL_NAME = settings.FACE_MODEL_NAME
DEFAULT_MODEL_VERSION = settings.FACE_MODEL_VERSION
DEFAULT_CONFIDENCE_THRESHOLD = settings.FACE_DETECTION_THRESHOLD


def _normalize_form_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def _apply_light_augmentations(image):
    height, width = image.shape[:2]
    center = (width // 2, height // 2)

    variants = [("grayscale", cv2.cvtColor(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR))]

    for label, angle in (("rotate_left", -8), ("rotate_right", 8)):
        matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(
            image,
            matrix,
            (width, height),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )
        variants.append((label, rotated))

    shift_matrix = np.float32([[1, 0, 6], [0, 1, 4]])
    shifted = cv2.warpAffine(
        image,
        shift_matrix,
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    variants.append(("shift", shifted))
    return variants


def _extract_best_face_embedding(image):
    try:
        # Encode image to Base64
        _, buffer = cv2.imencode('.jpg', image)
        frame_b64 = base64.b64encode(buffer).decode('utf-8')
        
        resp = requests.post(
            f"{settings.AI_WORKER_URL}/extract-embeddings",
            json={"frame": frame_b64},
            headers={"X-API-KEY": settings.INTERNAL_API_KEY},
            timeout=10
        )
        if resp.status_code == 200:
            res = resp.json()
            if not res.get("success") or not res.get("faces"):
                return None
            
            # Find face with best confidence
            best_face = max(res["faces"], key=lambda f: f["confidence"])
            return best_face["embedding"], best_face["confidence"]
        return None
    except Exception as e:
        print(f"[ERROR] _extract_best_face_embedding: {e}")
        return None


def _build_embedding_records(image, allow_augmentation):
    base_result = _extract_best_face_embedding(image)
    if base_result is None:
        return []

    embedding, quality_score = base_result
    records = [
        {
            "embedding_vector": embedding,
            "source_type": "original",
            "quality_score": quality_score,
        }
    ]

    if not allow_augmentation:
        return records

    for label, augmented_image in _apply_light_augmentations(image):
        augmented_result = _extract_best_face_embedding(augmented_image)
        if augmented_result is None:
            continue
        augmented_embedding, augmented_quality = augmented_result
        records.append(
            {
                "embedding_vector": augmented_embedding,
                "source_type": f"augmented_{label}",
                "quality_score": augmented_quality,
            }
        )

    return records

# --- Face Embedding Routes ---
@router.get("/face-embeddings", response_model=FaceEmbeddingListResponse)
def get_face_embeddings(
    user_id: str = None,
    _: object = Depends(require_auth()),
    session: Session = Depends(get_db),
):
    query = session.query(FaceEmbedding)
    if user_id:
        query = query.filter(FaceEmbedding.user_id == user_id)
    return {"face_embeddings": query.all()}

@router.post("/face-embeddings")
async def create_face_embedding(request: Request, _: object = Depends(require_auth()), session: Session = Depends(get_db)):
    data = await request.json()
    item = FaceEmbedding(
        user_id=_clean(data.get("user_id")),
        embedding_vector=data.get("embedding_vector"),
        model_name=_clean(data.get("model_name")),
        model_version=_clean(data.get("model_version")),
        confidence_threshold=data.get("confidence_threshold"),
        source_type=_clean(data.get("source_type")) or "original",
        quality_score=data.get("quality_score"),
        captured_at=_parse_datetime(data.get("captured_at"), "captured_at") or datetime.utcnow(),
    )
    session.add(item)
    session.commit()
    return {"message": "Face embedding berhasil ditambahkan.", "face_embedding": item}

@router.put("/face-embeddings/{item_id}")
async def update_face_embedding(item_id: str, request: Request, _: object = Depends(require_auth()), session: Session = Depends(get_db)):
    item = _get_or_404(session, FaceEmbedding, item_id, "Face embedding")
    data = await request.json()
    item.user_id = _clean(data.get("user_id")) or item.user_id
    if "embedding_vector" in data:
        item.embedding_vector = data.get("embedding_vector")
    item.model_name = _clean(data.get("model_name")) or item.model_name
    item.model_version = _clean(data.get("model_version")) or item.model_version
    if "confidence_threshold" in data:
        item.confidence_threshold = data.get("confidence_threshold")
    if "source_type" in data:
        item.source_type = _clean(data.get("source_type")) or item.source_type
    if "quality_score" in data:
        item.quality_score = data.get("quality_score")
    if "captured_at" in data:
        item.captured_at = _parse_datetime(data.get("captured_at"), "captured_at")
    session.commit()
    return {"message": "Face embedding berhasil diperbarui.", "face_embedding": item}

@router.delete("/face-embeddings/{item_id}")
def delete_face_embedding(item_id: str, _: object = Depends(require_auth()), session: Session = Depends(get_db)):
    item = _get_or_404(session, FaceEmbedding, item_id, "Face embedding")
    user_id = item.user_id
    session.delete(item)
    session.flush()

    # If no more embeddings, set is_face_verified to False
    remaining = session.query(FaceEmbedding).filter(FaceEmbedding.user_id == user_id).count()
    if remaining == 0:
        from models import User
        user = session.query(User).filter(User.username == user_id).first()
        if user:
            user.is_face_verified = False
            
    session.commit()
    return {"message": "Face embedding berhasil dihapus."}

@router.post("/face-embeddings/upload")
async def upload_face_embedding(
    user_id: str = Form(...),
    enable_augmentation: str = Form("false"),
    file: UploadFile = File(...),
    _: object = Depends(require_auth()),
    session: Session = Depends(get_db)
):
    # 1. Read the uploaded file into memory
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        return {"message": "Gagal membaca file gambar.", "error": True}, 400

    # 3. Validate user and active reference limit
    user = session.query(User).filter(User.username == user_id).first()
    if not user:
        return {"message": "User tidak ditemukan.", "error": True}, 404

    active_reference_count = (
        session.query(FaceEmbedding)
        .filter(
            FaceEmbedding.user_id == user_id,
            FaceEmbedding.source_type == "original",
        )
        .count()
    )
    if active_reference_count >= MAX_FACE_REFERENCES_PER_USER:
        return {
            "message": f"Maksimal {MAX_FACE_REFERENCES_PER_USER} foto referensi aktif per user.",
            "error": True,
        }, 400

    # 3. Detect face and get embedding(s)
    allow_augmentation = _normalize_form_bool(enable_augmentation, default=False)
    embedding_records = _build_embedding_records(img, allow_augmentation)

    if not embedding_records:
        return {"message": "Tidak ada wajah terdeteksi dalam foto.", "error": True}, 400

    created_embeddings = []
    for index, record in enumerate(embedding_records):
        item = FaceEmbedding(
            user_id=user_id,
            embedding_vector=record["embedding_vector"],
            model_name=DEFAULT_MODEL_NAME,
            model_version=DEFAULT_MODEL_VERSION,
            confidence_threshold=DEFAULT_CONFIDENCE_THRESHOLD,
            source_type=record["source_type"],
            quality_score=record["quality_score"],
            captured_at=datetime.utcnow(),
        )
        session.add(item)
        created_embeddings.append(item)

    # 5. Update user verification status
    user.is_face_verified = True
    session.commit()

    return {
        "message": "Face embedding berhasil diunggah dan diekstrak.",
        "face_embeddings": created_embeddings,
        "augmentation_enabled": allow_augmentation,
    }
