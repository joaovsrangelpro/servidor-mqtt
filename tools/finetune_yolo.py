"""Fine-tuning curto a partir de models/rover03_yolo11s_best.pt (que nunca é alterado).

Uso: .venv-vision/bin/python tools/finetune_yolo.py NOME [--epocas 40] [--com-lab]

- treino: .build/dataset-auditado/train (rótulos corrigidos), com as imagens que têm ampulheta (haste_*)
  ou peça branca repetidas 3x na lista (reamostragem das classes raras);
- --com-lab: soma .build/capturas-lab/dataset/train (quadros reais rotulados por tools/rotular_capturas.py);
- validação (escolha do best.pt): .build/dataset-auditado/valid; o teste fica de fora para a comparação;
- augmentations: as do treino original + hsv_v 0,6 (exposição) e rotação de 5 graus;
- resultado: models/rover03_yolo11s_NOME.pt.
"""
import argparse
import ast
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DS = ROOT / ".build" / "dataset-auditado"
LAB = ROOT / ".build" / "capturas-lab" / "dataset"
WORK = ROOT / ".build" / "ft"


def names_of(dataset):
    line = next(l for l in (dataset / "data.yaml").read_text().splitlines() if l.startswith("names:"))
    return ast.literal_eval(line.split(":", 1)[1].strip())


def rare(label_path, names):
    classes = {names[int(r.split()[0])] for r in label_path.read_text().split("\n") if r.strip()}
    return any(c.startswith("haste_") or c.endswith(("_branco", "_branca")) for c in classes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nome")
    ap.add_argument("--epocas", type=int, default=40)
    ap.add_argument("--com-lab", action="store_true")
    ap.add_argument("--repetir", type=int, default=3)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--suave", action="store_true",
                    help="SGD lr0 0,001 sem warmup e backbone congelado (10 camadas): mexe menos no modelo original")
    a = ap.parse_args()
    names = names_of(DS)
    work = WORK / a.nome
    work.mkdir(parents=True, exist_ok=True)
    lines, n_rare = [], 0
    sources = [DS / "train"] + ([LAB / "train"] if a.com_lab else [])
    for src in sources:
        for img in sorted((src / "images").glob("*.jpg")):
            k = a.repetir if rare(src / "labels" / (img.stem + ".txt"), names) else 1
            n_rare += k > 1
            lines += [str(img)] * k
    (work / "train.txt").write_text("\n".join(lines) + "\n")
    (work / "data.yaml").write_text(
        f"path: {work}\ntrain: {work / 'train.txt'}\nval: {DS / 'valid/images'}\ntest: {DS / 'test/images'}\n"
        f"nc: {len(names)}\nnames: {names}\n")
    print(f"{len(lines)} entradas de treino ({n_rare} imagens raras x{a.repetir}) de {[str(s) for s in sources]}")

    from ultralytics import YOLO
    model = YOLO(str(ROOT / "models" / "rover03_yolo11s_best.pt"))
    opt = (dict(optimizer="SGD", lr0=1e-3, momentum=.937, warmup_epochs=0, freeze=10) if a.suave else
           dict(optimizer="AdamW", lr0=5e-4, warmup_epochs=1))
    model.train(data=str(work / "data.yaml"), epochs=a.epocas, patience=12, imgsz=640, batch=16,
                lrf=.1, cos_lr=True, **opt,
                hsv_h=.015, hsv_s=.7, hsv_v=.6, degrees=5, translate=.1, scale=.5, fliplr=.5,
                mosaic=1., close_mosaic=8, device=a.device, workers=4, seed=0, deterministic=True,
                project=str(work), name="run", exist_ok=True, plots=True, verbose=False)
    best = work / "run" / "weights" / "best.pt"
    out = ROOT / "models" / f"rover03_yolo11s_{a.nome}.pt"
    shutil.copy2(best, out)
    print(f"modelo salvo em {out}")


if __name__ == "__main__":
    main()
