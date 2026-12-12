"""Teste 2: giro com w > 0 (deveria girar para a ESQUERDA, anti-horario visto de cima).

ACIONA OS MOTORES. Rode so com o robo de rodas para cima ou no ar, e com a fonte dos
motores ao alcance da mao. Envia {"v":0,"w":W} a 20 Hz por alguns segundos, depois zeros,
e mostra a telemetria. Os servos nao recebem q1/q2, entao mantem o ultimo angulo.

Uso:  ~/.platformio/penv/bin/python teste_giro.py --rodas-no-ar [--porta /dev/cu.usbserial-0001] [--w 1.0] [--s 2]
Esperado com o firmware CORRETO:
  - a roda fisica DIREITA gira para frente e a ESQUERDA para tras;
  - ref_e < 0 e ref_d > 0; vel_e e vel_d com o mesmo sinal das refs; w_med > 0;
  - pwm sem ficar preso em +-255 (se travar em 255 com vel de sinal contrario,
    o motor e o encoder de um lado nao sao do mesmo conjunto).
"""
import argparse, json, threading, time
import serial

ap = argparse.ArgumentParser()
ap.add_argument("--porta", default="/dev/cu.usbserial-0001")
ap.add_argument("--w", type=float, default=1.0)
ap.add_argument("--s", type=float, default=2.0)
ap.add_argument("--rodas-no-ar", action="store_true", required=True)
a = ap.parse_args()

s = serial.Serial(a.porta, 115200, timeout=0.1)
time.sleep(2.5)  # o ESP32 reinicia ao abrir a porta
s.reset_input_buffer()
fim = False


def le():
    while not fim:
        l = s.readline().decode(errors="ignore").strip()
        if l.startswith("{"):
            try:
                t = json.loads(l)
            except ValueError:
                continue
            print(f"ref_e={t['ref_e']:+.3f} vel_e={t['vel_e']:+.3f} pwm_e={t['pwm_e']:+4d} | "
                  f"ref_d={t['ref_d']:+.3f} vel_d={t['vel_d']:+.3f} pwm_d={t['pwm_d']:+4d} | "
                  f"w_med={t['w_med']:+.2f} enc_e={t['enc_e']} enc_d={t['enc_d']} falhas={t['falhas']}")


threading.Thread(target=le, daemon=True).start()
try:
    t0, seq = time.time(), 0
    while time.time() - t0 < a.s:
        seq += 1
        s.write((json.dumps({"seq": seq, "v": 0.0, "w": a.w}) + "\n").encode())
        time.sleep(0.05)
finally:
    for _ in range(5):
        s.write(b'{"seq":0,"v":0,"w":0}\n')
        time.sleep(0.05)
    time.sleep(0.5)
    fim = True
    s.close()
print("Fim: comandos zerados (o watchdog tambem para em 200 ms).")
