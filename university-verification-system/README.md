# Campus Vision – University Entry Verification System (On‑Prem)

End‑to‑end local (on‑prem) face recognition & violence event monitoring platform. Backend: FastAPI + PyTorch. Frontend: lightweight React (no external UI framework) with dark / light theme, compact navigation and real‑time stats. All data (SQLite + media) remains on your machine – no cloud / Firebase.

## Core Features

- Face Recognition (snapshot & live frame capture) using MTCNN + InceptionResnetV1 (cosine similarity)
- Violence / Incident Detection via YOLOv8n + Pose scoring (shared RTSP camera pipeline)
- Unified Camera Use: Same RTSP stream serves recognition snapshots & violence detection (frame cache reuse → lower latency)
- Student Management: Create / update students; embeddings auto‑generated on image registration
- Access Logs: Recent recognition attempts with status & confidence values
- Violations: Recent detected incidents with score and optional captured clip
- Theming: High‑contrast Dark (black / grey / blue) and Light modes with persistent preference
- Real‑time WebSocket notifications for new violations
- Log & Violation Clearing Actions (one click)
- Adjustable Confidence Threshold (`FACE_CONFIDENCE_THRESHOLD`) gate before positive recognition

## Tech Stack

### Backend
- FastAPI (ASGI) + Uvicorn
- PyTorch + facenet-pytorch (MTCNN + InceptionResnetV1)
- OpenCV (FFmpeg backend, low‑latency flags)
- Ultralytics YOLOv8 (violence model variant) + MediaPipe Pose filtering

### Frontend
- Vite + React + TypeScript (no heavy UI framework)
- Custom design system (Campus Vision UI v2) with tokenized dark/light theme

### Data / Storage
- SQLite (single file) – `backend/local.db`
- Local filesystem media root (images, violation MP4 clips)

## High‑Level Architecture

```
┌─────────────────┐    ┌─────────────────┐
│                 │    │                 │
│  Admin Client   │◄──►│ FastAPI Backend │
│                 │    │                 │
└─────────────────┘    └─────────────────┘
       │                        │
       │                        │
    ┌────▼────┐              ┌────▼────┐
    │ Webcam  │              │ Local   │
    │ Stream  │              │ SQLite  │
    └─────────┘              └─────────┘
```

## Prerequisites

1. Python 3.10+
2. Webcam (only if you build a UI or use webcam scripts yourself)

## Installation

### 1. Clone the repository
```bash
git clone <repository-url>
cd university-verification-system
```

### 2. Backend Setup (On‑Prem)

#### Activate Virtual Environment
```bash
# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate
```

#### Install Dependencies
```bash
cd backend
pip install -r requirements.txt
```

#### Configure Environment Variables
Copy `.env.example` to `.env` and adjust if needed (defaults work fine on local):
```bash
cp .env.example .env
```

Key vars:
- `MEDIA_ROOT` (default: backend/media)
- `MEDIA_BASE_URL` (default: /media)
- `DATA_BACKEND=sqlite` (default)
- `SQLITE_PATH` (default: backend/local.db)

### 3. Local Data/Storage

- Database is created automatically on first use at `backend/local.db` (or `SQLITE_PATH`). No manual install needed.
- Media files (student images, violation videos) are saved to `backend/media` and served at `/media/...`.

### 4. Load Existing Dataset (Optional)

Use the `/students` endpoints (UI or API) to create students & upload images. Legacy cloud uploaders are removed.

## Running the Application

### Start Backend Server
```bash
cd backend
python -m uvicorn backend.main:app --reload
```
Backend will be available at: http://localhost:8000

### Start Frontend (React UI)
```bash
cd frontend
npm install
npm run dev
```
Frontend will be available at: http://localhost:3000 (proxied to backend for API and WebSocket)

### Test Violence Detection
1. Place your RTSP URL (main stream or substream) into `id.txt` (repo root).
2. Open `/violence/stream?prefer_sub=true` (browser) for MJPEG preview.
3. (Optional) Call `/violence/test-trigger` to synthesize an event and verify clip writing.

## Usage Overview

UI (http://localhost:3000) exposes: Dashboard metrics, Access Logs table, Violations list, Student Admin (create/update), Entry Verification (snapshot recognition), Violence Monitor panel.

Selected API endpoints (full list in OpenAPI at `/docs`):
- POST `/students` (multipart form) – create student & upload face image
- GET `/students` – list
- POST `/recognition/recognize` – base64 image recognition
- GET `/recognition/snapshot-recognize` – grab RTSP frame & recognize
- GET `/recognition/logs` – recent access logs
- DELETE `/recognition/logs` – clear logs
- GET `/admin/violations` – list violations (if implemented under admin namespace)
- DELETE `/admin/violations` – clear violations
- GET `/violence/stream` – MJPEG stream

## API Documentation

Once the backend is running, visit:
- **Interactive API Docs**: http://localhost:8000/docs
- **Alternative Docs**: http://localhost:8000/redoc

## Database Structure (Key Tables)

### Students Table (SQLite)
```json
{
  "id": "auto-generated",
  "name": "Student Name",
  "roll_no": "ROLL123",
  "face_embedding": "base64-encoded-embedding",
   "image_url": "http://localhost:8000/media/profile_images/<file>.jpg",
  "created_at": "timestamp",
  "updated_at": "timestamp"
}
```

### Access Logs Table (SQLite)
```json
{
  "id": "auto-generated",
  "student_id": "optional-if-recognized",
  "student_name": "optional-if-recognized",
  "roll_no": "optional-if-recognized",
  "status": "recognized|unknown|no_face_detected",
  "confidence": 0.85,
  "timestamp": "timestamp",
  "image_url": "optional"
}
```

## Configuration & Important Environment Variables

### Face Recognition Settings
- **Confidence Threshold**: Minimum similarity score for recognition (default: 0.6)
- **Image Size**: Face image size for processing (default: 160x160)
- **Device**: CPU/GPU selection (automatic detection)

### Camera / RTSP Settings
- Place RTSP URL into `id.txt` (first line) – violence monitor & snapshot recognition share it.
- Default transport = TCP (`RTSP_TRANSPORT=tcp`).
- For lower latency add: `OPENCV_FFMPEG_CAPTURE_OPTIONS=rtsp_transport;tcp|fflags;nobuffer|flags;low_delay|stimeout;3000000` (example)
- `prefer_sub=true` query parameter uses substream (e.g., channel 102) if available.

## Deployment Notes

Deploy the FastAPI app as usual (systemd, Docker, reverse proxy). Update CORS in `main.py` and configure `.env` paths as needed.

## Security Considerations / TODO

1. **API Authentication**: Add authentication to backend APIs
2. **HTTPS**: Use HTTPS in production
3. **Environment Variables**: Never commit sensitive data to version control
4. **CORS**: Configure appropriate CORS origins

## Troubleshooting

### Common Issues

1. **Face not detected**:
   - Ensure good lighting
   - Face should be clearly visible
   - Try different angles

2. **Low recognition accuracy**:
   - Check image quality during enrollment
   - Adjust confidence threshold
   - Ensure consistent lighting conditions

3. **Database issues**:
   - Ensure the process can write to `backend/local.db`
   - Check file permissions and disk space

4. RTSP laggy / delayed:
   - Append `?prefer_sub=true` to use lower resolution substream
   - Ensure low‑latency FFmpeg flags & `RTSP_TRANSPORT=tcp`
   - Avoid reopening the stream for each snapshot (already implemented frame reuse)

### Performance Optimization

- GPU (if CUDA) auto‑detected by PyTorch
- Frame Skipping: internal `det_interval`, `pose_interval` reduce heavy model passes
- Reduce YOLO imgsz (`VD_YOLO_IMGSZ=480`) for faster inference
- Limit processed persons (`VD_MAX_PEOPLE`)
- Lower output clip FPS (`VD_OUT_FPS`)
- Snapshot recognition pulls from latest cached frame when possible (no RTSP reopen)

## Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature-name`
3. Commit changes: `git commit -am 'Add feature'`
4. Push to branch: `git push origin feature-name`
5. Create Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions:
- Create an issue on GitHub
- Check the troubleshooting section
- Review API documentation

## Roadmap (Proposed)

- [ ] Multi‑camera / multi‑stream support
- [ ] Attendance / presence analytics
- [ ] Exportable CSV reports
- [ ] Role‑based API auth layer
- [ ] Chart widgets (when real analytics added)
- [ ] Backup & restore (DB + media)
- [ ] Edge model quantization for lower power devices
