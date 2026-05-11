from pydantic import BaseModel

class CameraBase(BaseModel):
    camera_name: str
    location: str
    rtsp_url: str
    coverage_type: str = "indoor"

class CameraCreate(CameraBase):
    pass

class CameraResponse(CameraBase):
    id: str

    class Config:
        from_attributes = True
