from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import StreamingResponse
import httpx
import requests
from sqlalchemy.orm import Session
from extensions import get_db
from models.camera import CctvCamera
from models.enums import CAMERA_COVERAGES
from routes.auth_routes import require_auth
from schemas.monitoring import CameraListResponse, CameraDetailResponse
from routes.route_utils import (
    _clean,
    _get_or_404,
    _save,
    _parse_enum,
    _ensure_required
)

router = APIRouter(prefix="/cameras", tags=["cameras-crud"])

@router.get("", response_model=CameraListResponse)
def get_cameras(_: object = Depends(require_auth()), session: Session = Depends(get_db)):
    return {"cameras": session.query(CctvCamera).all()}

@router.get("/{item_id}", response_model=CameraDetailResponse)
def get_camera(item_id: str, _: object = Depends(require_auth()), session: Session = Depends(get_db)):
    item = _get_or_404(session, CctvCamera, item_id, "Camera")
    return {"camera": item}

@router.get("/{item_id}/check")
def check_camera(item_id: str, _: object = Depends(require_auth()), session: Session = Depends(get_db)):
    from core.config import settings
    item = _get_or_404(session, CctvCamera, item_id, "Camera")
    
    try:
        resp = requests.get(
            f"{settings.AI_WORKER_URL}/check-camera",
            params={"rtsp_url": item.rtsp_url},
            headers={"X-API-KEY": settings.INTERNAL_API_KEY},
            timeout=20
        )
        if resp.status_code == 200:
            res = resp.json()
            is_alive = res.get("success", False)
            msg = res.get("message", "Offline")
        else:
            is_alive, msg = False, "AI Worker error"
    except Exception as e:
        is_alive, msg = False, f"Gagal menghubungi AI Worker: {e}"

    return {
        "status": "HIDUP" if is_alive else "MATI", 
        "message": msg
    }

@router.get("/{item_id}/stream")
async def stream_camera(item_id: str, request: Request, detect: bool = False, session: Session = Depends(get_db)):
    from core.config import settings
    item = _get_or_404(session, CctvCamera, item_id, "Camera")
    
    async def proxy_stream():
        headers = {"X-API-KEY": settings.INTERNAL_API_KEY}
        timeout = httpx.Timeout(connect=5.0, read=None, write=5.0, pool=5.0)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream(
                    "GET",
                    f"{settings.AI_WORKER_URL}/stream/{item_id}",
                    params={"rtsp_url": item.rtsp_url, "detect": detect},
                    headers=headers,
                ) as response:
                    if response.status_code != 200:
                        print(f"[ERROR] AI Worker returned {response.status_code} for camera {item_id}")
                        return

                    async for chunk in response.aiter_bytes(chunk_size=1024 * 64):
                        if await request.is_disconnected():
                            break
                        yield chunk
        except httpx.ConnectError:
            print(f"[CRITICAL] AI Worker is NOT RUNNING at {settings.AI_WORKER_URL}")
            return
        except Exception as e:
            print(f"[ERROR] Proxy stream error: {e}")
            return

    return StreamingResponse(
        proxy_stream(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

@router.post("", response_model=CameraDetailResponse)
async def create_camera(request: Request, _: object = Depends(require_auth(["admin"])), session: Session = Depends(get_db)):
    data = await request.json()
    _ensure_required(data, ["location", "camera_name", "rtsp_url"])
    item = CctvCamera(
        location=_clean(data.get("location")),
        camera_name=_clean(data.get("camera_name")),
        rtsp_url=_clean(data.get("rtsp_url")),
        coverage_type=_clean(data.get("coverage_type")) or "indoor",

    )
    session.add(item)
    _save(session, "Nama kamera sudah digunakan.")
    return {"message": "Camera berhasil ditambahkan.", "camera": item}

@router.put("/{item_id}", response_model=CameraDetailResponse)
async def update_camera(item_id: str, request: Request, _: object = Depends(require_auth(["admin"])), session: Session = Depends(get_db)):
    item = _get_or_404(session, CctvCamera, item_id, "Camera")
    data = await request.json()
    if "coverage_type" in data:
        item.coverage_type = _clean(data.get("coverage_type")) or item.coverage_type

    item.location = _clean(data.get("location")) or item.location
    item.camera_name = _clean(data.get("camera_name")) or item.camera_name
    item.rtsp_url = _clean(data.get("rtsp_url")) or item.rtsp_url
    _save(session, "Camera gagal diperbarui karena nama sudah digunakan.")
    return {"message": "Camera berhasil diperbarui.", "camera": item}

@router.delete("/{item_id}")
def delete_camera(item_id: str, _: object = Depends(require_auth(["admin"])), session: Session = Depends(get_db)):
    item = _get_or_404(session, CctvCamera, item_id, "Camera")
    session.delete(item)
    session.commit()
    return {"message": "Camera berhasil dihapus."}
