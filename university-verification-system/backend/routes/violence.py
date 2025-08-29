from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from typing import Optional
import cv2
import base64
import time
import os
import numpy as np

from backend.data_store import data_store
from backend.storage_manager import storage_manager
from backend.utils.violence_detection import violence_detector

router = APIRouter(prefix="/violence", tags=["violence-detection"])

# Shared latest frame cache (to avoid opening multiple RTSP sessions for snapshots)
_latest_frame: Optional[np.ndarray] = None
_latest_frame_ts: float = 0.0

def get_latest_frame(max_age: float = 1.0) -> Optional[np.ndarray]:
    global _latest_frame, _latest_frame_ts
    if _latest_frame is None:
        return None
    if (time.time() - _latest_frame_ts) > max_age:
        return None
    return _latest_frame.copy()


def _open_rtsp(prefer_sub: bool = False) -> tuple[cv2.VideoCapture, str]:
    # Read RTSP URL from id.txt at repo root
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    id_path = os.path.join(root, "id.txt")
    rtsp_url = None
    if os.path.exists(id_path):
        with open(id_path, "r", encoding="utf-8") as f:
            rtsp_url = f.read().strip().strip('"')
    if not rtsp_url:
        raise RuntimeError("RTSP URL not found in id.txt")
    # If requested, prefer common substream channel 102
    if prefer_sub and "/Streaming/Channels/101" in rtsp_url:
        rtsp_url = rtsp_url.replace("/Streaming/Channels/101", "/Streaming/Channels/102")

    # Encourage more robust RTSP handling with FFmpeg backend
    os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
    transport = os.getenv("RTSP_TRANSPORT", "tcp")  # tcp is usually more reliable on LAN
    # stimeout in microseconds; 5000000 = 5s
    # Additional options to lower latency and reduce stutter
    ff_opts = os.getenv(
        "OPENCV_FFMPEG_CAPTURE_OPTIONS",
        f"rtsp_transport;{transport}|stimeout;5000000|fflags;nobuffer|max_delay;500000|reorder_queue_size;0|probesize;32|analyzeduration;0"
    )
    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = ff_opts

    # Try opening with FFmpeg backend first
    cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
    if not cap.isOpened():
        # Optional: fallback to common substream channel 102 if main 101 fails
        if "/Streaming/Channels/101" in rtsp_url:
            alt = rtsp_url.replace("/Streaming/Channels/101", "/Streaming/Channels/102")
            cap = cv2.VideoCapture(alt, cv2.CAP_FFMPEG)
            if cap.isOpened():
                rtsp_url = alt
    if not cap.isOpened():
        raise RuntimeError("Failed to open RTSP stream")

    # Reduce internal buffer to lower latency if supported
    try:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)
    except Exception:
        pass
    return cap, rtsp_url


@router.get("/stream")
def stream_with_detection(prefer_sub: bool = Query(default=False, description="Prefer substream (channel 102)")):
    """MJPEG stream with overlay and internal violence scoring."""
    try:
        cap, current_url = _open_rtsp(prefer_sub=prefer_sub)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    def gen():
        try:
            nonlocal cap, current_url
            consecutive_failures = 0
            def reopen(url: str) -> cv2.VideoCapture:
                nonlocal current_url, cap
                try:
                    cap.release()
                except Exception:
                    pass
                new_cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
                if new_cap.isOpened():
                    current_url = url
                    try:
                        new_cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)
                    except Exception:
                        pass
                    print(f"[violence] Reconnected to RTSP: {url}")
                return new_cap

            while True:
                ok, frame = cap.read()
                if not ok or frame is None:
                    consecutive_failures += 1
                    if consecutive_failures >= 60:  # ~3s at 20fps
                        # Try flip between main/sub stream if applicable
                        alt = current_url
                        if "/Streaming/Channels/101" in current_url:
                            alt = current_url.replace("/Streaming/Channels/101", "/Streaming/Channels/102")
                        elif "/Streaming/Channels/102" in current_url:
                            alt = current_url.replace("/Streaming/Channels/102", "/Streaming/Channels/101")
                        new_cap = reopen(alt)
                        if new_cap.isOpened():
                            cap = new_cap
                            consecutive_failures = 0
                            continue
                        else:
                            # final attempt: reopen current
                            cap = reopen(current_url)
                            if not cap.isOpened():
                                break
                            consecutive_failures = 0
                            continue
                    else:
                        # brief wait before next attempt
                        time.sleep(0.05)
                        continue
                else:
                    consecutive_failures = 0
                # Update frame cache early (raw frame)
                try:
                    global _latest_frame, _latest_frame_ts
                    _latest_frame = frame
                    _latest_frame_ts = time.time()
                except Exception:
                    pass

                annotated, score, clip_path = violence_detector.step(frame)
                if clip_path:
                    # upload synchronously to keep it simple
                    try:
                        with open(clip_path, 'rb') as f:
                            blob_name = os.path.basename(clip_path)
                            url = storage_manager.upload_binary_sync(f.read(), f"violations/{blob_name}")
                        # log violation
                        data_store.log_violation_sync({
                            "score": score,
                            "video_url": url,
                            "timestamp": time.time(),
                        })
                    except Exception as ex:
                        print(f"upload/log error: {ex}")

                # encode jpeg
                ret, jpeg = cv2.imencode('.jpg', annotated)
                if not ret:
                    continue
                yield (b"--frame\r\n"
                       b"Content-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n")
        finally:
            try:
                cap.release()
            except Exception:
                pass

    return StreamingResponse(gen(), media_type='multipart/x-mixed-replace; boundary=frame')


@router.post("/test-trigger")
async def test_trigger():
    """Force-create a dummy violation entry to test dashboard hooks."""
    try:
        url = None
        # create a 1s black video for test
        h, w = 360, 640
        path = os.path.join("violations", f"test_{int(time.time())}.mp4")
        os.makedirs("violations", exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(path, fourcc, 20, (w, h))
        for _ in range(20):
            out.write(np.zeros((h, w, 3), dtype=np.uint8))
        out.release()
        with open(path, 'rb') as f:
            url = storage_manager.upload_binary_sync(f.read(), f"violations/{os.path.basename(path)}")

        data_store.log_violation_sync({
            "score": 0.9,
            "video_url": url,
            "timestamp": time.time(),
        })
        return {"ok": True, "video_url": url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
