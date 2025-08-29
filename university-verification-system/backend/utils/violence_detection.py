import os
import cv2
import time
import base64
import queue
import threading
import numpy as np
from collections import deque, defaultdict
from dataclasses import dataclass
from typing import Deque, Dict, List, Optional, Tuple

from ultralytics import YOLO
import mediapipe as mp


@dataclass
class VDConfig:
    yolo_model: str = os.getenv("VD_YOLO_MODEL", "yolov8n.pt")
    yolo_imgsz: int = int(os.getenv("VD_YOLO_IMGSZ", "640"))
    yolo_conf: float = float(os.getenv("VD_YOLO_CONF", "0.4"))
    yolo_iou: float = float(os.getenv("VD_YOLO_IOU", "0.45"))
    max_people: int = int(os.getenv("VD_MAX_PEOPLE", "20"))

    # scoring
    w_pose: float = float(os.getenv("VD_W_POSE", "0.35"))
    w_proximity: float = float(os.getenv("VD_W_PROX", "0.25"))
    w_facing: float = float(os.getenv("VD_W_FACE", "0.2"))
    w_velocity: float = float(os.getenv("VD_W_VEL", "0.2"))
    threshold: float = float(os.getenv("VD_THRESHOLD", "0.75"))
    hysteresis: float = float(os.getenv("VD_HYSTERESIS", "0.1"))
    debounce_sec: float = float(os.getenv("VD_DEBOUNCE", "1.5"))
    cooldown_sec: float = float(os.getenv("VD_COOLDOWN", "10"))
    # performance tuning (skip frames)
    det_interval: int = int(os.getenv("VD_DET_INTERVAL", "2"))  # run YOLO every N frames (>=1)
    pose_interval: int = int(os.getenv("VD_POSE_INTERVAL", "3"))  # recompute pose every N frames

    # recording
    pre_sec: int = int(os.getenv("VD_PRE_SEC", "8"))
    post_sec: int = int(os.getenv("VD_POST_SEC", "10"))
    out_fps: int = int(os.getenv("VD_OUT_FPS", "20"))
    out_w: int = int(os.getenv("VD_OUT_W", "640"))
    out_h: int = int(os.getenv("VD_OUT_H", "360"))
    out_dir: str = os.getenv("VD_OUT_DIR", "violations")


class CentroidTracker:
    def __init__(self, max_dis=80, max_miss=10):
        self.next_id = 1
        self.objects: Dict[int, Tuple[int, int]] = {}
        self.miss: Dict[int, int] = {}
        self.max_dis = max_dis
        self.max_miss = max_miss

    def update(self, boxes: List[Tuple[int, int, int, int]]):
        # compute centroids
        cents = [((x1 + x2)//2, (y1 + y2)//2) for x1,y1,x2,y2 in boxes]
        assigned = set()
        # match existing
        for oid, oc in list(self.objects.items()):
            best = -1
            best_d = 1e9
            for i, c in enumerate(cents):
                if i in assigned:
                    continue
                d = (oc[0]-c[0])**2 + (oc[1]-c[1])**2
                if d < best_d:
                    best_d = d
                    best = i
            if best != -1 and best_d <= self.max_dis**2:
                self.objects[oid] = cents[best]
                self.miss[oid] = 0
                assigned.add(best)
            else:
                self.miss[oid] = self.miss.get(oid, 0) + 1
                if self.miss[oid] > self.max_miss:
                    del self.objects[oid]
                    del self.miss[oid]
        # add new
        for i, c in enumerate(cents):
            if i not in assigned:
                oid = self.next_id
                self.next_id += 1
                self.objects[oid] = c
                self.miss[oid] = 0
        # map ids to boxes
        id_map = {}
        i = 0
        for oid in self.objects:
            if i < len(boxes):
                id_map[oid] = boxes[i]
                i += 1
        return id_map


class RingBuffer:
    def __init__(self, maxlen: int):
        self.frames: Deque[np.ndarray] = deque(maxlen=maxlen)

    def push(self, frame: np.ndarray):
        self.frames.append(frame.copy())

    def dump(self) -> List[np.ndarray]:
        return list(self.frames)


class ViolenceScore:
    def __init__(self, cfg: VDConfig):
        self.cfg = cfg
        self.last_trigger = 0.0
        self.in_event = False
        self.event_since = 0.0

    @staticmethod
    def _proximity(a: Tuple[int,int,int,int], b: Tuple[int,int,int,int]) -> float:
        ax = (a[0]+a[2])/2; ay = (a[1]+a[3])/2
        bx = (b[0]+b[2])/2; by = (b[1]+b[3])/2
        d = np.hypot(ax-bx, ay-by)
        diag = np.hypot(a[2]-a[0], a[3]-a[1]) + np.hypot(b[2]-b[0], b[3]-b[1])
        if diag == 0:
            return 0.0
        return float(np.clip(1.0 - (2*d/diag), 0, 1))

    @staticmethod
    def _facing(a: Tuple[int,int,int,int], b: Tuple[int,int,int,int]) -> float:
        # heuristic: horizontal proximity and similar y centers
        ay = (a[1]+a[3])/2; by = (b[1]+b[3])/2
        ysim = 1.0 - min(abs(ay-by)/max(1, (a[3]-a[1]+b[3]-b[1])/2), 1.0)
        return float(np.clip(ysim, 0, 1))

    @staticmethod
    def _pose_aggression(landmarks: Optional[List[Tuple[float,float]]], box: Tuple[int,int,int,int]) -> float:
        if not landmarks:
            return 0.0
        # hands near head/torso
        # using indices from mediapipe (landmark list length 33)
        try:
            l_hand = landmarks[15]; r_hand = landmarks[16]
            nose = landmarks[0]; chest = landmarks[11]
        except Exception:
            return 0.0
        def norm_dist(p, q):
            return np.hypot(p[0]-q[0], p[1]-q[1])
        head = norm_dist(nose, chest)
        score = 0.0
        for hand in (l_hand, r_hand):
            d_head = norm_dist(hand, nose)
            d_chest = norm_dist(hand, chest)
            if head > 1e-6:
                score += float(np.clip(1.0 - min(d_head, d_chest)/head, 0, 1))
        return float(np.clip(score/2.0, 0, 1))

    @staticmethod
    def _velocity(cent_hist: Deque[Tuple[int,int]], k: int = 3) -> float:
        if len(cent_hist) < k+1:
            return 0.0
        v = 0.0
        for i in range(-k, 0):
            c1 = cent_hist[i-1]; c2 = cent_hist[i]
            v += np.hypot(c2[0]-c1[0], c2[1]-c1[1])
        return float(np.clip(v / (k*50.0), 0, 1))

    def score(self,
              boxes_by_id: Dict[int, Tuple[int,int,int,int]],
              pose_by_id: Dict[int, Optional[List[Tuple[float,float]]]],
              cent_hist_by_id: Dict[int, Deque[Tuple[int,int]]]) -> float:
        if len(boxes_by_id) < 2:
            return 0.0
        ids = list(boxes_by_id.keys())[:6]
        prox = face = 0.0
        count = 0
        for i in range(len(ids)):
            for j in range(i+1, len(ids)):
                a = boxes_by_id[ids[i]]; b = boxes_by_id[ids[j]]
                prox += self._proximity(a, b)
                face += self._facing(a, b)
                count += 1
        if count:
            prox /= count; face /= count
        pose_score = 0.0
        vel_score = 0.0
        for oid in ids:
            pose_score += self._pose_aggression(pose_by_id.get(oid), boxes_by_id[oid])
            vel_score += self._velocity(cent_hist_by_id.get(oid, deque(maxlen=8)))
        pose_score /= len(ids)
        vel_score /= len(ids)
        w = self.cfg
        s = w.w_pose*pose_score + w.w_proximity*prox + w.w_facing*face + w.w_velocity*vel_score
        return float(np.clip(s, 0, 1))

    def update_event_state(self, s: float, now: float) -> Tuple[bool, bool]:
        # returns (event_started, event_ended)
        th = self.cfg.threshold
        if self.in_event:
            if s < (th - self.cfg.hysteresis):
                if now - self.event_since >= self.cfg.debounce_sec:
                    self.in_event = False
                    self.last_trigger = now
                    return (False, True)
            return (False, False)
        else:
            if (now - self.last_trigger) < self.cfg.cooldown_sec:
                return (False, False)
            if s > th:
                if self.event_since == 0:
                    self.event_since = now
                if (now - self.event_since) >= self.cfg.debounce_sec:
                    self.in_event = True
                    return (True, False)
            else:
                self.event_since = 0.0
            return (False, False)


class PoseEstimator:
    def __init__(self):
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(static_image_mode=False,
                                      model_complexity=0,
                                      enable_segmentation=False,
                                      min_detection_confidence=0.5,
                                      min_tracking_confidence=0.5)

    def infer(self, image_bgr: np.ndarray, box: Tuple[int,int,int,int]) -> Optional[List[Tuple[float,float]]]:
        x1,y1,x2,y2 = box
        crop = image_bgr[max(0,y1):max(0,y2), max(0,x1):max(0,x2)]
        if crop.size == 0:
            return None
        rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        res = self.pose.process(rgb)
        if not res.pose_landmarks:
            return None
        h, w = crop.shape[:2]
        lms = []
        for lm in res.pose_landmarks.landmark:
            lms.append((lm.x*w + x1, lm.y*h + y1))
        return lms


class VideoRecorder:
    def __init__(self, cfg: VDConfig):
        self.cfg = cfg
        os.makedirs(cfg.out_dir, exist_ok=True)

    def save_clip(self, frames: List[np.ndarray]) -> str:
        if not frames:
            raise ValueError("No frames to save")
        h, w = frames[0].shape[:2]
        target = (self.cfg.out_w, self.cfg.out_h)
        path = os.path.join(self.cfg.out_dir, f"violation_{int(time.time())}.mp4")
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(path, fourcc, self.cfg.out_fps, target)
        try:
            for f in frames:
                fr = cv2.resize(f, target)
                out.write(fr)
        finally:
            out.release()
        return path


class YOLOPersonDetector:
    def __init__(self, cfg: VDConfig):
        self.cfg = cfg
        self.model = YOLO(cfg.yolo_model)

    def detect(self, frame: np.ndarray) -> List[Tuple[int,int,int,int]]:
        res = self.model.predict(source=frame, imgsz=self.cfg.yolo_imgsz,
                                 conf=self.cfg.yolo_conf, iou=self.cfg.yolo_iou,
                                 verbose=False, classes=[0])  # class 0 = person in COCO
        boxes = []
        for r in res:
            if r.boxes is None:
                continue
            for b in r.boxes.xyxy.cpu().numpy().astype(int):
                x1,y1,x2,y2 = map(int, b[:4])
                boxes.append((x1,y1,x2,y2))
        boxes = boxes[: self.cfg.max_people]
        return boxes


class ViolenceDetector:
    """Main pipeline performing person detection, light tracking, pose heuristics,
    scoring + clip recording. Frame skipping added for performance."""

    def __init__(self, cfg: Optional[VDConfig] = None):
        self.cfg = cfg or VDConfig()
        self.detector = YOLOPersonDetector(self.cfg)
        self.pose = PoseEstimator()
        self.tracker = CentroidTracker()
        self.scorer = ViolenceScore(self.cfg)
        self.recorder = VideoRecorder(self.cfg)
        # histories
        self.cent_hist: Dict[int, Deque[Tuple[int,int]]] = defaultdict(lambda: deque(maxlen=8))
        self.pose_cache: Dict[int, Optional[List[Tuple[float,float]]]] = {}
        # buffers for pre/post
        self.prebuf = RingBuffer(maxlen=self.cfg.pre_sec * self.cfg.out_fps)
        self.post_frames_needed = 0
        self.clip_queue = queue.Queue()  # not currently used asynchronously
        # frame skipping state
        self.frame_idx = 0
        self.last_id_boxes: Dict[int, Tuple[int,int,int,int]] = {}

    def step(self, frame: np.ndarray, now: Optional[float] = None) -> Tuple[np.ndarray, float, Optional[str]]:
        now = now or time.time()
        annotated = frame.copy()

        # Decide whether to run a fresh detection this frame
        det_interval = max(1, self.cfg.det_interval)
        run_det = (self.frame_idx % det_interval) == 0 or not self.last_id_boxes
        if run_det:
            boxes = self.detector.detect(frame)
            id_boxes = self.tracker.update(boxes)
            self.last_id_boxes = id_boxes
        else:
            id_boxes = self.last_id_boxes

        # Pose update strategy (reduce Mediapipe calls)
        pose_interval = max(1, self.cfg.pose_interval)
        recompute_pose = run_det or (self.frame_idx % pose_interval) == 0
        pose_by_id: Dict[int, Optional[List[Tuple[float,float]]]] = {}
        for oid, box in id_boxes.items():
            # centroid history
            self.cent_hist[oid].append(((box[0]+box[2])//2, (box[1]+box[3])//2))
            if recompute_pose or oid not in self.pose_cache:
                pose_by_id[oid] = self.pose.infer(frame, box)
                self.pose_cache[oid] = pose_by_id[oid]
            else:
                pose_by_id[oid] = self.pose_cache[oid]

        # Score the scene
        s = self.scorer.score(id_boxes, pose_by_id, self.cent_hist)

        # Draw overlays
        for oid, (x1,y1,x2,y2) in id_boxes.items():
            cv2.rectangle(annotated, (x1,y1), (x2,y2), (0,255,0), 2)
            cv2.putText(annotated, f"ID {oid}", (x1, max(0,y1-6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,255,0), 1)
        cv2.putText(annotated, f"violence_score={s:.2f}", (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (0,0,255) if s > self.cfg.threshold else (255,255,255), 2)

        # Event logic + clip management
        event_started, event_ended = self.scorer.update_event_state(s, now)
        clip_path: Optional[str] = None
        self.prebuf.push(frame)
        if event_started:
            self.post_frames_needed = self.cfg.post_sec * self.cfg.out_fps
        if self.post_frames_needed > 0:
            self.post_frames_needed -= 1
            if self.post_frames_needed == 0:
                frames = self.prebuf.dump()
                clip_path = self.recorder.save_clip(frames)

        self.frame_idx += 1
        return annotated, s, clip_path


class LazyViolenceDetector:
    """Lazily constructs the heavy ViolenceDetector on first use."""
    def __init__(self, cfg: Optional[VDConfig] = None):
        self._cfg = cfg
        self._impl: Optional[ViolenceDetector] = None

    def _get(self) -> ViolenceDetector:
        if self._impl is None:
            self._impl = ViolenceDetector(self._cfg)
        return self._impl

    def step(self, frame: np.ndarray, now: Optional[float] = None):
        return self._get().step(frame, now)


# Singleton instance (lazy)
violence_detector = LazyViolenceDetector()
