from fastapi import APIRouter, Depends
import requests as _requests
from routes.auth_routes import require_auth
from core.config import settings

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/ai-health")
def get_ai_worker_health(_: object = Depends(require_auth())):
    """
    Proxy endpoint untuk memeriksa status AI Worker dari frontend.
    Frontend tidak perlu tahu URL atau API key AI Worker secara langsung.
    """
    try:
        resp = _requests.get(
            f"{settings.AI_WORKER_URL}/health",
            timeout=5
        )
        if resp.status_code == 200:
            return resp.json()
        return {"status": "error", "engine": None}
    except Exception:
        return {"status": "offline", "engine": None}
