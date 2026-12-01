"""Modelo de competição local e validação geométrica com AprilTag sintética."""
import json
import math
import os
from pathlib import Path
import tempfile
from unittest import TestCase, skipUnless
from zipfile import ZipFile

from rover.perception import CameraFrame, PhysicalVision


WEIGHTS = os.environ.get("ROVER_MODEL")
DATASET = os.environ.get("ROVER_DATASET")


@skipUnless(WEIGHTS and DATASET, "configure ROVER_MODEL e ROVER_DATASET para testar arquivos locais")
class PhysicalVisionTests(TestCase):
    def test_competition_yolo_image_and_apriltag_pose(self):
        import cv2
        import numpy as np
        with tempfile.TemporaryDirectory() as directory:
            calibration = Path(directory, "synthetic.json")
            calibration.write_text(json.dumps({
                "resolution": [640, 480], "matrix": [[640, 0, 320], [0, 640, 240], [0, 0, 1]],
                "distortion": [0, 0, 0, 0, 0], "camera_to_base": {"x_m": 0, "y_m": 0, "yaw_rad": 0}
            }))
            vision = PhysicalVision({"weights": WEIGHTS, "calibration": calibration, "tag_family": "36h11",
                                     "tag_size_m": .12, "confidence": .15,
                                     "class_map": {f"cilindro_{c}": "cilindro" for c in
                                                   ("azul", "branco", "cinza", "preto", "vermelho")}})
            self.assertEqual(len(vision.model.names), 30)
            image = np.full((480, 640, 3), 255, dtype=np.uint8)
            family = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
            marker = cv2.aruco.generateImageMarker(family, 11, 120)
            image[180:300, 300:420, :] = marker[..., None]
            view, jpeg = vision.analyze(CameraFrame(640, 480, image.tobytes()), 123.)
            self.assertEqual(view.tags[0].id, 11)
            self.assertAlmostEqual(view.tags[0].distance, .65, delta=.04)
            self.assertLess(view.tags[0].bearing, 0.)
            self.assertLess(view.tags[0].reprojection_px, 3.)
            self.assertTrue(jpeg.startswith(b"\xff\xd8"))

            with ZipFile(DATASET) as dataset:
                filenames = [n for n in dataset.namelist() if n.startswith("test/labels/") and n.endswith(".txt")]
                label = next(n for n in filenames if any(line.split()[0] in ("15", "16", "17", "18", "19")
                             for line in dataset.read(n).decode().splitlines() if line.strip()))
                jpg = dataset.read(label.replace("/labels/", "/images/").removesuffix(".txt") + ".jpg")
            decoded = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
            image = cv2.resize(decoded, (640, 480))
            view, _ = vision.analyze(CameraFrame(640, 480, image.tobytes()), 124.)
            self.assertTrue(any(d.artifact == "cilindro" and math.isfinite(d.bearing) for d in view.objects))
