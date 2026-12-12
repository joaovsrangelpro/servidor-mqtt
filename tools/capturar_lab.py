"""Captura quadros rotulados da câmera do robô (via RTSP do MediaMTX, sem tocar na câmera do Pi).

Uso, com UM objeto em frente ao robô:
    .venv-vision/bin/python tools/capturar_lab.py anel_branco --segundos 20
    .venv-vision/bin/python tools/capturar_lab.py vazio --segundos 5      # cena sem artefato

Salva ~3 quadros/s em .build/capturas-lab/rotulado/<classe>/<AAAAMMDD_HHMMSS>_<n>.jpg.
Enquanto grava, mova a peça devagar: distâncias de 15 a 80 cm, girando e deslocando para os lados.
O nome da pasta é o rótulo usado por tools/avaliar_variantes.py e tools/rotular_capturas.py.
"""
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yolo_gs  # noqa: E402

OUT = ROOT / ".build" / "capturas-lab" / "rotulado"


def main():
    import cv2
    names = list(yolo_gs.Mapping.load(yolo_gs.DEFAULT_MAP).classes)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("classe", help="classe do YOLO (ex.: anel_branco) ou 'vazio'")
    ap.add_argument("--segundos", type=float, default=20)
    ap.add_argument("--fps", type=float, default=3)
    ap.add_argument("--rtsp", default="rtsp://127.0.0.1:8555/pov")
    ap.add_argument("--nota", default="", help="texto livre gravado em notas.txt (ex.: 'luz apagada')")
    a = ap.parse_args()
    if a.classe != "vazio" and a.classe not in names:
        sys.exit(f"classe desconhecida: {a.classe}\nválidas: vazio, {', '.join(names)}")
    folder = OUT / a.classe
    folder.mkdir(parents=True, exist_ok=True)
    session = time.strftime("%Y%m%d_%H%M%S")
    if a.nota:
        with open(folder / "notas.txt", "a") as f:
            f.write(f"{session}: {a.nota}\n")
    grab = yolo_gs.Grabber(a.rtsp)
    grab.start()
    t_end, last_seq, last_save, n = None, 0, 0., 0
    deadline = time.monotonic() + 10
    while True:
        frame, t, seq = grab.latest()
        now = time.monotonic()
        if frame is None:
            if now > deadline:
                sys.exit(f"sem vídeo em {a.rtsp}")
            time.sleep(.05)
            continue
        t_end = t_end or now + a.segundos
        if now >= t_end:
            break
        if seq != last_seq and now - last_save >= 1 / a.fps:
            cv2.imwrite(str(folder / f"{session}_{n:03d}.jpg"), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
            last_seq, last_save, n = seq, now, n + 1
            print(f"\r{a.classe}: {n} quadros", end="", flush=True)
        time.sleep(.01)
    grab.stop.set()
    print(f"\n{n} quadros em {folder}")


if __name__ == "__main__":
    main()
