import os
import base64
import glob
from io import BytesIO

from fastapi.testclient import TestClient

import sys
from pathlib import Path

# Ensure repo root on sys.path for `backend` package imports
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.main import app
from backend.utils.face_recognition import face_recognition_system


def pick_sample_image():
    # Try to pick a sample image from dataset
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    images_dir = os.path.join(root, 'dataset', 'face_dataset')
    candidates = glob.glob(os.path.join(images_dir, '*.jpg'))
    if not candidates:
        raise RuntimeError('No sample images found under dataset/face_dataset')
    # Prefer an image that yields an embedding to avoid false negatives
    for path in candidates[:20]:
        import cv2
        img = cv2.imread(path)
        if img is None:
            continue
        emb = face_recognition_system.process_image_to_embedding(img)
        if emb is not None:
            return path
    # Fallback to first if none produced an embedding
    return candidates[0]


def parse_name_roll_from_filename(path):
    # Expect filenames like "2641_Ahmed_Ali.jpg"
    name = os.path.basename(path)
    stem = os.path.splitext(name)[0]
    parts = stem.split('_')
    if len(parts) >= 2 and parts[0].isdigit():
        roll_no = parts[0]
        full_name = ' '.join(parts[1:])
    else:
        roll_no = f"TEST_{stem}"
        full_name = stem.replace('_', ' ')
    return full_name, roll_no


def main():
    client = TestClient(app)
    img_path = pick_sample_image()
    name, roll = parse_name_roll_from_filename(img_path)

    # Create student via upload-image
    with open(img_path, 'rb') as f:
        files = { 'image': ('sample.jpg', f.read(), 'image/jpeg') }
    data = { 'name': name, 'roll_no': f"{roll}_E2E" }
    r = client.post('/students/upload-image', data=data, files=files)
    r.raise_for_status()
    student_id = r.json()

    # Recognize using the same image
    with open(img_path, 'rb') as f:
        b64 = base64.b64encode(f.read()).decode('utf-8')
    rr = client.post('/recognition/recognize', json={ 'image_data': b64 })
    rr.raise_for_status()
    res = rr.json()

    print('RECOGNITION_RESULT', res)

    # Cleanup
    client.delete(f'/students/{student_id}')


if __name__ == '__main__':
    main()
