"""Gera uma cópia do dataset Roboflow v1 (32 classes) com as classes na ordem do modelo (30 classes).

Corrige as duplicatas `dado-preto` -> `dado_preto` e `haste preta` -> `haste_preta`.
O zip original não é alterado.
Uso: .venv-vision/bin/python tools/preparar_dataset.py ZIP DESTINO MODELO.pt
"""
import ast
import collections
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

FIX = {"dado-preto": "dado_preto", "haste preta": "haste_preta"}


def main(zip_path, dest, weights):
    from ultralytics import YOLO
    target = list(YOLO(weights).names.values())
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(zip_path).extractall(tmp)
        line = next(l for l in open(Path(tmp, "data.yaml")) if l.startswith("names:"))
        source = ast.literal_eval(line.split(":", 1)[1].strip())
        remap = {i: target.index(FIX.get(n, n)) for i, n in enumerate(source)}
        counts = collections.Counter()
        for split in ("train", "valid", "test"):
            (dest / split / "labels").mkdir(parents=True)
            shutil.copytree(Path(tmp, split, "images"), dest / split / "images")
            for label in Path(tmp, split, "labels").glob("*.txt"):
                rows = []
                for row in label.read_text().splitlines():
                    if row.strip():
                        cls, *box = row.split()
                        rows.append(" ".join([str(remap[int(cls)]), *box]))
                        counts[(split, target[remap[int(cls)]])] += 1
                (dest / split / "labels" / label.name).write_text("\n".join(rows) + ("\n" if rows else ""))
    (dest / "data.yaml").write_text(
        f"path: {dest.resolve()}\ntrain: train/images\nval: valid/images\ntest: test/images\n"
        f"nc: {len(target)}\nnames: {target!r}\n")
    print(f"{'classe':26} train valid test")
    for name in target:
        print(f"{name:26} {counts['train', name]:5} {counts['valid', name]:5} {counts['test', name]:4}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
