from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn
import os
from dotenv import load_dotenv

from backend.routes.students import router as students_router
from backend.routes.recognition import router as recognition_router
from backend.routes.violence import router as violence_router
from backend.routes.admin import router as admin_router
from backend.models.schemas import SystemStats
from backend.data_store import data_store
from backend.storage_manager import storage_manager, LocalStorageBackend
from backend.notifications import hub

# Load environment variables
load_dotenv()

# Create FastAPI app
app = FastAPI(
    title="University Entry Verification System",
    description="Face recognition system for university entry verification using MTCNN and InceptionResnetV1",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(students_router)
app.include_router(recognition_router)
app.include_router(violence_router)
app.include_router(admin_router)

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "University Entry Verification System API",
        "version": "1.0.0",
        "docs": "/docs"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}

@app.get("/stats", response_model=SystemStats)
async def get_system_stats():
    """Get system statistics"""
    try:
        # Get all students
        students = await data_store.get_all_students()
        total_students = len(students)

        # Get recent access logs
        logs = await data_store.get_access_logs(1000)  # Get more logs for stats
        total_access_attempts = len(logs)

        # Calculate recognition statistics
        successful_recognitions = len([log for log in logs if log.get("status") == "recognized"])
        failed_attempts = total_access_attempts - successful_recognitions
        recognition_rate = (successful_recognitions / total_access_attempts * 100) if total_access_attempts > 0 else 0

        return SystemStats(
            total_students=total_students,
            total_access_attempts=total_access_attempts,
            successful_recognitions=successful_recognitions,
            failed_attempts=failed_attempts,
            recognition_rate=round(recognition_rate, 2)
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching system stats: {str(e)}")

if __name__ == "__main__":
    # Run the application
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=True
    )

# Mount local media if using LocalStorage
try:
    if isinstance(storage_manager, LocalStorageBackend):
        media_root = storage_manager.root_dir  # type: ignore[attr-defined]
        if os.path.isdir(media_root):
            app.mount("/media", StaticFiles(directory=media_root), name="media")
except Exception:
    pass

# Mount static files for the frontend
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# API-only root (do not serve UI by default)
@app.get("/")
async def api_root():
    """Root API endpoint"""
    return {
        "message": "University Entry Verification System API",
        "version": "1.0.0",
        "docs": "/docs"
    }

@app.get("/ui")
async def serve_ui():
    """Serve the optional static UI when explicitly requested"""
    from fastapi.responses import FileResponse
    base = os.path.join(os.path.dirname(__file__), "static")
    enhanced_path = os.path.join(base, "enhanced.html")
    if os.path.exists(enhanced_path):
        return FileResponse(enhanced_path)
    index_path = os.path.join(base, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "UI not found. API available at /docs"}


@app.websocket("/ws/notifications")
async def ws_notifications(ws: WebSocket):
    await hub.connect(ws)
    try:
        while True:
            # Keep the connection alive; we don't expect messages from client
            await ws.receive_text()
    except Exception:
        pass
    finally:
        await hub.disconnect(ws)
