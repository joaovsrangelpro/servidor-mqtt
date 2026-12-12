"""Monitor PASSIVO da telemetria do firmware Versao 3 (rover03).

Nao escreve NADA na serial: sem comandos, o watchdog do ESP32 mantem v=w=0 e PWM=0.
Uso:  ~/.platformio/penv/bin/python monitor_passivo.py [porta] [segundos]
Teste de identificacao: com o robo de rodas para cima ou no ar, gire A MAO a roda que esta
fisicamente a ESQUERDA (olhando o robo por tras, de frente para onde ele anda) no sentido
de andar para frente. Veja qual contador muda (enc_e ou enc_d) e o sinal da variacao.
"""
import json, sys, time
import serial

porta = sys.argv[1] if len(sys.argv) > 1 else "/dev/cu.usbserial-0001"
duracao = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0

s = serial.Serial()
s.port, s.baudrate, s.timeout = porta, 115200, 0.5
s.dtr = False  # nao forcar reset/bootloader ao abrir
s.rts = False
s.open()
inicio, base, ultimo = time.time(), None, None
try:
    while time.time() - inicio < duracao:
        linha = s.readline().decode(errors="replace").strip()
        if not linha.startswith("{"):
            if linha:
                print("[texto]", linha)
            continue
        try:
            t = json.loads(linha)
        except ValueError:
            continue
        e, d = t.get("enc_e"), t.get("enc_d")
        if base is None:
            base = (e, d)
            print("primeira telemetria:", linha)
        if (e, d) != ultimo:
            print(f"t={time.time()-inicio:5.1f}s  enc_e={e:>7} (Δ{e-base[0]:+6})  enc_d={d:>7} (Δ{d-base[1]:+6})"
                  f"  vel_e={t.get('vel_e')}  vel_d={t.get('vel_d')}  w_med={t.get('w_med')}"
                  f"  pwm_e={t.get('pwm_e')} pwm_d={t.get('pwm_d')}  falhas={t.get('falhas')}")
            ultimo = (e, d)
finally:
    s.close()
