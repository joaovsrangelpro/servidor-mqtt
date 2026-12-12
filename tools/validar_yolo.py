"""Valida o Analyzer do yolo_gs.py nas imagens de um split, simulando o quadro 640x480 da câmera.

Uso: .venv-vision/bin/python tools/validar_yolo.py .build/dataset-v1-corrigido test
Mede, por objeto anotado: detectado (IoU >= 0,5), classe exata, família e artefato publicável correto.
"""
import collections
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yolo_gs  # noqa: E402


def iou(a, b):
    w = max(0., min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0., min(a[3], b[3]) - max(a[1], b[1]))
    inter = w * h
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - inter
    return inter / union if union else 0.


def run(dataset, split, stretch, mapping, device):
    import cv2
    analyzer = yolo_gs.Analyzer(yolo_gs.DEFAULT_MODEL, mapping, device, conf=.25, stretch=stretch, apriltag=False)
    analyzer.warmup()
    names = analyzer.names
    stats = collections.Counter()
    wrong_publish = []
    times = []
    for label in sorted(Path(dataset, split, "labels").glob("*.txt")):
        image = cv2.imread(str(Path(dataset, split, "images", label.stem + ".jpg")))
        frame = cv2.resize(image, (640, 480))            # desfaz o esticamento do Roboflow
        t0 = time.perf_counter()
        dets = analyzer.detect(frame)
        times.append(time.perf_counter() - t0)
        for row in label.read_text().split("\n"):
            if not row.strip():
                continue
            k, x, y, w, h = row.split()
            k, x, y, w, h = int(k), float(x)*640, float(y)*480, float(w)*640, float(h)*480
            gt = (x - w/2, y - h/2, x + w/2, y + h/2)
            truth = names[k]
            stats["objetos"] += 1
            true_artifact, true_ok = mapping.resolve(truth)
            stats["gt_publicaveis"] += true_ok
            match = max(((iou(gt, d.box), d) for d in dets), key=lambda m: (m[0], m[1].conf), default=(0, None))
            if match[0] < .5:
                continue
            d = match[1]
            stats["detectados"] += 1
            stats["classe_exata"] += d.label == truth
            stats["familia_correta"] += yolo_gs.family(d.label) == yolo_gs.family(truth)
            if d.publishable:
                stats["publicaveis"] += 1
                if d.artifact == true_artifact and true_ok:
                    stats["publicaveis_corretos"] += 1
                else:
                    wrong_publish.append((label.stem[:18], truth, d.label, round(d.conf, 2)))
            if true_ok:
                stats["gt_publicaveis_recuperados"] += d.publishable and d.artifact == true_artifact
    return stats, wrong_publish, times, analyzer.device


def main(dataset=".build/dataset-v1-corrigido", split="test", device="auto"):
    mapping = yolo_gs.Mapping.load(yolo_gs.DEFAULT_MAP)
    for stretch in (True, False):
        stats, wrong, times, dev = run(dataset, split, stretch, mapping, device)
        n = stats["objetos"]
        t = sorted(times)[len(times)//2] * 1000
        print(f"\n== {split} | esticar={stretch} | {dev} | mediana {t:.1f} ms/quadro")
        print(f"objetos {n} | detectados {stats['detectados']/n:.1%} | classe exata {stats['classe_exata']/n:.1%}"
              f" | família correta {stats['familia_correta']/n:.1%}")
        print(f"publicáveis (mapa atual): GT {stats['gt_publicaveis']} | recuperados "
              f"{stats['gt_publicaveis_recuperados']} | caixas publicáveis {stats['publicaveis']} | "
              f"corretas {stats['publicaveis_corretos']} | erradas {len(wrong)} {wrong}")


if __name__ == "__main__":
    main(*sys.argv[1:])
