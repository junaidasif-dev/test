import os
import sqlite3
import uuid
from typing import Dict, List, Optional
from datetime import datetime
from .notifications import hub


def _now():
    return datetime.now()


class SQLiteDataStore:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.path.join(os.path.dirname(__file__), "local.db")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _conn(self):
        return sqlite3.connect(self.db_path, detect_types=sqlite3.PARSE_DECLTYPES)

    def _init_db(self):
        with self._conn() as con:
            cur = con.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    roll_no TEXT UNIQUE NOT NULL,
                    face_embedding TEXT,
                    image_url TEXT,
                    created_at TIMESTAMP,
                    updated_at TIMESTAMP
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS access_logs (
                    id TEXT PRIMARY KEY,
                    student_id TEXT,
                    status TEXT NOT NULL,
                    confidence REAL,
                    timestamp TIMESTAMP,
                    image_url TEXT
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS violations (
                    id TEXT PRIMARY KEY,
                    score REAL NOT NULL,
                    video_url TEXT,
                    created_at TIMESTAMP,
                    note TEXT
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS notifications (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    video_url TEXT,
                    score REAL,
                    created_at TIMESTAMP,
                    read INTEGER DEFAULT 0
                )
                """
            )
            con.commit()

    # Students
    async def add_student(self, student_data: Dict) -> str:
        sid = str(uuid.uuid4())
        now = _now()
        with self._conn() as con:
            con.execute(
                "INSERT INTO students(id,name,roll_no,face_embedding,image_url,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                (
                    sid,
                    student_data.get("name"),
                    student_data.get("roll_no"),
                    student_data.get("face_embedding"),
                    student_data.get("image_url"),
                    now,
                    now,
                ),
            )
        return sid

    async def get_student(self, student_id: str) -> Optional[Dict]:
        with self._conn() as con:
            cur = con.execute(
                "SELECT id,name,roll_no,face_embedding,image_url,created_at,updated_at FROM students WHERE id=?",
                (student_id,),
            )
            row = cur.fetchone()
            if not row:
                return None
            keys = [c[0] for c in cur.description]
            return dict(zip(keys, row))

    async def get_student_by_roll_no(self, roll_no: str) -> Optional[Dict]:
        with self._conn() as con:
            cur = con.execute(
                "SELECT id,name,roll_no,face_embedding,image_url,created_at,updated_at FROM students WHERE roll_no=?",
                (roll_no,),
            )
            row = cur.fetchone()
            if not row:
                return None
            keys = [c[0] for c in cur.description]
            return dict(zip(keys, row))

    async def get_all_students(self) -> List[Dict]:
        with self._conn() as con:
            cur = con.execute(
                "SELECT id,name,roll_no,image_url,created_at,updated_at FROM students ORDER BY created_at DESC"
            )
            keys = [c[0] for c in cur.description]
            return [dict(zip(keys, r)) for r in cur.fetchall()]

    async def update_student(self, student_id: str, update_data: Dict) -> bool:
        fields = []
        values = []
        for k in ("name", "roll_no", "face_embedding", "image_url"):
            if k in update_data:
                fields.append(f"{k}=?")
                values.append(update_data[k])
        if not fields:
            return False
        values.append(_now())
        fields.append("updated_at=?")
        values.append(student_id)
        with self._conn() as con:
            con.execute(
                f"UPDATE students SET {', '.join(fields)} WHERE id=?",
                tuple(values),
            )
        return True

    async def delete_student(self, student_id: str) -> bool:
        with self._conn() as con:
            con.execute("DELETE FROM students WHERE id=?", (student_id,))
        return True

    async def get_all_embeddings(self) -> List[Dict]:
        with self._conn() as con:
            cur = con.execute(
                "SELECT id,name,roll_no,face_embedding,image_url FROM students WHERE face_embedding IS NOT NULL"
            )
            keys = [c[0] for c in cur.description]
            return [dict(zip(keys, r)) for r in cur.fetchall()]

    # Access Logs
    async def log_access(self, log_data: Dict) -> str:
        lid = str(uuid.uuid4())
        now = _now()
        with self._conn() as con:
            con.execute(
                "INSERT INTO access_logs(id,student_id,status,confidence,timestamp,image_url) VALUES(?,?,?,?,?,?)",
                (
                    lid,
                    log_data.get("student_id"),
                    log_data.get("status"),
                    log_data.get("confidence"),
                    now,
                    log_data.get("image_url"),
                ),
            )
        return lid

    async def get_access_logs(self, limit: int = 100) -> List[Dict]:
        """Return recent access logs enriched with student name and roll_no when available."""
        with self._conn() as con:
            cur = con.execute(
                """
                SELECT 
                    l.id,
                    l.student_id,
                    l.status,
                    l.confidence,
                    l.timestamp,
                    l.image_url,
                    s.name AS student_name,
                    s.roll_no AS roll_no
                FROM access_logs l
                LEFT JOIN students s ON s.id = l.student_id
                ORDER BY l.timestamp DESC
                LIMIT ?
                """,
                (limit,),
            )
            keys = [c[0] for c in cur.description]
            return [dict(zip(keys, r)) for r in cur.fetchall()]

    async def get_student_logs(self, student_id: str, limit: int = 50) -> List[Dict]:
        with self._conn() as con:
            cur = con.execute(
                """
                SELECT 
                    l.id,
                    l.student_id,
                    l.status,
                    l.confidence,
                    l.timestamp,
                    l.image_url,
                    s.name AS student_name,
                    s.roll_no AS roll_no
                FROM access_logs l
                LEFT JOIN students s ON s.id = l.student_id
                WHERE l.student_id = ?
                ORDER BY l.timestamp DESC
                LIMIT ?
                """,
                (student_id, limit),
            )
            keys = [c[0] for c in cur.description]
            return [dict(zip(keys, r)) for r in cur.fetchall()]

    # Violations / Notifications
    async def log_violation(self, violation: Dict) -> str:
        return self.log_violation_sync(violation)

    def log_violation_sync(self, violation: Dict) -> str:
        vid = str(uuid.uuid4())
        now = _now()
        with self._conn() as con:
            con.execute(
                "INSERT INTO violations(id,score,video_url,created_at,note) VALUES(?,?,?,?,?)",
                (
                    vid,
                    violation.get("score"),
                    violation.get("video_url"),
                    now,
                    violation.get("note"),
                ),
            )
            # create a notification
            nid = str(uuid.uuid4())
            con.execute(
                "INSERT INTO notifications(id,type,message,video_url,score,created_at,read) VALUES(?,?,?,?,?,?,0)",
                (
                    nid,
                    "violation",
                    violation.get("message") or "Violence detected",
                    violation.get("video_url"),
                    violation.get("score"),
                    now,
                ),
            )
        # broadcast to websocket listeners
        try:
            import asyncio
            payload = {
                "type": "violation",
                "id": vid,
                "score": violation.get("score"),
                "video_url": violation.get("video_url"),
                "message": violation.get("message") or "Violence detected",
                "created_at": now.isoformat(),
            }
            loop = None
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop and loop.is_running():
                loop.create_task(hub.broadcast_json(payload))
            else:
                asyncio.run(hub.broadcast_json(payload))
        except Exception:
            pass
        return vid

    async def get_violations(self, limit: int = 50) -> List[Dict]:
        with self._conn() as con:
            cur = con.execute(
                "SELECT id,score,video_url,created_at,note FROM violations ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
            keys = [c[0] for c in cur.description]
            return [dict(zip(keys, r)) for r in cur.fetchall()]

    async def get_notifications(self, limit: int = 50) -> List[Dict]:
        with self._conn() as con:
            cur = con.execute(
                "SELECT id,type,message,video_url,score,created_at,read FROM notifications ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
            keys = [c[0] for c in cur.description]
            return [dict(zip(keys, r)) for r in cur.fetchall()]

    async def clear_access_logs(self) -> int:
        """Delete all access logs; return count deleted."""
        with self._conn() as con:
            cur = con.execute("SELECT COUNT(1) FROM access_logs")
            (count,) = cur.fetchone()
            con.execute("DELETE FROM access_logs")
        return int(count)

    async def clear_violations(self) -> int:
        """Delete all violations and related notifications; return count deleted."""
        with self._conn() as con:
            cur = con.execute("SELECT COUNT(1) FROM violations")
            (count,) = cur.fetchone()
            con.execute("DELETE FROM violations")
            # remove notifications of type violation
            con.execute("DELETE FROM notifications WHERE type='violation'")
        return int(count)
