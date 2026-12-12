# Testador do firmware do ESP32 — simula o Raspberry Pi.
#
# Como usar:
#   1. pip install pyserial
#   2. ajuste a PORTA abaixo (ex.: COM3 no Windows, /dev/ttyUSB0 no Linux)
#   3. python testador.py
#
# Comandos enquanto roda:
#   - um numero (ex.: 0.2)   -> anda para frente nessa velocidade (m/s)
#   - 0                      -> para os motores
#   - q1 90                  -> leva o servo 1 para 90 graus
#   - q2 45                  -> leva o servo 2 para 45 graus
#   - parar                  -> para de enviar (testa o watchdog)

import serial
import json
import threading
import time

PORTA = "COM9"   # ajuste para a sua porta
BAUD = 115200

ser = serial.Serial(PORTA, BAUD, timeout=0.1)
seq = 0
v_atual = 0.0
q1_atual = 90
q2_atual = 90
enviando = True


def envia_comandos():
    # Manda a referencia atual 20 vezes por segundo, como o Pi faria.
    global seq
    while enviando:
        seq += 1
        msg = {"seq": seq, "v": v_atual, "w": 0.0, "q1": q1_atual, "q2": q2_atual}
        ser.write((json.dumps(msg) + "\n").encode())
        time.sleep(0.05)


def le_telemetria():
    while enviando:
        linha = ser.readline().decode(errors="ignore").strip()
        if linha:
            print("  <- ", linha)


threading.Thread(target=envia_comandos, daemon=True).start()
threading.Thread(target=le_telemetria, daemon=True).start()

print("Comandos: numero (velocidade), 0 (parar motores),")
print("          q1 <angulo>, q2 <angulo>, parar (testa o watchdog).")
while True:
    entrada = input("> ").strip()
    if entrada == "parar":
        enviando = False
        print("Parei de enviar. Os motores devem parar sozinhos em ~200 ms.")
        break

    partes = entrada.split()
    if len(partes) == 2 and partes[0] == "q1":
        q1_atual = int(partes[1])
    elif len(partes) == 2 and partes[0] == "q2":
        q2_atual = int(partes[1])
    else:
        try:
            v_atual = float(entrada)
        except ValueError:
            print("Nao entendi. Use: numero, q1 <angulo>, q2 <angulo> ou parar.")
