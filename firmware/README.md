# Firmwares do repositório

| Pasta | Situação | Hardware e protocolo |
|---|---|---|
| [`rover03_v3/`](rover03_v3/) | **Usado no rover03 (as-built).** | ESP32 DevKit + DRV8833 + 2 motores LEGO NXT + 2 servos MG996R. Protocolo serial com uma linha JSON por mensagem (`{"v","w","q1","q2"}`), 115200 baud. |
| [`esp32/`](esp32/) | **Referência, não usada no robô.** Mantida porque os testes nativos (`tests/native_board.cpp`) e o agente de referência (`rover/agent.py`) dependem dela. | Hardware genérico configurável (até 4 canais de motor, 3 servos, sensor frontal, intertravamento). Protocolo `1|sessao|id|TIPO|...|CRC16`. |

O `platformio.ini` da raiz do repositório compila somente o firmware de referência (`firmware/esp32`). O firmware do robô tem seu próprio projeto PlatformIO em `rover03_v3/`.

**Não grave `firmware/esp32` no ESP32 do rover03**: o protocolo é incompatível com o agente do Raspberry Pi e a pinagem não corresponde à montagem.
