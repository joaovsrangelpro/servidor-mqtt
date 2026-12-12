# Firmware V3 do ESP32 do rover03 (configuração usada no robô)

Esta pasta contém o firmware que efetivamente roda no ESP32 do rover03. Ele **não** é o firmware de referência em [`../esp32/`](../esp32/), que foi escrito para outro hardware e usa outro protocolo serial (ver [`../README.md`](../README.md)).

Documentação completa: [docs/07-firmware-esp32.md](../../docs/07-firmware-esp32.md).

## Conteúdo

| Caminho | Conteúdo | Origem |
|---|---|---|
| `src/main.cpp` | **Variante final** "V3 + calibração dos servos": limites `Q1` 0–90° e `Q2` 0–45°, posição inicial 0°/0° e saturação dos ângulos já na recepção do comando | `Firmware_V3_Rover03/04_v3_calibracao_servos` (10/12/2026) |
| `platformio.ini` | Projeto PlatformIO da variante final (`esp32dev`, Arduino, ArduinoJson 7, ESP32Servo 3) | Idem |
| `historico/main_v3_original.cpp` | V3 original, idêntica ao binário lido da flash do ESP32 em 10/12/2026 (limites 0–180°, posição inicial 90°/90°) | `02_v3_original` |
| `historico/main_v3_correcao_lados.cpp` | V3 com a troca de lados (motor + encoder). **Não foi usada**: a inversão do giro foi compensada no painel da ground station | `03_v3_correcao_lados` |
| `historico/platformio_v3_correcao_lados.ini` | Ambiente PlatformIO com versões fixadas (Arduino-ESP32 3.3.12, ArduinoJson 7.4.3, ESP32Servo 3.2.1, `-O0`), útil para reproduzir binários | `03_v3_correcao_lados` |
| `ferramentas/testador.py` | Substitui o Raspberry Pi na bancada: envia `v`, `q1`, `q2` a 20 Hz e imprime a telemetria | Projeto original |
| `ferramentas/teste_giro.py` | Teste de giro com rodas no ar (`--rodas-no-ar` obrigatório) | `Firmware_V3_Rover03` |
| `ferramentas/monitor_passivo.py` | Lê a telemetria **sem enviar comandos** (identificação de encoders girando as rodas à mão) | `Backup_ESP32_Rover03` |

## Compilar e gravar

```bash
cd firmware/rover03_v3
pio run                                   # compila
pio run -t upload --upload-port /dev/cu.usbserial-0001   # grava (macOS; no Linux /dev/ttyUSB0)
```

- A placa usa a ponte USB-serial CP2102. O cristal foi medido em 41,01 MHz pelo esptool; gravações a 460800 baud corromperam a comunicação. Se o upload falhar, acrescente `upload_speed = 115200` ao `platformio.ini`.
- Se travar em `Connecting...`, segure o botão **BOOT** da placa.
- Antes de gravar, pare o agente do Raspberry Pi (`sudo systemctl stop rover-agente`) ou grave pelo notebook, com o ESP32 fora do Pi.

## Situação de validação

- A V3 original foi confirmada byte a byte contra a flash do ESP32 em 10/12/2026.
- A variante final (`src/main.cpp`) foi compilada em 10/12/2026 às 19:39 (artefatos em `Firmware_V3_Rover03/04_v3_calibracao_servos/.pio`). **Não há registro no repositório da gravação dessa variante no ESP32.** O procedimento para confirmar está em [docs/PENDENCIAS_ENTREGA.md](../../docs/PENDENCIAS_ENTREGA.md).
