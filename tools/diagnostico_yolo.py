"""Diagnóstico do dataset e do modelo YOLO (P0).

Uso: .venv-vision/bin/python tools/diagnostico_yolo.py [dataset] [modelo] [saida.json]

- contagem de imagens e anotações por classe, família, cor e split;
- tamanho e proporção (altura/largura) das caixas por classe;
- contraste do objeto com o entorno (luminância L* dentro da caixa x anel de 15 px em volta);
- detecção do modelo em valid+test (não usados no treino), em 640x480 como a câmera:
  recall por classe, família e cor, matriz de confusão por família e confusões anel x anel_com_haste.
"""
import collections
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yolo_gs  # noqa: E402

COLORS = ("azul", "branco", "branca", "cinza", "preto", "preta", "vermelho", "vermelha")


def color(label):
    c = label.rsplit("_", 1)[-1]
    return {"branca": "branco", "preta": "preto", "vermelha": "vermelho"}.get(c, c)


def boxes(label_path, names, w=640, h=480):
    for row in label_path.read_text().split("\n"):
        if row.strip():
            k, x, y, bw, bh = row.split()
            x, y, bw, bh = float(x) * w, float(y) * h, float(bw) * w, float(bh) * h
            yield names[int(k)], (x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2)


def contrast(lab, box, pad=15):
    h, w = lab.shape[:2]
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    inner = lab[y1:y2, x1:x2, 0].astype(float)
    X1, Y1, X2, Y2 = max(0, x1 - pad), max(0, y1 - pad), min(w, x2 + pad), min(h, y2 + pad)
    outer = lab[Y1:Y2, X1:X2, 0].astype(float)
    ring = (outer.sum() - inner.sum()) / max(1, outer.size - inner.size)
    # caixa inclui fundo; usa o percentil central para estimar o objeto
    return {"obj_L": float(np.median(inner)), "ring_L": float(ring), "delta": float(abs(np.median(inner) - ring)),
            "obj_std": float(inner.std())}


def main(dataset=".build/dataset-v1-corrigido", model=None, out=None):
    dataset = Path(dataset)
    mapping = yolo_gs.Mapping.load(yolo_gs.DEFAULT_MAP)
    analyzer = yolo_gs.Analyzer(model or yolo_gs.DEFAULT_MODEL, mapping, "auto", conf=.25, stretch=True, apriltag=False)
    analyzer.warmup()
    names = analyzer.names
    count = collections.defaultdict(collections.Counter)    # split -> classe -> anotações
    images = collections.defaultdict(collections.Counter)   # split -> classe -> imagens
    geo = collections.defaultdict(list)                     # classe -> (h/w, área)
    contr = collections.defaultdict(list)
    det = collections.defaultdict(collections.Counter)      # classe -> {objetos, detectado, exato, familia, cor}
    conf_fam = collections.defaultdict(collections.Counter)  # família verdadeira -> família prevista
    ring_cases = []
    for split in ("train", "valid", "test"):
        for lp in sorted((dataset / split / "labels").glob("*.txt")):
            img = cv2.imread(str(dataset / split / "images" / (lp.stem + ".jpg")))
            frame = cv2.resize(img, (640, 480))
            lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
            gts = list(boxes(lp, names))
            for c in {n for n, _ in gts}:
                images[split][c] += 1
            for n, b in gts:
                count[split][n] += 1
                geo[n].append(((b[3] - b[1]) / max(1, b[2] - b[0]), (b[2] - b[0]) * (b[3] - b[1]) / (640 * 480)))
                cc = contrast(lab, b)
                if cc:
                    contr[n].append(cc)
            if split == "train":
                continue
            dets = analyzer.detect(frame)
            for n, b in gts:
                d = det[n]
                d["objetos"] += 1
                best = max(((yolo_gs_iou(b, x.box), x) for x in dets), key=lambda m: (m[0], m[1].conf), default=(0, None))
                if best[0] < .5:
                    conf_fam[yolo_gs.family(n)]["(não detectado)"] += 1
                    continue
                p = best[1].label
                d["detectado"] += 1
                d["exato"] += p == n
                d["familia"] += yolo_gs.family(p) == yolo_gs.family(n)
                d["cor"] += color(p) == color(n)
                conf_fam[yolo_gs.family(n)][yolo_gs.family(p)] += 1
                if {yolo_gs.family(n), yolo_gs.family(p)} == {"anel", "anel_com_haste"}:
                    ring_cases.append({"split": split, "img": lp.stem[:40], "verdade": n, "previsto": p,
                                       "conf": round(best[1].conf, 2)})
    report = {"contagem": {s: dict(sorted(c.items())) for s, c in count.items()},
              "imagens": {s: dict(sorted(c.items())) for s, c in images.items()},
              "geometria": {n: {"h_sobre_w_mediana": round(float(np.median([g[0] for g in v])), 2),
                                "area_mediana_pct": round(100 * float(np.median([g[1] for g in v])), 2),
                                "n": len(v)} for n, v in sorted(geo.items())},
              "contraste": {n: {k: round(float(np.median([c[k] for c in v])), 1) for k in v[0]}
                            for n, v in sorted(contr.items())},
              "deteccao_valid_test": {n: dict(v) for n, v in sorted(det.items())},
              "confusao_familia": {k: dict(v) for k, v in sorted(conf_fam.items())},
              "confusoes_argolas": ring_cases}
    print_report(report)
    if out:
        Path(out).write_text(json.dumps(report, ensure_ascii=False, indent=1))


def yolo_gs_iou(a, b):
    w = max(0., min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0., min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - w * h
    return w * h / union if union else 0.


def print_report(r):
    tot = collections.Counter()
    for s in r["contagem"].values():
        tot.update(s)
    print("\n## Anotações por classe (train/valid/test) | h/w | área% | L* obj x entorno (Δ)")
    for n in sorted(tot):
        g, c = r["geometria"][n], r["contraste"].get(n, {})
        print(f"{n:26s} {r['contagem'].get('train', {}).get(n, 0):4d} {r['contagem'].get('valid', {}).get(n, 0):3d} "
              f"{r['contagem'].get('test', {}).get(n, 0):3d} | {g['h_sobre_w_mediana']:.2f} | {g['area_mediana_pct']:5.2f} | "
              f"{c.get('obj_L', 0):5.1f} x {c.get('ring_L', 0):5.1f} ({c.get('delta', 0):4.1f})")
    def by(f):
        c = collections.Counter()
        for n, v in tot.items():
            c[f(n)] += v
        return c
    print("\npor família:", dict(by(yolo_gs.family)))
    print("por cor:", dict(by(color)))
    print("\n## Detecção em valid+test (640x480, conf 0,25)")
    agg = collections.defaultdict(collections.Counter)
    for n, d in r["deteccao_valid_test"].items():
        print(f"{n:26s} obj {d.get('objetos', 0):3d} det {d.get('detectado', 0):3d} exata {d.get('exato', 0):3d} "
              f"fam {d.get('familia', 0):3d} cor {d.get('cor', 0):3d}")
        agg["fam:" + yolo_gs.family(n)].update(d)
        agg["cor:" + color(n)].update(d)
    print()
    for k, d in sorted(agg.items()):
        o = d["objetos"]
        print(f"{k:22s} obj {o:3d} | detectado {d['detectado']/o:5.1%} | família {d['familia']/o:5.1%} "
              f"| cor {d['cor']/o:5.1%} | classe {d['exato']/o:5.1%}")
    print("\n## Matriz de confusão por família (linha = verdade)")
    for k, v in r["confusao_familia"].items():
        print(f"{k:16s}", dict(v))
    print("\nconfusões anel x anel_com_haste:", r["confusoes_argolas"])


if __name__ == "__main__":
    main(*sys.argv[1:])
