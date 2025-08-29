import os
import glob
import base64
from fastapi.testclient import TestClient
from backend.main import app

def pick_image():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    pattern = os.path.join(root, 'dataset', 'face_dataset', '*.jpg')
    files = glob.glob(pattern)
    return files[0] if files else None


def main():
    client = TestClient(app)

    img_path = pick_image()
    if not img_path:
        print('NO_IMAGE_FOUND')
        return

    with open(img_path, 'rb') as f:
        b64 = base64.b64encode(f.read()).decode('utf-8')

    r = client.post('/recognition/recognize', json={'image_data': b64})
    print('RECOGNIZE_STATUS', r.status_code)
    try:
        print('RECOGNIZE_JSON', r.json())
    except Exception as e:
        print('RECOGNIZE_BODY', r.text)

    # Trigger a dummy violation and list admin violations
    v = client.post('/violence/test-trigger')
    print('VIOLATION_STATUS', v.status_code)
    try:
        print('VIOLATION_JSON', v.json())
    except Exception:
        print('VIOLATION_BODY', v.text)

    admin = client.get('/admin/violations?limit=3')
    print('ADMIN_VIOLATIONS_STATUS', admin.status_code)
    try:
        print('ADMIN_VIOLATIONS_JSON', admin.json())
    except Exception:
        print('ADMIN_VIOLATIONS_BODY', admin.text)


if __name__ == '__main__':
    main()
