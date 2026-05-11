from .auth import LoginRequest, LoginResponse, MeResponse
from .common import MessageResponse
from .user import (
    UserResponse, UserListResponse, UserUpdateResponse,
    StudentProfileResponse, StaffAcademicProfileResponse
)
from .academic import (
    CourseResponse, CourseListResponse, EnrollmentResponse, AcademicPeriodResponse
)
from .attendance import (
    AttendanceSessionResponse, LecturerAttendanceResponse
)
from .monitoring import (
    CameraResponse, LecturerMonitoringInfo
)
