# Rover de competição ENG4061

Software do `rover03` para Raspberry Pi, ESP32 e ground station. A simulação utiliza o mesmo agente, controlador, mecanismo e telemetria do modo físico, com uma arena reproduzível e sem dependências instaladas. O perfil físico de exemplo vem bloqueado.

## Simulação e testes

Requer Python 3.10 ou mais recente. Execute a partir desta pasta.

```bash
./scripts/simulate.sh
# Abra http://127.0.0.1:8080
```

No painel, clique em **Rearmar simulação**, use as setas para teleoperar e selecione **Autônomo** para executar a missão. O painel mostra o modo confirmado pelo rover, o POV sintético, a câmera da arena simulada, as detecções e o manifesto. **Parada de emergência** ou **Esc** desarmam o rover.

```bash
python3 -m rover scenarios
./scripts/test.sh
```

`scenarios` testa inicialização, teleoperação, missão completa, perda de MQTT, perda serial, parada de emergência e rearme. A suíte padrão usa `unittest` e executa os testes do firmware nativo se houver um compilador C++17. Use `ROVER_PYTHON=.venv/bin/python` com os scripts para selecionar o ambiente virtual.

Para rodar também os testes TCP, WebSocket, serial por pseudo-terminal, painel HTTP e vídeo WHIP local, instale as dependências e disponibilize o MediaMTX 1.21.4 ou compatível no PATH. `MEDIAMTX_BIN` ou `FFMPEG_BIN` aceitam caminhos para os binários.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
ROVER_INTEGRATION=1 ROVER_PYTHON=.venv/bin/python ./scripts/test.sh
```

Para verificar visão com os arquivos da disciplina, instale `requirements-vision.txt` e execute a suíte com `ROVER_MODEL` e `ROVER_DATASET` apontando para o peso e o ZIP locais. Esses arquivos ficam fora do controle de versão.

## MQTT local em processos separados

Instale Mosquitto e as dependências Python com `.venv/bin/python -m pip install -r requirements.txt`. Rode em terminais separados.

```bash
./scripts/broker.sh
.venv/bin/python -m rover agent --mode SIMULATION
.venv/bin/python -m rover station --local-broker
.venv/bin/python -m rover sim-arena --seconds 180
```

O broker de teste escuta apenas em `127.0.0.1:1883`. Envie `kill -USR1 <PID-do-agente>` para rearmar o agente separado no macOS ou Linux. A sessão interativa integrada usa o botão de rearme.

## Raspberry Pi e ESP32

1. Preencha os dois perfis com o mesmo identificador `serial.profile`. Os arquivos locais são `config/hardware.local.json` e `firmware/esp32/hardware.local.h`. Use a tabela de integração e o modelo de calibração da câmera ligados abaixo.
2. Instale `requirements-vision.txt` no Pi. Configure os pesos YOLO confiáveis, o mapa de classes, a família e o tamanho das AprilTags e o arquivo de intrínsecos e montagem da câmera. Para CSI, use `picamera2` do Raspberry Pi OS em um ambiente que acesse os pacotes do sistema. Câmeras USB podem usar `backend: "v4l2"` com o índice ou dispositivo configurado.
3. Compile o firmware com Arduino-ESP32 3.3.0 via PlatformIO. O ambiente de referência serve para verificar a compilação. Crie um ambiente PlatformIO com o identificador da placa adquirida antes do upload.
4. Com o circuito de potência aberto, faça a conferência de pinagem e limites, valide o intertravamento e execute a calibração de bancada registrada no guia de hardware.
5. Configure as credenciais nos processos que as usam. O Pi recebe `MQTT_HOST`, `MQTT_PASSWORD`, e opcionalmente `MQTT_PORT` e `MQTT_TRANSPORT`. A ground station recebe essas variáveis e, para vídeo, `WHIP_HOST`, `WHIP_AUTH` e `WHIP_PASSWORD`. Use um arquivo local privado ou o serviço de configuração do sistema.

```bash
.venv/bin/python -m pip install platformio
# Compilação de referência, sem upload
.venv/bin/pio run -e compile-reference
# Compile e carregue após criar o ambiente real e identificar a porta
.venv/bin/pio run -e <ambiente-da-placa> -t upload --upload-port <porta-da-placa>

# Se usar arquivo local, crie-o com permissão restrita e preencha-o localmente
test -e .env || install -m 600 .env.example .env
set -a
. ./.env
set +a
.venv/bin/python -m rover agent --mode HARDWARE --config config/hardware.local.json
```

Após confirmar a liberação do intertravamento e obter conexão MQTT, em um terminal local do Raspberry Pi execute `kill -USR1 <PID-do-agente>`. O agente permanece em MANUAL e parado até comandos novos. Quando a missão estiver aguardando confirmação de captura, e apenas após a verificação física pelo operador, use `kill -USR2 <PID-do-agente>` se a confirmação por sensor não estiver disponível. O mesmo sinal confirma uma descarga manual após o preset `RELEASE` terminar.

[Configuração e integração de bancada](docs/HARDWARE_PENDENTE.md) · [Modelo de calibração](config/camera-calibration.example.json) · [Operação e segurança](docs/CONTROLE_SEGURANCA.md)

## Vídeo e ground station

Na ground station, instale MediaMTX 1.21.4 ou compatível. No Raspberry Pi, instale FFmpeg com `libx264`. Configure `arena_url` e `arena_kind` em uma cópia local de `config/gs.json`. A câmera da arena pode fornecer uma imagem ou uma página incorporável.

### Sequência validada no Mac e envio ao controle de missão

Conecte o Mac à rede indicada pela organização e abra a raiz do repositório em cada terminal. Preencha `MQTT_HOST` e `MQTT_PASSWORD` no `.env` privado com os dados da equipe. Configure `arena_url` na cópia local de `config/gs.json` com o endereço oficial da câmera. Ao repetir o teste, encerre as instâncias anteriores com **Ctrl+C**.

**Terminal 1 — Servidor e agente**

```bash
set -a
source .env
set +a

ipconfig getifaddr en0
nc -vz -G 3 "$MQTT_HOST" "${MQTT_PORT:-1883}"
nc -vz -G 3 "$MQTT_HOST" 8080
nc -vz -G 3 "$MQTT_HOST" 8889
open "http://$MQTT_HOST:8080/arena.html"
```

Com a porta MQTT disponível, mantenha o agente em execução.

```bash
set -a
source .env && set +a && .venv/bin/python -m rover agent --mode SIMULATION
```

**Terminal 2 — Ground station**

Defina `WHIP_HOST`, `WHIP_AUTH` e `WHIP_PASSWORD` no `.env` privado. Se MQTT e WHIP estiverem no mesmo servidor, use `WHIP_HOST="$MQTT_HOST"` depois da definição de `MQTT_HOST`. Se a equipe recebeu uma credencial única, use também `WHIP_PASSWORD="$MQTT_PASSWORD"`. Configure `WHIP_AUTH=basic` para HTTP Basic ou `WHIP_AUTH=bearer` para Bearer. O cliente acrescenta o identificador da equipe ao cabeçalho de autenticação. Se o MediaMTX estiver fora do PATH, indique seu executável com `MEDIAMTX_BIN`.

```bash
set -a
source .env && set +a && \
  .venv/bin/python -m rover station --video --config config/gs.local.json
```

Para ensaiar somente a visualização das duas câmeras, use este comando no Terminal 2.

```bash
.venv/bin/python -m rover station --video-only --config config/gs.local.json
```

**Terminal 3 — Câmera do Mac**

```bash
open http://127.0.0.1:8080
.venv/bin/python -m rover video-send --source mac-camera
```

Autorize a câmera quando o macOS solicitar. Se necessário, escolha outra câmera com `--camera-index`. O vídeo do Mac aparece em **POV do rover** e a página oficial aparece em **Arena**.

**Retransmissão ao professor**

Com a estação iniciada usando `--video` e a imagem visível em **POV do rover**, clique em **Ativar WHIP**. Aguarde **WebRTC conectado** e confirme a imagem em movimento no painel do professor, em `http://IP_DO_SERVIDOR:8080/arena.html?path=rover/rover03`. Use **Parar WHIP** para encerrar a publicação.

**Monitor de pacotes MQTT**

Em um terminal adicional, na pasta do projeto, acompanhe as mensagens entregues pelo broker. As linhas mostram tópico, QoS, retenção e conteúdo. Acione um controle da ground station para observar o respectivo tópico em `rover/rover03/cmd/`.

```bash
set -a
source .env && set +a && .venv/bin/python -m rover mqtt-monitor
```

Com o rover online em **MANUAL**, pressione uma seta do painel ou do teclado para começar a enviar `cmd/vel`. Mantenha pressionada para continuar o movimento e solte para enviar velocidade zero. Selecione a junta, informe o ângulo e clique em **Mover junta** para enviar `cmd/arm`. O painel indica o último tópico que a estação enviou, e o monitor mostra a mensagem recebida pelo broker.

### Operação com o rover

```bash
# Ground station com as variáveis oficiais configuradas
.venv/bin/python -m rover station --video --config config/gs.local.json

# Pi com o agente configurado e rodando
.venv/bin/python -m rover video-send --source agent --host <IP_GROUND_STATION> --fps 24 --kbps 1200

# Exercício local do pipeline com a ground station e um broker de teste
.venv/bin/python -m rover video-send --source test --host 127.0.0.1 --fps 24
```

O agente publica os frames anotados de visão apenas em loopback para o codificador no Pi. O H.264 chega à estação por UDP/MPEG-TS. O MediaMTX mantém o POV local por WebRTC e o segundo processo retransmite por WHIP sem recodificar. Clique em **Ativar WHIP** após confirmar o destino e o esquema Basic ou Bearer no contrato. O endereço é `http://IP_DO_SERVIDOR:8889/rover/rover03/whip`. O painel distingue sinalização aceita de conexão WebRTC estabelecida.

Em `config/gs.local.json`, defina `expected_pi_ip` para restringir a recepção UDP ao Pi. O bloco `gamepad` permite configurar índice, botão de habilitação, eixos, inversão e zona morta. O codificador por software reserva margem abaixo de 1.500 kbps para acomodar a variação por GOP.

Em um Pi com codificação disponível e fonte de câmera exclusiva, `--source rpicam` testa o bitstream antes de transmiti-lo. Para compartilhar uma câmera entre YOLO e vídeo, deixe uma única fonte capturá-la. Use o agente como fonte ou prepare uma fonte de rede/segunda câmera para a visão ao usar `rpicam-vid`. Para reduzir CPU, ajuste o FPS de captura e codificação e meça a latência em bancada.

## Contrato e homologação

O arquivo oficial `docs/contrato_competicao.md` e os scripts de referência estavam ausentes. A equipe deve confrontar os formatos marcados em `docs/MQTT.md` e o esquema de autenticação WHIP com o contrato antes da conexão oficial. A matriz registra separadamente evidências de testes, simulação e verificações pendentes.

- [Relatório de implementação e matriz de homologação](docs/RELATORIO_IMPLEMENTACAO.md)
- [Interface MQTT e arena](docs/MQTT.md)
- [Protocolo Pi–ESP32](docs/SERIAL.md)
- [Navegação e percepção](docs/NAVEGACAO.md)
- [Controle, calibração e segurança](docs/CONTROLE_SEGURANCA.md)
