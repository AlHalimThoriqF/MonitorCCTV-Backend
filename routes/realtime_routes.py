from datetime import datetime
from queue import Empty

from fastapi import APIRouter, Depends, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from extensions import get_db
from routes.auth_routes import require_auth
from services.realtime_service import event_broker, sse_message

router = APIRouter(prefix="/realtime", tags=["realtime"])


def _stream(channel):
    subscriber = event_broker.subscribe(channel)

    def generate():
        yield sse_message("connected", {"channel": channel})
        try:
            while True:
                try:
                    event = subscriber.get(timeout=15)
                    yield sse_message(channel, event)
                except Empty:
                    yield ": keep-alive\n\n"
        finally:
            event_broker.unsubscribe(channel, subscriber)

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.get("/face-recognition/stream")
def face_recognition_stream(_: object = Depends(require_auth())):
    return _stream("face_recognition")


@router.get("/live-monitoring/stream")
def live_monitoring_stream(_: object = Depends(require_auth())):
    return _stream("live_monitoring")


@router.get("/lecturer-attendance/stream")
def lecturer_attendance_stream(_: object = Depends(require_auth())):
    """Stream SSE realtime untuk deteksi kehadiran dosen via CCTV."""
    return _stream("lecturer_attendance")


@router.post("/face-recognition")
async def publish_face_recognition(
    request: Request,
    _: object = Depends(require_auth()),
):
    data = await request.json()
    payload = {
        "user_id": data.get("user_id"),
        "camera_id": data.get("camera_id"),
        "match_status": data.get("match_status", "processing"),
        "confidence_score": data.get("confidence_score"),
        "detected_at": datetime.utcnow().isoformat(),
        "snapshot_path": data.get("snapshot_path"),
    }
    event_broker.publish("face_recognition", payload)
    return {"message": "Event face recognition dipublikasikan.", "event": payload}


@router.post("/live-monitoring")
async def publish_live_monitoring(
    request: Request,
    _: object = Depends(require_auth()),
):
    data = await request.json()
    payload = {
        "camera_id": data.get("camera_id"),
        "camera_code": data.get("camera_code"),
        "status": data.get("status", "online"),
        "message": data.get("message", "Live monitoring update"),
        "observed_at": datetime.utcnow().isoformat(),
        "metrics": data.get("metrics", {}),
    }
    event_broker.publish("live_monitoring", payload)
    return {"message": "Event live monitoring dipublikasikan.", "event": payload}
