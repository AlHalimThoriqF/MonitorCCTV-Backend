from pydantic import BaseModel, Field

class CourseBase(BaseModel):
    course_name: str
    course_code: str
    study_program: str
    sks: int = Field(default=0, ge=0)

class CourseCreate(CourseBase):
    pass

class CourseResponse(CourseBase):
    id: str

    class Config:
        from_attributes = True
