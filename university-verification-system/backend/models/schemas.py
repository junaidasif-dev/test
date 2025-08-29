from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class StudentCreate(BaseModel):
    name: str = Field(..., description="Student's full name")
    roll_no: str = Field(..., description="Student's roll number")
    face_embedding: Optional[List[float]] = Field(None, description="Face embedding as list of floats")
    image_url: Optional[str] = Field(None, description="URL of student's profile image")

class StudentUpdate(BaseModel):
    name: Optional[str] = None
    roll_no: Optional[str] = None
    face_embedding: Optional[List[float]] = None
    image_url: Optional[str] = None

class StudentResponse(BaseModel):
    id: str
    name: str
    roll_no: str
    image_url: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

class FaceRecognitionRequest(BaseModel):
    image_data: str = Field(..., description="Base64 encoded image data")

class FaceRecognitionResponse(BaseModel):
    recognized: bool
    student_id: Optional[str] = None
    name: Optional[str] = None
    roll_no: Optional[str] = None
    confidence: Optional[float] = None
    image_url: Optional[str] = None
    message: str

class AccessLog(BaseModel):
    id: Optional[str] = None
    student_id: Optional[str] = None
    student_name: Optional[str] = None
    roll_no: Optional[str] = None
    status: str = Field(..., description="'recognized' or 'unknown'")
    confidence: Optional[float] = None
    timestamp: Optional[datetime] = None
    image_url: Optional[str] = None

class AccessLogResponse(BaseModel):
    logs: List[AccessLog]
    total_count: int

class WebcamFrame(BaseModel):
    frame_data: str = Field(..., description="Base64 encoded frame data")

class SystemStats(BaseModel):
    total_students: int
    total_access_attempts: int
    successful_recognitions: int
    failed_attempts: int
    recognition_rate: float


class Violation(BaseModel):
    id: Optional[str] = None
    score: float
    video_url: Optional[str] = None
    created_at: Optional[datetime] = None
    note: Optional[str] = None

class Notification(BaseModel):
    id: Optional[str] = None
    type: str
    message: str
    video_url: Optional[str] = None
    score: Optional[float] = None
    created_at: Optional[datetime] = None
