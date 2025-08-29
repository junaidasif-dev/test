from fastapi import APIRouter, HTTPException, Query
from typing import List
import base64
import numpy as np
import cv2
import os
import time

from backend.models.schemas import (
    FaceRecognitionRequest, FaceRecognitionResponse,
    AccessLog, AccessLogResponse, WebcamFrame
)
from backend.data_store import data_store
from backend.utils.face_recognition import face_recognition_system

router = APIRouter(prefix="/recognition", tags=["face-recognition"])


@router.post("/recognize", response_model=FaceRecognitionResponse)
async def recognize_face(request: FaceRecognitionRequest):
    """Recognize a face from base64 image data"""
    try:
        # Decode base64 image
        image_data = base64.b64decode(request.image_data)
        image_array = np.frombuffer(image_data, np.uint8)
        cv_image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if cv_image is None:
            raise HTTPException(status_code=400, detail="Invalid image data")

        # Generate face embedding from the image
        query_embedding = face_recognition_system.process_image_to_embedding(cv_image)

        if query_embedding is None:
            await data_store.log_access({
                "status": "no_face_detected",
                "student_id": None,
                "student_name": None,
                "roll_no": None,
                "confidence": 0.0,
            })
            return FaceRecognitionResponse(recognized=False, message="No face detected in the image")

        # Get all stored embeddings
        stored_embeddings = await data_store.get_all_embeddings()
        if not stored_embeddings:
            await data_store.log_access({
                "status": "no_students_enrolled",
                "student_id": None,
                "student_name": None,
                "roll_no": None,
                "confidence": 0.0,
            })
            return FaceRecognitionResponse(recognized=False, message="No students enrolled in the system")

        # Convert stored embeddings from base64 to numpy arrays
        for d in stored_embeddings:
            d['face_embedding'] = face_recognition_system.base64_to_embedding(d['face_embedding'])

        # Find best match
        threshold = float(os.getenv("FACE_CONFIDENCE_THRESHOLD", 0.6))
        best_match = face_recognition_system.find_best_match(query_embedding, stored_embeddings, threshold)

        if best_match:
            await data_store.log_access({
                "status": "recognized",
                "student_id": best_match['id'],
                "student_name": best_match['name'],
                "roll_no": best_match['roll_no'],
                "confidence": best_match['similarity'],
            })
            return FaceRecognitionResponse(
                recognized=True,
                student_id=best_match['id'],
                name=best_match['name'],
                roll_no=best_match['roll_no'],
                confidence=best_match['similarity'],
                image_url=best_match.get('image_url'),
                message=f"Welcome, {best_match['name']}!",
            )

        await data_store.log_access({
            "status": "unknown",
            "student_id": None,
            "student_name": None,
            "roll_no": None,
            "confidence": 0.0,
        })
        return FaceRecognitionResponse(recognized=False, message="Unknown person detected. Access denied.")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error during face recognition: {str(e)}")


@router.post("/process-frame", response_model=FaceRecognitionResponse)
async def process_webcam_frame(frame: WebcamFrame):
    """Process a webcam frame for real-time recognition"""
    try:
        # Decode base64 frame
        frame_data = base64.b64decode(frame.frame_data)
        frame_array = np.frombuffer(frame_data, np.uint8)
        cv_frame = cv2.imdecode(frame_array, cv2.IMREAD_COLOR)

        if cv_frame is None:
            raise HTTPException(status_code=400, detail="Invalid frame data")

        # Process frame for face detection and recognition
        annotated_frame, face_data = face_recognition_system.process_webcam_frame(cv_frame)

        if not face_data:
            return FaceRecognitionResponse(recognized=False, message="No face detected in frame")

        # Get stored embeddings
        stored_embeddings = await data_store.get_all_embeddings()
        if not stored_embeddings:
            return FaceRecognitionResponse(recognized=False, message="No students enrolled in the system")

        # Convert stored embeddings from base64 to numpy arrays
        for d in stored_embeddings:
            d['face_embedding'] = face_recognition_system.base64_to_embedding(d['face_embedding'])

        # Check each detected face
        threshold = float(os.getenv("FACE_CONFIDENCE_THRESHOLD", 0.6))
        for face in face_data:
            if face['embedding'] is not None:
                best_match = face_recognition_system.find_best_match(face['embedding'], stored_embeddings, threshold)
                if best_match:
                    return FaceRecognitionResponse(
                        recognized=True,
                        student_id=best_match['id'],
                        name=best_match['name'],
                        roll_no=best_match['roll_no'],
                        confidence=best_match['similarity'],
                        image_url=best_match.get('image_url'),
                        message=f"Welcome, {best_match['name']}!",
                    )

        return FaceRecognitionResponse(recognized=False, message="Unknown person detected")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing frame: {str(e)}")


@router.get("/snapshot-recognize", response_model=FaceRecognitionResponse)
async def snapshot_recognize(prefer_sub: bool = Query(default=True, description="Prefer substream (channel 102)"),
                             timeout_sec: int = Query(default=5, ge=1, le=15)):
    """Capture a single frame from the configured RTSP camera and run recognition.

    This uses the same RTSP source as the violence monitor, so both features share the camera.
    """
    # First try to reuse latest frame from violence stream cache
    try:
        from backend.routes.violence import get_latest_frame, _open_rtsp  # type: ignore
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Violence module not available: {e}")

    frame = get_latest_frame(max_age=1.0)
    cap = None
    if frame is None:
        # Fallback: open a short-lived RTSP session
        try:
            cap, _ = _open_rtsp(prefer_sub=prefer_sub)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
        try:
            deadline = time.time() + timeout_sec
            # Warm-up read loop to get a valid frame
            while time.time() < deadline:
                ok, f = cap.read()
                if ok and f is not None and f.size > 0:
                    frame = f
                    break
                time.sleep(0.05)
            if frame is None:
                raise HTTPException(status_code=504, detail="Timeout grabbing frame from RTSP stream")
        finally:
            try:
                if cap is not None:
                    cap.release()
            except Exception:
                pass
    # Proceed with recognition using the same pipeline as /recognize
    try:
        query_embedding = face_recognition_system.process_image_to_embedding(frame)
        if query_embedding is None:
            await data_store.log_access({
                "status": "no_face_detected",
                "student_id": None,
                "student_name": None,
                "roll_no": None,
                "confidence": 0.0,
            })
            return FaceRecognitionResponse(recognized=False, message="No face detected in the frame")

        stored_embeddings = await data_store.get_all_embeddings()
        if not stored_embeddings:
            await data_store.log_access({
                "status": "no_students_enrolled",
                "student_id": None,
                "student_name": None,
                "roll_no": None,
                "confidence": 0.0,
            })
            return FaceRecognitionResponse(recognized=False, message="No students enrolled in the system")

        for d in stored_embeddings:
            d['face_embedding'] = face_recognition_system.base64_to_embedding(d['face_embedding'])

        threshold = float(os.getenv("FACE_CONFIDENCE_THRESHOLD", 0.6))
        best_match = face_recognition_system.find_best_match(query_embedding, stored_embeddings, threshold)

        if best_match:
            await data_store.log_access({
                "status": "recognized",
                "student_id": best_match['id'],
                "student_name": best_match['name'],
                "roll_no": best_match['roll_no'],
                "confidence": best_match['similarity'],
            })
            return FaceRecognitionResponse(
                recognized=True,
                student_id=best_match['id'],
                name=best_match['name'],
                roll_no=best_match['roll_no'],
                confidence=best_match['similarity'],
                image_url=best_match.get('image_url'),
                message=f"Welcome, {best_match['name']}!",
            )

        await data_store.log_access({
            "status": "unknown",
            "student_id": None,
            "student_name": None,
            "roll_no": None,
            "confidence": 0.0,
        })
        return FaceRecognitionResponse(recognized=False, message="Unknown person detected. Access denied.")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error recognizing from RTSP: {str(e)}")
    finally:
        pass


@router.get("/logs", response_model=AccessLogResponse)
async def get_access_logs(limit: int = 100):
    """Get recent access logs"""
    try:
        logs_data = await data_store.get_access_logs(limit)
        logs = []
        for log in logs_data:
            logs.append(AccessLog(
                id=log["id"],
                student_id=log.get("student_id"),
                student_name=log.get("student_name"),
                roll_no=log.get("roll_no"),
                status=log["status"],
                confidence=log.get("confidence"),
                timestamp=log.get("timestamp"),
                image_url=log.get("image_url"),
            ))
        return AccessLogResponse(logs=logs, total_count=len(logs))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching access logs: {str(e)}")


@router.get("/logs/student/{student_id}", response_model=AccessLogResponse)
async def get_student_logs(student_id: str, limit: int = 50):
    """Get access logs for a specific student"""
    try:
        logs_data = await data_store.get_student_logs(student_id, limit)
        logs = []
        for log in logs_data:
            logs.append(AccessLog(
                id=log["id"],
                student_id=log.get("student_id"),
                student_name=log.get("student_name"),
                roll_no=log.get("roll_no"),
                status=log["status"],
                confidence=log.get("confidence"),
                timestamp=log.get("timestamp"),
                image_url=log.get("image_url"),
            ))
        return AccessLogResponse(logs=logs, total_count=len(logs))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching student logs: {str(e)}")


@router.delete("/logs", response_model=dict)
async def clear_logs():
    """Clear all access logs."""
    try:
        deleted = await data_store.clear_access_logs()  # type: ignore[attr-defined]
        return {"deleted": deleted}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error clearing access logs: {str(e)}")
