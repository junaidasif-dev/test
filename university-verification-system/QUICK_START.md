# Quick Start – Campus Vision (On‑Prem)

Follow these steps to get your system running quickly.

## 🚀 Quick Setup (≈5 minutes)

### 1. Activate Virtual Environment
```bash
cd d:\FYP\project\university-verification-system
.venv\Scripts\activate
```

### 2. Install Backend Dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 3. Environment Variables (Optional)
Copy `.env.example` → `.env` inside `backend/` (defaults OK):
Key vars: `MEDIA_ROOT`, `MEDIA_BASE_URL`, `SQLITE_PATH`, `FACE_CONFIDENCE_THRESHOLD`, RTSP flags.

### 4. Test Backend
```bash
# From backend directory
python -m uvicorn backend.main:app --reload
```
You should see: `Server running on http://localhost:8000`

Test it: Open http://localhost:8000/health

### 5. Test Violence Detection
1. Put RTSP URL (first line) in `id.txt` (repo root)
2. Visit `/violence/stream?prefer_sub=true` for MJPEG preview
3. Call `/violence/test-trigger` to create a sample violation clip

## 🎯 First Things to Try

- Add a student via API: POST /students/upload-image
- Recognize an image via API: POST /recognition/recognize

### 6. Load Existing Dataset
Use `/students` endpoints (UI or API) to add students. Embeddings generated automatically.

## 📋 Quick Verification Checklist

- [ ] Virtual environment activated
- [ ] Backend dependencies installed
- [ ] `.env` file created (optional)
- [ ] Backend server running (port 8000)
- [ ] RTSP URL in id.txt (optional, for violence stream)
- [ ] At least one student added to the system

## 🔧 Common Issues & Quick Fixes

### Backend Won't Start
```bash
# Check if Python packages are installed
pip list | findstr fastapi

# Reinstall if needed
pip install -r requirements.txt
```

### Database Issues
- Ensure the process can write to `backend/local.db`
- Check file permissions

### Camera / RTSP Not Working
- Ensure RTSP URL correct in `id.txt`
- Try `prefer_sub=true` param
- Confirm `RTSP_TRANSPORT=tcp`

### Violence Stream Lag
- Use substream (`?prefer_sub=true`)
- Add low latency FFmpeg options in `.env`
- Avoid restarting backend repeatedly (keeps warm connection)

## 🎪 Demo Mode
This on‑prem setup runs fully locally by default. No cloud services are required.

## 📱 Components

Backend (8000): APIs (students, recognition, violence), SQLite, media serving
Frontend (3000): Dashboard metrics, logs, violations, entry verification, student admin

## 🎯 Next Steps After Setup

1. **Add Students**: Add 5-10 students with clear photos
2. **Test Recognition**: Try recognizing different people
3. **Check Logs**: View recognition attempts in the dashboard
4. **Adjust Settings**: Modify confidence threshold if needed
5. **Production Setup**: Follow deployment guides when ready

## 📞 Getting Help

1. **Check the logs**: Backend shows detailed error messages
2. **Test components individually**: API docs at http://localhost:8000/docs
3. **Firebase Console**: Check for error messages there
4. **Browser Console**: Check for frontend errors

## 🏃‍♂️ Performance Tips

### For Better Recognition
- Use well-lit photos during enrollment
- Ensure faces are clearly visible and front-facing
- Keep consistent lighting conditions
- Use high-quality webcam

### For Better Performance
- Lower YOLO `VD_YOLO_IMGSZ` value (e.g., 480)
- Set frame skip intervals (internal defaults already active)
- Keep recognition threshold tuned (`FACE_CONFIDENCE_THRESHOLD`)

---

**Done!** You now have:
✅ Face recognition & logs
✅ Violence detection
✅ Local SQLite + media
✅ Dark / light themed UI
✅ Student management

Happy coding! 🎉
