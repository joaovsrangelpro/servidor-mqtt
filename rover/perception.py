"""Percepção tipada, associação temporal e adaptadores de câmera e detecção."""
from dataclasses import dataclass, replace
import math
from pathlib import Path
from threading import Event, Lock, Thread
import time
from typing import Protocol

from rover.config import ARTIFACTS, integer, number, strict_json


@dataclass(frozen=True)
class Tag:
    id: int
    center: tuple[float, float]
    distance: float | None = None
    bearing: float | None = None
    position: tuple[float, ...] | None = None
    rotation: tuple[float, ...] | None = None
    reprojection_px: float | None = None


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    box: tuple[float, float, float, float]
    artifact: str
    bearing: float
    distance: float | None = None
    tag: int | None = None
    track: int = 0


@dataclass(frozen=True)
class View:
    timestamp: float
    objects: tuple[Detection, ...] = ()
    tags: tuple[Tag, ...] = ()


@dataclass(frozen=True)
class CameraFrame:
    width: int
    height: int
    bgr: bytes


class CameraProvider(Protocol):
    def read(self) -> CameraFrame: ...
    def close(self) -> None: ...


class OpenCVCamera:
    def __init__(self, source, backend, size, fps):
        import cv2
        if backend not in (None, "gstreamer", "v4l2", "avfoundation"):
            raise ValueError("backend de câmera inválido")
        self.device = cv2.VideoCapture(
            source, cv2.CAP_ANY if backend is None else getattr(cv2, "CAP_" + backend.upper()))
        if not self.device.isOpened():
            self.device.release()
            raise OSError("câmera indisponível")
        if type(source) is int:
            self.device.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
            self.device.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
            self.device.set(cv2.CAP_PROP_FPS, fps)

    def read(self):
        success, frame = self.device.read()
        if not success:
            raise OSError("frame da câmera indisponível")
        return CameraFrame(frame.shape[1], frame.shape[0], frame.tobytes())

    def close(self):
        self.device.release()


class PiCamera:
    def __init__(self, source, size, fps):
        from picamera2 import Picamera2

        self.camera = Picamera2(integer(source, 0, 8))
        try:
            config = self.camera.create_video_configuration(
                main={"size": size, "format": "RGB888"}, controls={"FrameRate": fps})
            self.camera.configure(config)
            self.camera.start()
        except Exception:
            self.camera.close()
            raise

    def read(self):
        frame = self.camera.capture_array("main")
        return CameraFrame(frame.shape[1], frame.shape[0], frame.tobytes())

    def close(self):
        self.camera.close()


def bearing_for_x(x, hfov_deg):
    return -math.atan((2*x - 1) * math.tan(math.radians(hfov_deg) / 2))


def associate(detection, tags):
    x1, y1, x2, y2 = detection.box
    matches = [tag for tag in tags if x1 <= tag.center[0] <= x2 and y1 <= tag.center[1] <= y2]
    if len(matches) == 1:
        tag = matches[0]
        return replace(detection, tag=tag.id, distance=tag.distance)
    return detection


def iou(a, b):
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - overlap
    return overlap / union if union else 0.


class Tracks:
    def __init__(self, config):
        self.config = config
        self.tracks = {}
        self.next_id = 0

    def update(self, view):
        live = {k: item for k, item in self.tracks.items() if view.timestamp - item[1] <= .8}
        observed = set()
        result = []
        for obj in sorted(view.objects, key=lambda d: d.confidence, reverse=True):
            if obj.artifact not in ARTIFACTS or obj.confidence < self.config["confidence"]:
                continue
            obj = associate(obj, view.tags)
            if any(other.artifact == obj.artifact and iou(other.box, obj.box) >= .65 for other in result):
                continue
            matches = [(iou(old.box, obj.box), key) for key, (old, _, _) in live.items()
                       if key not in observed and obj.artifact == old.artifact
                       and (obj.tag is None or old.tag is None or old.tag == obj.tag)]
            overlap, key = max(matches, default=(0, None))
            if overlap < .18:
                self.next_id += 1
                key = self.next_id
            hits = live[key][2] + 1 if key in live else 1
            obj = replace(obj, track=key)
            live[key] = (obj, view.timestamp, hits)
            observed.add(key)
            result.append(obj)
        self.tracks = live
        return View(view.timestamp, tuple(obj for obj in result
                    if live[obj.track][2] >= self.config["stable_frames"]), view.tags)


class PhysicalVision:
    def __init__(self, settings):
        import cv2
        import numpy as np
        from ultralytics import YOLO
        self.cv, self.np, self.cfg = cv2, np, settings
        self.model = YOLO(settings["weights"])
        actual = set(self.model.names.values())
        if not set(settings["class_map"]) <= actual:
            raise ValueError("mapa menciona classes ausentes no modelo")
        calibration = strict_json(Path(settings["calibration"]).read_bytes())
        self.size = tuple(calibration["resolution"])
        self.offset_x, self.offset_y, self.yaw = camera_extrinsics(calibration["camera_to_base"])
        self.matrix = np.array(calibration["matrix"], dtype=float)
        self.dist = np.array(calibration["distortion"], dtype=float)
        if (len(self.size) != 2 or any(type(v) is not int or v <= 0 for v in self.size)
            or self.matrix.shape != (3, 3) or self.dist.ndim != 1 or len(self.dist) not in (4, 5, 8, 12, 14)
            or not np.isfinite(self.matrix).all() or not np.isfinite(self.dist).all()
            or min(self.matrix[0, 0], self.matrix[1, 1]) <= 0 or not np.allclose(self.matrix[2], [0, 0, 1])
            or not (0 <= self.matrix[0, 2] < self.size[0] and 0 <= self.matrix[1, 2] < self.size[1])):
            raise ValueError("calibração de câmera inválida")
        family = settings["tag_family"]
        if family not in ("16h5", "25h9", "36h10", "36h11"):
            raise ValueError("família de AprilTag desconhecida")
        dictionary = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, "DICT_APRILTAG_" + family))
        self.tag_detector = cv2.aruco.ArucoDetector(dictionary)
        half = number(settings["tag_size_m"], .005, 1) / 2
        self.corners = np.array([[-half, half, 0], [half, half, 0], [half, -half, 0], [-half, -half, 0]])

    def analyze(self, frame, now):
        cv, np = self.cv, self.np
        width, height = frame.width, frame.height
        if (width, height) != self.size:
            raise ValueError("resolução de captura difere da calibração")
        frame = np.frombuffer(frame.bgr, dtype=np.uint8).reshape((height, width, 3)).copy()
        tags, objects = [], []
        result = self.model.predict(frame, conf=self.cfg["confidence"], imgsz=self.cfg.get("imgsz", 640),
                                    verbose=False)[0]
        corners, ids, _ = self.tag_detector.detectMarkers(frame)
        if ids is not None:
            for marker, tag_id in zip(corners, ids.flat):
                points = marker.reshape(4, 2)
                ok, rotation, translation = cv.solvePnP(self.corners, points, self.matrix, self.dist,
                                                        flags=cv.SOLVEPNP_IPPE_SQUARE)
                if not ok or translation[2, 0] <= 0 or not np.isfinite(translation).all():
                    continue
                projected, _ = cv.projectPoints(self.corners, rotation, translation, self.matrix, self.dist)
                error = float(np.sqrt(np.mean(np.sum((projected.reshape(4, 2) - points)**2, axis=1))))
                if not math.isfinite(error) or error > 3.:
                    continue
                x, y, z = map(float, translation.flat)
                base_x = self.offset_x + z * math.cos(self.yaw) + x * math.sin(self.yaw)
                base_y = self.offset_y + z * math.sin(self.yaw) - x * math.cos(self.yaw)
                tags.append(Tag(int(tag_id), tuple(map(float, points.mean(axis=0) / [width, height])),
                                math.hypot(base_x, base_y), math.atan2(base_y, base_x), (x, y, z),
                                tuple(map(float, rotation.flat)), error))
                cv.polylines(frame, [points.astype("int32")], True, (255, 170, 25), 2)
        for box in result.boxes:
            label = result.names[int(box.cls.item())]
            coords = tuple(float(x) for x in box.xyxyn[0].tolist())
            confidence = float(box.conf.item())
            x1, y1, x2, y2 = coords
            cv.rectangle(frame, (int(x1*width), int(y1*height)), (int(x2*width), int(y2*height)), (45, 235, 125), 2)
            cv.putText(frame, f"{label} {confidence:.2f}", (int(x1*width), max(12, int(y1*height)-5)),
                       cv.FONT_HERSHEY_SIMPLEX, .45, (45, 235, 125), 1)
            artifact = self.cfg["class_map"].get(label)
            if artifact:
                point = np.array([[[width * (x1 + x2) / 2, height * (y1 + y2) / 2]]])
                undistorted = cv.undistortPoints(point, self.matrix, self.dist)
                bearing = self.yaw - math.atan(float(undistorted[0, 0, 0]))
                objects.append(Detection(label, confidence, coords, artifact, bearing))
        ok, jpg = cv.imencode(".jpg", frame)
        return View(now, tuple(objects), tuple(tags)), jpg.tobytes() if ok else None


def camera_extrinsics(data):
    return number(data["x_m"], -2, 2), number(data["y_m"], -2, 2), number(data["yaw_rad"], -1.57, 1.57)


class VisionWorker:
    def __init__(self, camera: CameraProvider, vision):
        self.camera, self.vision = camera, vision
        self.lock, self.stop = Lock(), Event()
        self.view, self.jpeg, self.failed = View(-math.inf), None, False
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while not self.stop.is_set():
            try:
                frame = self.camera.read()
                view, jpeg = self.vision.analyze(frame, time.monotonic())
                with self.lock:
                    self.view, self.jpeg, self.failed = view, jpeg, False
            except Exception:
                with self.lock:
                    self.failed = True
                    self.view, self.jpeg = View(-math.inf), None
                self.stop.wait(.15)
        self.camera.close()

    def close(self):
        self.stop.set()
        self.thread.join(timeout=2)
