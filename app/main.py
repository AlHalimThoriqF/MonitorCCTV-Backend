import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from models.academic_period import AcademicPeriod
from routes.api import api_router


# Force reload
def create_app() -> FastAPI:
    application = FastAPI(title="MonitorCCTV API")

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"message": exc.detail},
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={"message": str(exc)},
        )

    # Ensure absolute paths for Windows stability
    import os
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    faces_dir = os.path.normpath(os.path.join(base_dir, "faces"))
    uploads_dir = os.path.normpath(os.path.join(base_dir, "uploads"))
    
    print(f"[DEBUG] Base Directory: {base_dir}")
    print(f"[DEBUG] Faces Directory: {faces_dir} (Exists: {os.path.exists(faces_dir)})")
    
    os.makedirs(faces_dir, exist_ok=True)
    os.makedirs(os.path.join(uploads_dir, "profiles"), exist_ok=True)
    os.makedirs(os.path.join(uploads_dir, "snapshots"), exist_ok=True)

    # Mount static files BEFORE router for priority
    application.mount("/api/faces", StaticFiles(directory=faces_dir), name="faces")
    application.mount("/api/uploads", StaticFiles(directory=uploads_dir), name="uploads")

    application.include_router(api_router)

    @application.get("/api/debug-file/{filename}")
    async def debug_file(filename: str):
        file_path = os.path.join(faces_dir, filename)
        if os.path.exists(file_path):
            return FileResponse(file_path)
        return JSONResponse({"error": "File not found", "path": file_path}, status_code=404)

    # Auto-resume monitoring sesi yang sedang aktif saat startup
    @application.on_event("startup")
    async def on_startup():
        print(f"[STARTUP] Application starting...")
        try:
            from extensions import get_db_context
            from services.attendance_session_service import generate_attendance_sessions
            from app.scheduler import start_scheduler
            with get_db_context() as db:
                generate_attendance_sessions(db)
            # AI logic moved to external AI Worker
            start_scheduler()
        except Exception as e:
            print(f"[Startup] Warning: {e}")

    return application


app = create_app()


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
