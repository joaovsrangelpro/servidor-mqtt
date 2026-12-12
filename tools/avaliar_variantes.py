"""Compara variantes de inferência (pré-processamento, resolução, esticar/letterbox, limiar) sem retreinar.

Uso:
    .venv-vision/bin/python tools/avaliar_variantes.py                       # tudo, modelo atual
    .venv-vision/bin/python tools/avaliar_variantes.py --modelo models/X.pt --variantes base,clahe
    .venv-vision/bin/python tools/avaliar_variantes.py --so-lab               # só capturas reais

Duas fontes de avaliação, sempre fora do treino:
  dataset  valid+test de .build/dataset-auditado (rótulos corrigidos), quadro 640x480, por caixa (IoU >= 0,5);
  lab      .build/capturas-lab/rotulado/<classe>/*.jpg, câmera real do robô, UM objeto por quadro:
           o alvo é a detecção de maior área x confiança (como o yolo_gs.py escolhe), 'vazio' mede falsos positivos.
  video    .build/capturas-lab/video-vazio/*.mkv (gravação do stream real, conferida SEM artefatos em cena): falsos positivos
           por quadro e quantas janelas de 1,5 s passariam no filtro temporal do yolo_gs.py.
Métricas: detecção, família (forma), cor, classe exata, confusão argola pequena x grande, latência.
"""
import argparse
import collections
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yolo_gs  # noqa: E402
from tools.diagnostico_yolo import boxes, color, yolo_gs_iou as iou  # noqa: E402

DATASET = ROOT / ".build" / "dataset-auditado"
LAB = ROOT / ".build" / "capturas-lab" / "rotulado"
RINGS = {"anel", "anel_com_haste"}


def clahe(img, clip=2.0):
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=clip, tileGridSize=(8, 8)).apply(lab[..., 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def gamma(img, g):
    lut = np.clip(((np.arange(256) / 255.) ** g) * 255, 0, 255).astype(np.uint8)
    return cv2.LUT(img, lut)


def autolevel(img, lo=1, hi=99):
    out = np.empty_like(img)
    for c in range(3):
        a, b = np.percentile(img[..., c], (lo, hi))
        out[..., c] = np.clip((img[..., c].astype(float) - a) * 255. / max(1., b - a), 0, 255)
    return out


# nome -> (pré-processamento, esticar, imgsz, conf)
VARIANTS = {
    "base":        (None, True, 640, .25),
    "letterbox":   (None, False, 640, .25),
    "imgsz512":    (None, True, 512, .25),
    "imgsz800":    (None, True, 800, .25),
    "conf15":      (None, True, 640, .15),
    "conf40":      (None, True, 640, .40),
    "clahe2":      (lambda i: clahe(i, 2.), True, 640, .25),
    "clahe4":      (lambda i: clahe(i, 4.), True, 640, .25),
    "gama1.5":     (lambda i: gamma(i, 1.5), True, 640, .25),   # escurece os claros
    "gama0.7":     (lambda i: gamma(i, .7), True, 640, .25),    # clareia os escuros
    "autolevel":   (autolevel, True, 640, .25),
}


class Runner:
    def __init__(self, model, name, device):
        self.name = name
        pre, stretch, imgsz, conf = VARIANTS[name]
        self.pre = pre
        self.an = yolo_gs.Analyzer(model, MAPPING, device, conf=conf, stretch=stretch, apriltag=False, imgsz=imgsz)
        self.an.warmup()
        self.times = []

    def detect(self, frame):
        t0 = time.perf_counter()
        img = self.pre(frame) if self.pre else frame
        dets = self.an.detect(img)
        self.times.append(time.perf_counter() - t0)
        return dets


def eval_dataset(run, splits=("valid", "test"), dataset=DATASET):
    s = collections.Counter()
    names = run.an.names
    for split in splits:
        for lp in sorted((dataset / split / "labels").glob("*.txt")):
            frame = cv2.resize(cv2.imread(str(dataset / split / "images" / (lp.stem + ".jpg"))), (640, 480))
            dets = run.detect(frame)
            gts = list(boxes(lp, names))
            for n, b in gts:
                s["obj"] += 1
                s["obj_branco"] += color(n) == "branco"
                s["haste"] += yolo_gs.family(n) == "haste"
                best = max(((iou(b, d.box), d) for d in dets), key=lambda m: (m[0], m[1].conf), default=(0, None))
                if best[0] < .5:
                    continue
                p = best[1].label
                ok_f = yolo_gs.family(p) == yolo_gs.family(n)
                s["det"] += 1
                s["fam"] += ok_f
                s["cor"] += color(p) == color(n)
                s["exata"] += p == n
                if color(n) == "branco":
                    s["det_branco"] += 1
                    s["fam_branco"] += ok_f
                if yolo_gs.family(n) in RINGS:
                    s["argolas"] += 1
                    s["argola_trocada"] += yolo_gs.family(p) in RINGS and not ok_f
                s["haste_ok"] += ok_f and yolo_gs.family(n) == "haste"
            for d in dets:   # falso positivo: caixa sem objeto anotado
                s["fp"] += max((iou(d.box, b) for _, b in gts), default=0) < .3
    return s


def eval_lab(run):
    s = collections.Counter()
    per = collections.defaultdict(collections.Counter)
    for folder in sorted(p for p in LAB.glob("*") if p.is_dir()):
        truth = folder.name
        for img in sorted(folder.glob("*.jpg")):
            frame = cv2.imread(str(img))
            dets = [d for d in run.detect(frame) if d.conf >= run.an.conf]
            if truth == "vazio":
                s["vazio"] += 1
                s["vazio_fp"] += bool(dets)
                continue
            c = per[truth]
            c["quadros"] += 1
            if not dets:
                continue
            t = max(dets, key=lambda d: (d.box[2] - d.box[0]) * (d.box[3] - d.box[1]) * d.conf)
            c["det"] += 1
            c["fam"] += yolo_gs.family(t.label) == yolo_gs.family(truth)
            c["cor"] += color(t.label) == color(truth)
            c["exata"] += t.label == truth
            c["prev:" + t.label] += 1
    for truth, c in per.items():
        for k in ("quadros", "det", "fam", "cor", "exata"):
            s[k] += c[k]
        if color(truth) == "branco":
            s["quadros_branco"] += c["quadros"]
            s["det_branco"] += c["det"]
            s["fam_branco"] += c["fam"]
        if yolo_gs.family(truth) in RINGS:
            s["argolas"] += c["det"]
            other = "anel_com_haste" if yolo_gs.family(truth) == "anel" else "anel"
            s["argola_trocada"] += sum(v for k, v in c.items() if k.startswith("prev:") and
                                       yolo_gs.family(k[5:]) == other)
    return s, {k: dict(v) for k, v in per.items()}


VIDEO = ROOT / ".build" / "capturas-lab" / "video-vazio"


def eval_video(run, files, step=1, fps=15.):
    """Vídeo real sem artefatos: tudo o que for detectado é falso positivo."""
    p = MAPPING.params
    s = collections.Counter()
    for f in files:
        cap = cv2.VideoCapture(str(f))
        i, window, fired_until = 0, [], -1.
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            i += 1
            if i % step:
                continue
            t = i / fps
            s["quadros"] += 1
            target, _ = yolo_gs.pick_target(run.detect(frame), [], None, p["conf_quadro_min"])
            s["quadros_fp"] += target is not None
            s["fp:" + f.stem] += target is not None
            s["n:" + f.stem] += 1
            window = [w for w in window if w[0] >= t - p["janela_s"]] + [(t, target)]
            voted = [(w[0], yolo_gs.family(w[1].label), w[1].conf) for w in window if w[1] is not None]
            if len(voted) * step < p["min_quadros"] or t < fired_until:
                continue
            counts = collections.defaultdict(list)
            for _, fam, c in voted:
                counts[fam].append(c)
            fam, cs = max(counts.items(), key=lambda kv: (len(kv[1]), sum(kv[1])))
            if len(cs) / len(voted) >= p["consistencia_min"] and sum(cs) / len(cs) >= p["conf_media_min"]:
                s["disparos"] += 1            # o filtro aceitaria um objeto que não existe
                s["disparo:" + fam] += 1
                fired_until = t + p["janela_s"]
        cap.release()
    return s


def pct(a, b):
    return f"{a / b:6.1%}" if b else "   -  "


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", default=str(yolo_gs.DEFAULT_MODEL))
    ap.add_argument("--variantes", default=",".join(VARIANTS))
    ap.add_argument("--device", default="auto")
    ap.add_argument("--so-lab", action="store_true")
    ap.add_argument("--so-dataset", action="store_true")
    ap.add_argument("--video", action="store_true", help="avalia também os falsos positivos nas gravações vazias")
    ap.add_argument("--video-passo", type=int, default=1, help="analisa 1 a cada N quadros do vídeo")
    ap.add_argument("--dataset", default=str(DATASET),
                    help="dataset YOLO rotulado (ex.: .build/capturas-lab/real_brancas, quadros reais com caixa)")
    ap.add_argument("--splits", default="valid,test",
                    help="splits do dataset auditado; use 'test' ao comparar com um modelo que escolheu o best.pt na valid")
    ap.add_argument("--saida", help="grava o resultado em JSON")
    a = ap.parse_args()
    result = {}
    has_lab = LAB.exists() and any(p.is_dir() and p.name != "vazio" for p in LAB.glob("*"))
    print(f"modelo {a.modelo}\n")
    hdr = (f"{'variante':11s} | {'fonte':7s} | {'detecção':>8s} | {'família':>7s} | {'cor':>6s} | {'classe':>6s} | "
           f"{'branco det':>10s} | {'branco fam':>10s} | {'argola trocada':>14s} | {'haste ok':>8s} | {'FP':>4s} | ms")
    print(hdr)
    print("-" * len(hdr))
    for name in a.variantes.split(","):
        run = Runner(a.modelo, name, a.device)
        result[name] = {}
        if not a.so_lab:
            s = eval_dataset(run, a.splits.split(","), Path(a.dataset))
            result[name]["dataset"] = dict(s)
            ms = 1000 * float(np.median(run.times))
            print(f"{name:11s} | dataset | {pct(s['det'], s['obj']):>8s} | {pct(s['fam'], s['obj']):>7s} | "
                  f"{pct(s['cor'], s['obj']):>6s} | {pct(s['exata'], s['obj']):>6s} | {pct(s['det_branco'], s['obj_branco']):>10s} | "
                  f"{pct(s['fam_branco'], s['obj_branco']):>10s} | {s['argola_trocada']:4d}/{s['argolas']:<9d} | "
                  f"{pct(s['haste_ok'], s['haste']):>8s} | {s['fp']:4d} | {ms:.0f}")
        if has_lab and not a.so_dataset:
            run.times.clear()
            s, per = eval_lab(run)
            result[name]["lab"] = dict(s)
            result[name]["lab_por_classe"] = per
            ms = 1000 * float(np.median(run.times))
            print(f"{name:11s} | lab     | {pct(s['det'], s['quadros']):>8s} | {pct(s['fam'], s['quadros']):>7s} | "
                  f"{pct(s['cor'], s['quadros']):>6s} | {pct(s['exata'], s['quadros']):>6s} | "
                  f"{pct(s['det_branco'], s['quadros_branco']):>10s} | {pct(s['fam_branco'], s['quadros_branco']):>10s} | "
                  f"{s['argola_trocada']:4d}/{s['argolas']:<9d} | {'':>8s} | {s['vazio_fp']:2d}/{s['vazio']:<2d}| {ms:.0f}")
        if a.video:
            files = sorted(VIDEO.glob("*.mkv"))
            run.times.clear()
            s = eval_video(run, files, a.video_passo)
            result[name]["video"] = dict(s)
            extra = {k[8:]: v for k, v in s.items() if k.startswith("disparo:")}
            print(f"{name:11s} | vídeo   | {len(files)} arquivos, {s['quadros']} quadros | quadros com FP "
                  f"{pct(s['quadros_fp'], s['quadros'])} | filtro temporal aceitaria {s['disparos']} objetos falsos {extra}")
    if a.saida:
        Path(a.saida).write_text(json.dumps(result, ensure_ascii=False, indent=1))


MAPPING = yolo_gs.Mapping.load(yolo_gs.DEFAULT_MAP)

if __name__ == "__main__":
    main()
