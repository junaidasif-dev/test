"""
Import existing dataset (face_labels.csv + face_dataset/) into SQLite:
- Reads face_labels.csv with columns: filename,name,roll_no
- For each image: compute embedding and store student with image_url pointing to local media via storage_manager
Usage:
  python -m backend.tools.import_dataset --csv ./dataset/face_labels.csv --images ./dataset/face_dataset
"""
import argparse
import os
import sys
from pathlib import Path
import cv2
import asyncio
import numpy as np

# Ensure backend import path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.utils.face_recognition import face_recognition_system
from backend.storage_manager import storage_manager
from backend.data_store import data_store

async def import_dataset(csv_path: Path, images_dir: Path, skip_missing: bool = True):
    import pandas as pd
    if not csv_path.exists():
        print(f"CSV not found: {csv_path}")
        return 1
    if not images_dir.exists():
        print(f"Images dir not found: {images_dir}")
        return 1

    df = pd.read_csv(csv_path)
    ok, fail, noface, updated = 0, 0, 0, 0
    for _, row in df.iterrows():
        filename = str(row.get('filename') or row.get('file') or '').strip()
        name = str(row.get('name') or '').strip()
        roll_no = str(row.get('roll_no') or row.get('roll') or '').strip()
        if not filename or not name or not roll_no:
            print(f"Skip row with missing fields: {row}")
            fail += 1
            continue
        img_path = images_dir / filename
        if not img_path.exists():
            msg = f"Image missing: {img_path}"
            if skip_missing:
                print(msg)
                fail += 1
                continue
            else:
                raise FileNotFoundError(msg)
        # Load and embed
        img = cv2.imread(str(img_path))
        if img is None:
            print(f"Failed to load image: {img_path}")
            fail += 1
            continue
        emb = face_recognition_system.process_image_to_embedding(img)
        if emb is None:
            print(f"No face detected: {filename}")
            noface += 1
            continue
        emb_b64 = face_recognition_system.embedding_to_base64(emb)
        # Upload or store image locally
        with open(img_path, 'rb') as f:
            image_url = storage_manager.upload_binary_sync(f.read(), f"profile_images/{filename}")
        # Upsert by roll_no
        existing = await data_store.get_student_by_roll_no(roll_no)
        if existing:
            await data_store.update_student(existing['id'], {
                'name': name,
                'face_embedding': emb_b64,
                'image_url': image_url,
            })
            updated += 1
            print(f"Updated: {name} ({roll_no}) -> {existing['id']}")
        else:
            sid = await data_store.add_student({
                'name': name,
                'roll_no': roll_no,
                'face_embedding': emb_b64,
                'image_url': image_url,
            })
            ok += 1
            print(f"Added: {name} ({roll_no}) -> {sid}")
    print(f"Summary: added={ok}, updated={updated}, no_face={noface}, fail={fail}")
    return 0

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--csv', type=str, default=str(ROOT / 'dataset' / 'face_labels.csv'))
    p.add_argument('--images', type=str, default=str(ROOT / 'dataset' / 'face_dataset'))
    args = p.parse_args()
    csv = Path(args.csv)
    images = Path(args.images)
    rc = asyncio.run(import_dataset(csv, images))
    sys.exit(rc)

if __name__ == '__main__':
    main()
