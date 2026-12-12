"""Por objeto anotado em quadros reais: o que o modelo diz (classe prevista, IoU >= 0,5). Uso:
.venv-vision/bin/python tools/matriz_real.py DATASET_SPLIT_DIR modelo1.pt [modelo2.pt ...]
ex.: tools/matriz_real.py .build/capturas-lab/real_brancas/test models/rover03_yolo11s_best.pt"""
import collections
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import yolo_gs  # noqa: E402
from tools.diagnostico_yolo import boxes, yolo_gs_iou as iou  # noqa: E402


def main(split_dir, *models):
    split_dir = Path(split_dir)
    mapping = yolo_gs.Mapping.load(yolo_gs.DEFAULT_MAP)
    for w in models:
        an = yolo_gs.Analyzer(w, mapping, "auto", conf=.25, apriltag=False)
        an.warmup()
        table = collections.defaultdict(collections.Counter)
        for lp in sorted((split_dir / "labels").glob("*.txt")):
            frame = cv2.imread(str(split_dir / "images" / (lp.stem + ".jpg")))
            dets = an.detect(frame)
            for n, b in boxes(lp, an.names):
                best = max(((iou(b, d.box), d) for d in dets), key=lambda m: (m[0], m[1].conf), default=(0, None))
                table[n][best[1].label if best[0] >= .5 else "(nada)"] += 1
        print(f"\n{Path(w).name}")
        for n, c in sorted(table.items()):
            tot = sum(c.values())
            print(f"  {n:24s} n={tot:3d}: " + ", ".join(f"{k} {v / tot:.0%}" for k, v in c.most_common(4)))


if __name__ == "__main__":
    main(*sys.argv[1:])
