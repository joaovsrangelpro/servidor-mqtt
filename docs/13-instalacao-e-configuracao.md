# 13. Instalação e configuração

Anterior: [12. Navegação autônoma](12-navegacao-autonoma.md) · [Índice](../README.md#documentação-detalhada) · Próximo: [14. Manual de operação](14-manual-de-operacao.md)

Este guia parte de um ambiente limpo. Os comandos são executados na raiz do repositório, salvo indicação contrária.

## 13.1 Ambientes suportados

| Ambiente | Situação |
|---|---|
| macOS (Apple Silicon) com zsh | **Usado no projeto** para a ground station, o YOLO e a gravação do ESP32 |
| Raspberry Pi OS no Raspberry Pi 3B | **Usado no projeto** para o agente do robô |
| Linux em notebook | Não testado. Os scripts são `sh`, e os comandos devem funcionar com os pacotes equivalentes |
| Windows | Não testado. Os scripts `.sh` e o `set -a; . ./.env` exigem WSL ou adaptação |

## 13.2 Pré-requisitos

| Ferramenta | Para quê | Versão usada |
|---|---|---|
| Git | Obter o repositório | — |
| Python | Ground station | 3.10 ou mais recente (usado: 3.14) |
| Python 3.11 | YOLO (`yolo_gs.py`) | 3.11.18 |
| MediaMTX | Receber e retransmitir vídeo | 1.21.4 |
| Mosquitto | Broker local e clientes `mosquitto_pub`/`mosquitto_sub` | Pacote do Homebrew |
| FFmpeg | `ffprobe` e testes de vídeo | Pacote do Homebrew |
| PlatformIO | Firmware do ESP32 | Core 6.x |

No macOS:

```bash
brew install python@3.11 mosquitto ffmpeg mediamtx
```

A versão do MediaMTX instalada pelo Homebrew pode ser mais nova que a validada. Para usar outro binário, defina `MEDIAMTX_BIN=/caminho/para/mediamtx`.

Reserve cerca de 5 GB livres para a primeira compilação do firmware: o PlatformIO baixa o framework e a toolchain do ESP32.

## 13.3 Clonagem

```bash
git clone https://github.com/joaovsrangelpro/servidor-mqtt.git
cd servidor-mqtt
```

## 13.4 Ground station

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt     # paho-mqtt e pyserial
.venv/bin/python -m rover --help
```

Verificação, sem rede e sem robô:

```bash
ROVER_PYTHON=.venv/bin/python ./scripts/test.sh
./scripts/simulate.sh            # abre a simulação em http://127.0.0.1:8080
```

A simulação usa o **agente de referência**, com outro mecanismo de coleta. Ela serve para conhecer o painel e não reproduz o rover03 real.

## 13.5 Credenciais

```bash
test -e .env || install -m 600 .env.example .env
nano .env
```

| Variável | Valor na competição |
|---|---|
| `MQTT_HOST` / `MQTT_PORT` | `192.168.50.3` / `1883` |
| `MQTT_TRANSPORT` | `tcp` |
| `MQTT_PASSWORD` | Senha da equipe, entregue pela organização |
| `WHIP_HOST` | `192.168.50.3` |
| `WHIP_AUTH` | `basic` |
| `WHIP_PASSWORD` | A mesma senha, ou `"$MQTT_PASSWORD"` |

Carregue o arquivo em cada terminal novo:

```bash
set -a; . ./.env; set +a
```

O programa **não lê o `.env` sozinho**. A forma `"$MQTT_PASSWORD"` só é expandida quando o arquivo é carregado por um shell, como acima.

O `.gitignore` exclui `.env`, `rover.env`, chaves e certificados. Antes de um commit, confira com `git status`.

## 13.6 Broker local de desenvolvimento

Serve para testar sem a rede da competição. O broker aceita conexão anônima e escuta só em `127.0.0.1:1883`.

```bash
# Terminal 1
./scripts/broker.sh
# Terminal 2
env -u MQTT_PASSWORD .venv/bin/python -m rover station --local-broker
# Terminal 3: rover simulado do agente de referência
env -u MQTT_PASSWORD MQTT_HOST=127.0.0.1 .venv/bin/python -m rover agent --mode SIMULATION
```

Para usar o robô real sem o servidor da organização, instale o Mosquitto no Raspberry Pi, aponte o `rover.env` para `127.0.0.1` e acesse o broker do notebook por um túnel SSH:

```bash
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=5 -o ServerAliveCountMax=3 \
    -L 18883:127.0.0.1:1883 <usuario>@robotica1.local
# em outro terminal
env -u MQTT_PASSWORD MQTT_HOST=127.0.0.1 MQTT_PORT=18883 \
    .venv/bin/python -m rover station --config config/gs.lab.json --video
```

Foi assim que os testes de bancada foram feitos. O `config/gs.lab.json` abre o painel na porta **8081** e **não tem câmera da arena**.

## 13.7 Broker oficial

Com o `.env` preenchido e o notebook na rede da competição:

```bash
set -a; . ./.env; set +a
nc -vz -G 3 "$MQTT_HOST" "$MQTT_PORT"                  # no Linux, troque -G por -w
.venv/bin/python -m rover mqtt-monitor                  # mostra as mensagens da equipe
```

Endereços completos em [10.8.2](10-comunicacao-mqtt.md#1082-broker-oficial-da-competição).

## 13.8 Configuração da câmera da arena

A URL da câmera fica em um arquivo JSON, não no `.env`. Crie a cópia local, ignorada pelo Git:

```bash
test -e config/gs.local.json || cp config/gs.json config/gs.local.json
```

Edite os dois campos:

```json
{
  "arena_url": "http://192.168.50.3:8080/arena.html",
  "arena_kind": "frame"
}
```

Inicie a station **sempre com esse arquivo** na competição: `--config config/gs.local.json`. Com `gs.json` ou `gs.lab.json`, a área da arena fica em "Fonte indisponível". Esse é o motivo mais provável da falha na prova ([16.5](16-resultados-da-competicao.md#165-análise-das-falhas-de-vídeo)).

## 13.9 Firmware do ESP32

O firmware usado no robô está em `firmware/rover03_v3/`. O `platformio.ini` **da raiz compila outro firmware**, o de referência.

```bash
python3 -m venv .venv-pio && .venv-pio/bin/pip install platformio
cd firmware/rover03_v3
../../.venv-pio/bin/pio run                                        # só compila
../../.venv-pio/bin/pio run -t upload --upload-port /dev/cu.usbserial-0001
```

Antes de gravar, desligue as alimentações dos motores e dos servos e solte a conexão com o Raspberry Pi. Se a gravação não começar, segure o botão BOOT. Detalhes em [7.11](07-firmware-esp32.md#711-compilação-e-gravação).

A compilação foi repetida em 12/12/2026, sem gravação: sem erros, RAM 7,1% e flash 23,8% (plataforma 55.3.312, ArduinoJson 7.4.3, ESP32Servo 3.2.1).

## 13.10 Agente do Raspberry Pi

A instalação, o `rover.env`, o serviço systemd e os logs estão em [8.3](08-raspberry-pi.md#83-instalação), [8.4](08-raspberry-pi.md#84-configuração-roverroverenv) e [8.13](08-raspberry-pi.md#813-serviço-systemd-inicialização-e-logs).

> **Código indisponível.** O `robo_agente.py`, o `instalar_pi.sh` e a unidade systemd ficaram só no Raspberry Pi, ao qual o grupo não tem mais acesso. **Não é possível reproduzir o robô só com este repositório**: seria preciso reescrever o agente a partir da descrição em [8](08-raspberry-pi.md), [10](10-comunicacao-mqtt.md) e [12](12-navegacao-autonoma.md). Veja [PENDENCIAS_ENTREGA.md](PENDENCIAS_ENTREGA.md).

## 13.11 Vídeo

1. A station com `--video` inicia o MediaMTX e recebe UDP na porta **5000**. O firewall do notebook precisa permitir essa entrada.
2. O Raspberry Pi precisa saber o IP do notebook: veja [14.9](14-manual-de-operacao.md#149-configuração-do-destino-de-vídeo).
3. Confira a chegada do vídeo:

```bash
ffprobe -v error -rtsp_transport tcp -show_entries stream=codec_name,width,height \
        rtsp://127.0.0.1:8555/pov
```

Esperado: `h264`, 640 e 480.

Para testar sem o robô, envie um padrão sintético:

```bash
.venv/bin/python -m rover video-send --source test --host 127.0.0.1 --fps 24
```

Portas em [9.9](09-ground-station.md#99-vídeo-câmera-local-mediamtx-e-whip).

## 13.12 YOLO (experimental)

```bash
/opt/homebrew/bin/python3.11 -m venv .venv-vision
.venv-vision/bin/python -m pip install -r requirements-yolo-gs.txt
env -u MQTT_PASSWORD .venv-vision/bin/python yolo_gs.py --sem-mqtt \
    --modelo models/rover03_yolo11s_ft_lab.pt
open http://127.0.0.1:8095/
```

A station precisa estar rodando com `--video` e recebendo a câmera. Os pesos `.pt` **não estão no repositório**; a publicação deles é uma pendência. O modo padrão é `teste`, que nunca publica. Detalhes em [11.6](11-visao-computacional.md#116-integração-experimental-com-a-ground-station).

## 13.13 Verificação final

| Verificação | Resultado esperado |
|---|---|
| `ROVER_PYTHON=.venv/bin/python ./scripts/test.sh` | Termina em `OK`; testes opcionais aparecem como `skipped` |
| `./scripts/simulate.sh` | Painel abre em `http://127.0.0.1:8080` |
| `pio run` em `firmware/rover03_v3` | `SUCCESS` |
| `mqtt-monitor` com o robô ligado | `rover/rover03/status online` |
| Painel com o robô ligado | "Rover online", `MANUAL`, `IDLE` |
| `ffprobe` no RTSP local | `h264`, 640×480 |

A lista completa de comandos da station está em [COMANDOS.md](../COMANDOS.md).
