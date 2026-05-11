from datetime import datetime
from pydantic import BaseModel

class FaceEmbeddingBase(BaseModel):
    user_id: str
    embedding_vector: list[float]
    model_name: str
    model_version: str
    confidence_threshold: float
    source_type: str = "original"
    quality_score: float | None = None
    captured_at: datetime | None = None

class FaceEmbeddingResponse(FaceEmbeddingBase):
    id: str

    class Config:
        from_attributes = True

class FaceEmbeddingListResponse(BaseModel):
    face_embeddings: list[FaceEmbeddingResponse]

class FaceEmbeddingDetailResponse(BaseModel):
    message: str | None = None
    face_embedding: FaceEmbeddingResponse

class FaceUploadResponse(BaseModel):
    message: str
    face_embeddings: list[FaceEmbeddingResponse]
    augmentation_enabled: bool | None = None
