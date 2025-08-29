from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from typing import List, Optional
import numpy as np
import cv2

from backend.models.schemas import StudentCreate, StudentUpdate, StudentResponse
from backend.data_store import data_store
from backend.storage_manager import storage_manager
from backend.utils.face_recognition import face_recognition_system

router = APIRouter(prefix="/students", tags=["students"])

@router.post("/", response_model=str)
async def create_student(student: StudentCreate):
    """Create a new student with optional face embedding"""
    try:
        embedding_b64 = None
        if student.face_embedding:
            embedding_array = np.array(student.face_embedding, dtype=np.float32)
            embedding_b64 = face_recognition_system.embedding_to_base64(embedding_array)

        student_data = {
            "name": student.name,
            "roll_no": student.roll_no,
            "face_embedding": embedding_b64,
            "image_url": student.image_url,
        }
        student_id = await data_store.add_student(student_data)
        return student_id
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating student: {str(e)}")

@router.post("/upload-image", response_model=str)
async def create_student_with_image(
    name: str = Form(...),
    roll_no: str = Form(...),
    image: UploadFile = File(...)
):
    """Create a new student by uploading an image and auto-generating face embedding"""
    try:
        image_data = await image.read()
        image_array = np.frombuffer(image_data, np.uint8)
        cv_image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        if cv_image is None:
            raise HTTPException(status_code=400, detail="Invalid image format")

        embedding = face_recognition_system.process_image_to_embedding(cv_image)
        if embedding is None:
            raise HTTPException(status_code=400, detail="No face detected in the image")

        embedding_b64 = face_recognition_system.embedding_to_base64(embedding)
        image_filename = f"{roll_no}_{name.replace(' ', '_')}.jpg"
        image_url = storage_manager.upload_binary_sync(image_data, f"profile_images/{image_filename}")

        student_data = {
            "name": name,
            "roll_no": roll_no,
            "face_embedding": embedding_b64,
            "image_url": image_url,
        }
        student_id = await data_store.add_student(student_data)
        return student_id
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating student with image: {str(e)}")

@router.get("/", response_model=List[StudentResponse])
async def get_all_students():
    """Get all students"""
    try:
        students = await data_store.get_all_students()
        result: List[StudentResponse] = []
        for s in students:
            result.append(
                StudentResponse(
                    id=s["id"],
                    name=s["name"],
                    roll_no=s["roll_no"],
                    image_url=s.get("image_url"),
                    created_at=s.get("created_at"),
                    updated_at=s.get("updated_at"),
                )
            )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching students: {str(e)}")

@router.get("/{student_id}", response_model=StudentResponse)
async def get_student(student_id: str):
    """Get a student by ID"""
    try:
        s = await data_store.get_student(student_id)
        if not s:
            raise HTTPException(status_code=404, detail="Student not found")
        return StudentResponse(
            id=s["id"],
            name=s["name"],
            roll_no=s["roll_no"],
            image_url=s.get("image_url"),
            created_at=s.get("created_at"),
            updated_at=s.get("updated_at"),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching student: {str(e)}")

@router.put("/{student_id}", response_model=bool)
async def update_student(student_id: str, student_update: StudentUpdate):
    """Update a student"""
    try:
        existing = await data_store.get_student(student_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Student not found")

        update_data = {}
        if student_update.name is not None:
            update_data["name"] = student_update.name
        if student_update.roll_no is not None:
            update_data["roll_no"] = student_update.roll_no
        if student_update.image_url is not None:
            update_data["image_url"] = student_update.image_url
        if student_update.face_embedding is not None:
            embedding_array = np.array(student_update.face_embedding, dtype=np.float32)
            update_data["face_embedding"] = face_recognition_system.embedding_to_base64(embedding_array)

        if not update_data:
            raise HTTPException(status_code=400, detail="No data provided for update")

        success = await data_store.update_student(student_id, update_data)
        return success
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating student: {str(e)}")

@router.put("/{student_id}/image", response_model=bool)
async def update_student_with_image(
    student_id: str,
    name: Optional[str] = Form(None),
    roll_no: Optional[str] = Form(None),
    image: UploadFile = File(...)
):
    """Update a student with a new image and auto-generate face embedding"""
    try:
        existing = await data_store.get_student(student_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Student not found")

        # Process the new image
        image_data = await image.read()
        image_array = np.frombuffer(image_data, np.uint8)
        cv_image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        if cv_image is None:
            raise HTTPException(status_code=400, detail="Invalid image format")

        embedding = face_recognition_system.process_image_to_embedding(cv_image)
        if embedding is None:
            raise HTTPException(status_code=400, detail="No face detected in the image")

        embedding_b64 = face_recognition_system.embedding_to_base64(embedding)
        
        # Use provided name/roll_no or keep existing
        final_name = name if name else existing["name"]
        final_roll_no = roll_no if roll_no else existing["roll_no"]
        
        image_filename = f"{final_roll_no}_{final_name.replace(' ', '_')}.jpg"
        image_url = storage_manager.upload_binary_sync(image_data, f"profile_images/{image_filename}")

        update_data = {
            "face_embedding": embedding_b64,
            "image_url": image_url,
        }
        if name:
            update_data["name"] = name
        if roll_no:
            update_data["roll_no"] = roll_no

        success = await data_store.update_student(student_id, update_data)
        return success
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating student with image: {str(e)}")

@router.delete("/{student_id}", response_model=bool)
async def delete_student(student_id: str):
    """Delete a student"""
    try:
        existing = await data_store.get_student(student_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Student not found")
        success = await data_store.delete_student(student_id)
        return success
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting student: {str(e)}")

@router.get("/roll-no/{roll_no}", response_model=StudentResponse)
async def get_student_by_roll_no(roll_no: str):
    """Get a student by roll number"""
    try:
        s = await data_store.get_student_by_roll_no(roll_no)
        if not s:
            raise HTTPException(status_code=404, detail="Student not found")
        return StudentResponse(
            id=s["id"],
            name=s["name"],
            roll_no=s["roll_no"],
            image_url=s.get("image_url"),
            created_at=s.get("created_at"),
            updated_at=s.get("updated_at"),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching student: {str(e)}")
