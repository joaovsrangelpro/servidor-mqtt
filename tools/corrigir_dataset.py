"""Gera uma cópia do dataset com as correções de rótulo de config/correcoes_rotulos.json.

Uso: .venv-vision/bin/python tools/corrigir_dataset.py [origem] [destino]
     (padrão: .build/dataset-v1-corrigido -> .build/dataset-auditado)

A origem não é alterada. Cada correção só é aplicada se a linha ainda tiver a classe 'de';
qualquer divergência interrompe o processo sem gerar o destino.
"""
import ast
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def names_of(dataset):
    line = next(l for l in (dataset / "data.yaml").read_text().splitlines() if l.startswith("names:"))
    return ast.literal_eval(line.split(":", 1)[1].strip())


def main(src=ROOT / ".build/dataset-v1-corrigido", dst=ROOT / ".build/dataset-auditado"):
    src, dst = Path(src), Path(dst)
    names = names_of(src)
    fixes = json.loads((ROOT / "config/correcoes_rotulos.json").read_text())["correcoes"]
    edited = {}
    for f in fixes:
        path = Path(f["split"], "labels", f["arquivo"] + ".txt")
        rows = edited.setdefault(path, (src / path).read_text().split("\n"))
        parts = rows[f["linha"]].split()
        if names[int(parts[0])] != f["de"]:
            sys.exit(f"divergência em {path}:{f['linha']}: esperado {f['de']}, encontrado {names[int(parts[0])]}")
        parts[0] = str(names.index(f["para"]))
        rows[f["linha"]] = " ".join(parts)
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(src, tmp)
    for path, rows in edited.items():
        (tmp / path).write_text("\n".join(rows))
    yaml = (tmp / "data.yaml").read_text().replace(str(src.resolve()), str(dst.resolve()))
    (tmp / "data.yaml").write_text(yaml)
    shutil.rmtree(dst, ignore_errors=True)
    tmp.rename(dst)
    print(f"{len(fixes)} correções em {len(edited)} arquivos -> {dst}")


if __name__ == "__main__":
    main(*sys.argv[1:])
