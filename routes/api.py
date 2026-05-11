from fastapi import APIRouter

from routes.auth_routes import router as auth_router
from routes.user_routes import router as user_router
from routes.student_routes import router as student_router
from routes.staff_academic_routes import router as staff_academic_router
from routes.academic_routes import router as academic_router
from routes.attendance_session_routes import router as attendance_session_router
from routes.cctv_routes import router as cctv_router
from routes.face_recognition_routes import router as face_recognition_router
from routes.attendance_routes import router as attendance_router
from routes.realtime_routes import router as realtime_router
from routes.monitoring_routes import router as monitoring_router
from routes.system_routes import router as system_router

api_router = APIRouter(prefix="/api")

# Auth & Users
api_router.include_router(auth_router)
api_router.include_router(user_router)

# Profiles
api_router.include_router(student_router)
api_router.include_router(staff_academic_router)

# Academic
api_router.include_router(academic_router)
api_router.include_router(attendance_session_router)

# CCTV & Face Recognition
api_router.include_router(cctv_router)
api_router.include_router(face_recognition_router)

# Attendance, Realtime & Monitoring
api_router.include_router(attendance_router)
api_router.include_router(realtime_router)
api_router.include_router(monitoring_router)

# System & Health
api_router.include_router(system_router)
