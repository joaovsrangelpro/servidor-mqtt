"""Teste de sensibilidade: o que o modelo responde quando a parte de baixo da argola some no fundo?

Uso: .venv-vision/bin/python tools/teste_base_apagada.py [modelo] [--familia anel|anel_com_haste] [--folha saida.jpg]
Para cada argola da família (padrão anel_*) anotada em .build/dataset-auditado, pinta a faixa inferior da caixa
(0, 15, 25, 35, 50 % da altura) com a cor do fundo logo ao lado e registra a família prevista.
Não é dado de treino: só mede a dependência do modelo em relação à base.
"""
import collections
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import yolo_gs  # noqa: E402
from tools.diagnostico_yolo import boxes, yolo_gs_iou as iou  # noqa: E402

DS = ROOT / ".build" / "dataset-auditado"


def main(model=str(yolo_gs.DEFAULT_MODEL), sheet=None, fam_alvo="anel"):
    an = yolo_gs.Analyzer(model, yolo_gs.Mapping.load(yolo_gs.DEFAULT_MAP), "auto", conf=.25, apriltag=False)
    an.warmup()
    names = an.names
    res = collections.defaultdict(collections.Counter)
    tiles = []
    for lp in sorted(DS.glob("*/labels/*.txt")):
        gts = list(boxes(lp, names))
        for n, b in gts:
            if yolo_gs.family(n) != fam_alvo:
                continue
            frame = cv2.resize(cv2.imread(str(lp.parent.parent / "images" / (lp.stem + ".jpg"))), (640, 480))
            x1, y1, x2, y2 = [int(round(v)) for v in b]
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(640, x2), min(480, y2)
            side = np.concatenate([frame[y1:y2, max(0, x1 - 12):x1].reshape(-1, 3),
                                   frame[y1:y2, x2:min(640, x2 + 12)].reshape(-1, 3)])
            if len(side) < 20:
                continue
            bg = np.median(side, axis=0)
            row = []
            for frac in (0, .15, .25, .35, .5):
                img = frame.copy()
                if frac:
                    img[int(y2 - frac * (y2 - y1)):y2, x1:x2] = bg
                dets = an.detect(img)
                best = max(((iou(b, d.box), d) for d in dets), key=lambda m: m[0], default=(0, None))
                fam = yolo_gs.family(best[1].label) if best[0] >= .3 else "(nada)"
                res[frac][fam] += 1
                row.append((img, fam))
            if sheet and len(tiles) < 8:
                ts = []
                for img, fam in row:
                    pad = int(.3 * max(x2 - x1, y2 - y1))
                    c = cv2.resize(img[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad], (150, 150))
                    cv2.rectangle(c, (0, 0), (150, 16), (0, 0, 0), -1)
                    cv2.putText(c, fam, (2, 12), 0, .4, (255, 255, 255), 1)
                    ts.append(c)
                tiles.append(np.hstack(ts))
    total = sum(res[0].values())
    print(f"{total} objetos {fam_alvo} | família prevista conforme a base é apagada:")
    for frac, c in res.items():
        print(f"  base apagada {int(frac * 100):2d}%: " + ", ".join(f"{k} {v} ({v / total:.0%})" for k, v in c.most_common()))
    if sheet and tiles:
        cv2.imwrite(sheet, np.vstack(tiles))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("modelo", nargs="?", default=str(yolo_gs.DEFAULT_MODEL))
    ap.add_argument("--familia", default="anel")
    ap.add_argument("--folha")
    a = ap.parse_args()
    main(a.modelo, a.folha, a.familia)
