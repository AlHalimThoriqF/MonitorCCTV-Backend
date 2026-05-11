from fastapi import APIRouter, Depends, HTTPException, Request, status, WebSocket, WebSocketDisconnect
import json
import os
import cv2
import httpx
import random
import string
from datetime import datetime
from core.config import settings
from sqlalchemy.orm import Session, joinedload
from extensions import get_db, SessionLocal
from models.enums import UserRole
from models.user import User
from controllers.auth_controller import login_action, me_action
from services.auth_service import (
    decode_jwt,
    ensure_default_admin,
)
from schemas.auth import LoginRequest, LoginResponse, MeResponse
from schemas.common import MessageResponse

router = APIRouter(prefix="/auth", tags=["auth"])


def require_auth(roles=None, check_verification=True):
    allowed_roles = set(roles or [])

    def dependency(request: Request):
        auth_header = request.headers.get("Authorization", "")
        token = None

        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1].strip()
        else:
            token = request.query_params.get("access_token")

        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token Bearer diperlukan.",
            )

        try:
            payload = decode_jwt(token)
        except ValueError as error:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail=str(error)
            ) from error

        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Token tidak valid."
            )
        db = SessionLocal()
        try:

            user = (
                db.query(User)
                .options(
                    joinedload(User.staff_academic_profile),
                    joinedload(User.student_profile),
                    joinedload(User.user_contact)
                )
                .filter(User.username == user_id)
                .first()
            )

            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User token tidak ditemukan.",
                )

            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED, detail="Akun tidak aktif."
                )

            # Check token version
            token_version = payload.get("version")
            if token_version is not None and token_version != user.token_version:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesi telah berakhir. Silakan login kembali."
                )

            if check_verification and (not user.role or user.role.value != "admin"):
                if not user.is_face_verified:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN, detail="Membutuhkan verifikasi wajah."
                    )

            if allowed_roles:
                if not user.role or user.role.value not in allowed_roles:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN, detail="Akses ditolak."
                    )

            # Expunge agar user bisa dipakai setelah session close
            db.expunge(user)
            return user
        finally:
            db.close()

    return dependency


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest, session: Session = Depends(get_db)):
    return login_action(payload.model_dump(), session)


@router.get("/me", response_model=MeResponse)
def me(current_user: User = Depends(require_auth(check_verification=False))):
    return me_action(current_user)


@router.put("/password", response_model=MessageResponse)
async def change_password(
    request: Request,
    current_user: User = Depends(require_auth()),
    session: Session = Depends(get_db),
):
    data = await request.json()
    old_password = data.get("old_password")
    new_password = data.get("new_password")

    if not old_password or not new_password:
        raise HTTPException(status_code=400, detail="Password lama dan baru wajib diisi.")

    if len(new_password) < 8:
        raise HTTPException(status_code=400, detail="Password baru minimal 8 karakter.")

    if not current_user.check_password(old_password):
        raise HTTPException(status_code=400, detail="Password lama salah.")

    # Re-attach user to current session because it was expunged in require_auth
    session.add(current_user)
    current_user.set_password(new_password)
    current_user.token_version += 1
    session.commit()

    return {"message": "Password berhasil diperbarui."}

from models.face_embedding import FaceEmbedding

@router.websocket("/ws/setup/face")
async def setup_face_websocket(websocket: WebSocket):
    await websocket.accept()
    from extensions import SessionLocal
    db = SessionLocal()
    try:
        token = websocket.query_params.get("token")
        if not token:
            await websocket.send_json({"error": "Token tidak ditemukan"})
            await websocket.close()
            return

        payload = decode_jwt(token)
        user_id = payload.get("sub")
        user = db.get(User, user_id)
        if not user:
            await websocket.send_json({"error": "User tidak ditemukan"})
            await websocket.close()
            return

        stages = ["center", "smile"]
        stage_labels = {
            "center": "Posisikan wajah di tengah",
            "smile": "Silakan tersenyum lebar",
            "left": "Silakan tengok ke kiri",
            "right": "Silakan tengok ke kanan"
        }
        
        current_stage_idx = 0
        captured_embeddings = []
        consecutive_passes = 0
        REQUIRED_STABILITY = 3 # Jumlah frame berurutan yang harus lolos tantangan (agar tidak blur)
        
        await websocket.send_json({
            "message": stage_labels[stages[0]],
            "challenge": stages[0],
            "stage": 0
        })

        timeout = httpx.Timeout(connect=5.0, read=20.0, write=10.0, pool=5.0)
        async with httpx.AsyncClient(timeout=timeout) as ai_client:
            while current_stage_idx < len(stages):
                try:
                    data = await websocket.receive_text()
                    frame_data = json.loads(data).get("frame")
                    if not frame_data:
                        continue

                    current_challenge = stages[current_stage_idx]
                    
                    try:
                        resp = await ai_client.post(
                            f"{settings.AI_WORKER_URL}/analyze-liveness",
                            json={"frame": frame_data, "challenge": current_challenge},
                            headers={"X-API-KEY": settings.INTERNAL_API_KEY},
                        )
                        if resp.status_code == 200:
                            ai_res = resp.json()
                            is_passed = ai_res.get("success", False)
                            msg = ai_res.get("message", "")
                            embedding = ai_res.get("embedding")
                            quality = ai_res.get("quality", 0.0)
                        elif resp.status_code == 503:
                            is_passed, msg, embedding, quality = False, "AI sedang menyiapkan model. Tunggu sebentar...", None, 0.0
                        else:
                            is_passed, msg, embedding, quality = False, f"AI Worker error ({resp.status_code})", None, 0.0
                    except httpx.TimeoutException as e:
                        print(f"[AUTH] AI Worker request timed out: {e}")
                        is_passed, msg, embedding, quality = False, "AI Worker lambat merespons. Coba tahan posisi sebentar.", None, 0.0
                    except httpx.ConnectError as e:
                        print(f"[AUTH] AI Worker connection failed: {e}")
                        is_passed, msg, embedding, quality = False, "AI Worker belum aktif. Jalankan service AI terlebih dahulu.", None, 0.0
                    except Exception as e:
                        print(f"[AUTH] AI Worker request failed: {e}")
                        is_passed, msg, embedding, quality = False, "Gagal menghubungi AI Worker", None, 0.0
                
                    if is_passed:
                        consecutive_passes += 1
                        
                        # Jika belum cukup stabil, minta user menahan posisi
                        if consecutive_passes < REQUIRED_STABILITY:
                            await websocket.send_json({
                                "success": False,
                                "message": f"Tahan posisi... ({consecutive_passes}/{REQUIRED_STABILITY})",
                                "challenge": current_challenge,
                                "stage": current_stage_idx
                            })
                            continue
                        
                        # Reset counter untuk stage berikutnya
                        consecutive_passes = 0
                        
                        # Save the frame image for this stage
                        captured_embeddings.append({
                            "vector": embedding,
                            "path": None,
                            "quality": quality
                        })

                        current_stage_idx += 1
                        
                        if current_stage_idx < len(stages):
                            await websocket.send_json({
                                "success": True,
                                "message": f"Tahap {current_stage_idx} selesai! {stage_labels[stages[current_stage_idx]]}",
                                "challenge": stages[current_stage_idx],
                                "stage": current_stage_idx
                            })
                    else:
                        consecutive_passes = 0
                        await websocket.send_json({
                            "success": False,
                            "message": msg,
                            "challenge": current_challenge,
                            "stage": current_stage_idx
                        })
                except Exception as e:
                    print(f"[AUTH] WebSocket loop error: {e}")
                    break

        # Finalize
        if current_stage_idx >= len(stages):
            for cap in captured_embeddings:
                face_emb = FaceEmbedding(
                    user_id=user.username,
                    embedding_vector=cap["vector"],
                    model_name=settings.FACE_MODEL_NAME,
                    model_version=settings.FACE_MODEL_VERSION,
                    confidence_threshold=settings.FACE_DETECTION_THRESHOLD,
                    quality_score=cap.get("quality")
                )
                db.add(face_emb)
            
            user.is_face_verified = True
            db.commit()
            
            await websocket.send_json({
                "success": True,
                "final": True,
                "message": "Seluruh tahap verifikasi selesai!"
            })
        
        db.close()

    except WebSocketDisconnect:
        pass
    except Exception as e:
        if 'db' in locals():
            db.close()
        await websocket.send_json({"error": str(e)})
        await websocket.close()


