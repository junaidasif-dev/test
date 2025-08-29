import os
import sys

# Ensure repository root is on sys.path when running this file directly
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from fastapi.testclient import TestClient
from backend.main import app
import uuid

def run_smoke():
    client = TestClient(app)

    # Health
    r = client.get("/health")
    assert r.status_code == 200, r.text

    # Students list (empty or not)
    r = client.get("/students")
    assert r.status_code == 200, r.text
    students = r.json()

    # Create a simple student without embedding
    roll_no = f"ROLL-TEST-{uuid.uuid4().hex[:8]}"
    payload = {
        "name": "Test User",
        "roll_no": roll_no,
        "face_embedding": None,
        "image_url": None,
    }
    r = client.post("/students", json=payload)
    assert r.status_code == 200, r.text
    student_id = r.json()

    # Fetch created student
    r = client.get(f"/students/{student_id}")
    assert r.status_code == 200, r.text

    # Update student
    r = client.put(f"/students/{student_id}", json={"name": "Test User Updated"})
    assert r.status_code == 200, r.text

    # Stats endpoint
    r = client.get("/stats")
    assert r.status_code == 200, r.text

    # Admin endpoints
    r = client.get("/admin/violations")
    assert r.status_code == 200, r.text

    # Trigger a violation
    r = client.post("/violence/test-trigger")
    assert r.status_code == 200, r.text
    v = r.json()
    assert v.get("ok") is True

    # Check violations again
    r = client.get("/admin/violations")
    assert r.status_code == 200, r.text
    vwrap = r.json()
    violations = vwrap.get("items", [])
    assert isinstance(violations, list)

    print("SMOKE_OK", {
        "students_count_initial": len(students),
        "student_created": student_id,
    "violations_after": len(violations),
    })

    # Cleanup
    r = client.delete(f"/students/{student_id}")
    assert r.status_code == 200, r.text

if __name__ == "__main__":
    run_smoke()
