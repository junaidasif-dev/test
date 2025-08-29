import os
import cv2
import time
from utils.violence_detection import violence_detector


def read_rtsp():
    id_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "id.txt"))
    with open(id_path, 'r', encoding='utf-8') as f:
        return f.read().strip()


def main():
    rtsp = read_rtsp()
    cap = cv2.VideoCapture(rtsp)
    if not cap.isOpened():
        print("Failed to open RTSP stream")
        return
    last_clip = None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        annotated, score, clip_path = violence_detector.step(frame)
        if clip_path and clip_path != last_clip:
            last_clip = clip_path
            print(f"Clip saved: {clip_path} score={score:.2f}")
        cv2.imshow('violence', annotated)
        if cv2.waitKey(1) & 0xFF == 27:
            break
    cap.release()
    cv2.destroyAllWindows()


if __name__ == '__main__':
    main()
