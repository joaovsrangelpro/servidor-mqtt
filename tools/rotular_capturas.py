"""Transforma as capturas de tools/capturar_lab.py em dataset YOLO (uma caixa por quadro).

Uso: .venv-vision/bin/python tools/rotular_capturas.py [--modelo models/X.pt]

Classe: o nome da pasta. Caixa, em ordem de preferência:
  1. a detecção do modelo (qualquer classe, conf >= 0,05) que mais se sobrepõe à região alterada;
  2. a região alterada em relação ao quadro 'vazio' mais recente (robô parado), se não houver detecção;
  sem nenhuma das duas, o quadro é descartado e listado.
Divisão: a última sessão de cada classe vai para 'test' (avaliação independente), o resto para 'train'.
Gera .build/capturas-lab/dataset/ e uma folha de conferência revisao.jpg: confira antes de treinar.
"""
import argparse
import ast
import collections
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yolo_gs  # noqa: E402

SRC = ROOT / ".build" / "capturas-lab" / "rotulado"
DST = ROOT / ".build" / "capturas-lab" / "dataset"


def diff_box(frame, empty):
    if empty is None or empty.shape != frame.shape:
        return None
    a = cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2LAB), (5, 5), 0).astype(int)
    b = cv2.GaussianBlur(cv2.cvtColor(empty, cv2.COLOR_BGR2LAB), (5, 5), 0).astype(int)
    d = np.abs(a - b).max(axis=2).astype(np.uint8)
    mask = cv2.morphologyEx((d > 18).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n < 2:
        return None
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h, area = stats[i]
    if area < 150:
        return None
    return (float(x), float(y), float(x + w), float(y + h))


def overlap(a, b):
    w = max(0., min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0., min(a[3], b[3]) - max(a[1], b[1]))
    return w * h / max(1., (a[2] - a[0]) * (a[3] - a[1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", default=str(yolo_gs.DEFAULT_MODEL))
    a = ap.parse_args()
    mapping = yolo_gs.Mapping.load(yolo_gs.DEFAULT_MAP)
    an = yolo_gs.Analyzer(a.modelo, mapping, "auto", conf=.05, stretch=True, apriltag=False)
    an.warmup()
    names = list(an.names.values()) if isinstance(an.names, dict) else list(an.names)
    empties = sorted((SRC / "vazio").glob("*.jpg")) if (SRC / "vazio").exists() else []
    shutil.rmtree(DST, ignore_errors=True)
    for s in ("train", "test"):
        (DST / s / "images").mkdir(parents=True)
        (DST / s / "labels").mkdir(parents=True)
    report, tiles, dropped = collections.Counter(), [], []
    for folder in sorted(p for p in SRC.glob("*") if p.is_dir() and p.name != "vazio"):
        k = names.index(folder.name)
        frames = sorted(folder.glob("*.jpg"))
        sessions = sorted({f.name[:15] for f in frames})
        for f in frames:
            split = "test" if len(sessions) > 1 and f.name[:15] == sessions[-1] else "train"
            frame = cv2.imread(str(f))
            h, w = frame.shape[:2]
            prior = [e for e in empties if e.name < f.name]
            empty = cv2.imread(str(prior[-1])) if prior else None
            region = diff_box(frame, empty)
            dets = an.detect(frame)
            box, how = None, None
            if dets:
                if region:
                    cand = [d for d in dets if overlap(d.box, region) > .3]
                    best = max(cand, key=lambda d: d.conf, default=None)
                else:
                    best = max(dets, key=lambda d: (d.box[2] - d.box[0]) * (d.box[3] - d.box[1]) * d.conf)
                if best:
                    box, how = best.box, "modelo"
            if box is None and region:
                box, how = region, "diferenca"
            if box is None:
                dropped.append(f.name)
                report[folder.name + ":descartado"] += 1
                continue
            report[f"{folder.name}:{split}:{how}"] += 1
            x1, y1, x2, y2 = box
            stem = f"{folder.name}_{f.stem}"
            shutil.copy2(f, DST / split / "images" / (stem + ".jpg"))
            (DST / split / "labels" / (stem + ".txt")).write_text(
                f"{k} {(x1 + x2) / 2 / w:.6f} {(y1 + y2) / 2 / h:.6f} {(x2 - x1) / w:.6f} {(y2 - y1) / h:.6f}\n")
            t = frame.copy()
            cv2.rectangle(t, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0) if how == "modelo" else (0, 0, 255), 2)
            t = cv2.resize(t, (160, 120))
            cv2.putText(t, f"{folder.name[:18]} {split[:2]}", (2, 10), 0, .3, (0, 0, 0), 2)
            cv2.putText(t, f"{folder.name[:18]} {split[:2]}", (2, 10), 0, .3, (255, 255, 255), 1)
            tiles.append(t)
    (DST / "data.yaml").write_text(f"path: {DST}\ntrain: train/images\nval: test/images\ntest: test/images\n"
                                   f"nc: {len(names)}\nnames: {names}\n")
    if tiles:
        cols = 10
        sheet = np.zeros((-(-len(tiles) // cols) * 120, cols * 160, 3), np.uint8)
        for i, t in enumerate(tiles):
            sheet[(i // cols) * 120:(i // cols + 1) * 120, (i % cols) * 160:(i % cols + 1) * 160] = t
        cv2.imwrite(str(DST / "revisao.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 80])
    for k, v in sorted(report.items()):
        print(f"{k:50s} {v}")
    print(f"{len(tiles)} quadros rotulados -> {DST} (verde = caixa do modelo, vermelho = diferença)")


if __name__ == "__main__":
    main()
