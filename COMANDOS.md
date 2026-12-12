# Guia de comandos do Servidor MQTT

> **Escopo (revisão de 12/12/2026).** Este guia reúne os comandos do repositório. No rover03 foram usados a ground station (`python -m rover station`) e, em testes, o `yolo_gs.py`. As seções [Raspberry Pi, ESP32 e calibração](#raspberry-pi-esp32-e-calibração) e [Comandos seriais Pi–ESP32](#comandos-seriais-piesp32) tratam do agente e do firmware **de referência**, que não rodam no robô. Para o robô construído, consulte [docs/08-raspberry-pi.md](docs/08-raspberry-pi.md), [docs/07-firmware-esp32.md](docs/07-firmware-esp32.md) e o [manual de operação](docs/14-manual-de-operacao.md).

Execute os comandos de terminal na pasta `Servidor MQTT`, onde está o [README](README.md). Abra um terminal por processo quando precisar manter broker, agente, estação ou emissor de vídeo rodando ao mesmo tempo. Para encerrar um processo aberto no primeiro plano, pressione **Ctrl+C**.

- [Simulação e ajuda](#simulação-e-ajuda)
- [Ambiente Python e testes](#ambiente-python-e-testes)
- [Broker MQTT local e monitor](#broker-mqtt-local-e-monitor)
- [Rede da arena e diagnóstico](#rede-da-arena-e-diagnóstico)
- [Estação e vídeo](#estação-e-vídeo)
- [Raspberry Pi, ESP32 e calibração](#raspberry-pi-esp32-e-calibração)
- [Controles do painel](#controles-do-painel)
- [Comandos MQTT](#comandos-mqtt)
- [Comandos seriais Pi–ESP32](#comandos-seriais-piesp32)

## Simulação e ajuda

A simulação integrada requer Python 3.10 ou mais recente. Inicie com `./scripts/simulate.sh`, abra [o painel local](http://127.0.0.1:8080), clique em **Rearmar simulação** e use as setas em **Manual** ou selecione **Autônomo**.

| Comando | O que faz |
|---|---|
| `./scripts/simulate.sh` | Inicia o rover virtual, a arena, o broker em memória e o painel no mesmo processo. |
| `python3 -m rover sim` | Inicia a mesma simulação diretamente pelo Python. |
| `./scripts/simulate.sh --config config/simulation.json --port 8082` | Seleciona o perfil de simulação e muda a porta do painel para 8082. Os padrões são `config/simulation.json` e 8080. |
| `python3 -m rover scenarios` | Executa os cenários automatizados de missão e falhas e imprime os resultados em JSON. Os avisos de parada fazem parte do cenário de falhas. |
| `python3 -m rover --help` | Lista todos os subcomandos do módulo principal. |
| `python3 -m rover station --help` | Mostra as opções de `station`. Use `-h` ou `--help` depois de qualquer subcomando para consultar suas opções. |
| `python3 -m rover.calibration --help` | Lista as operações de calibração. Acrescente `pulse --help`, `analyze --help` ou `pid --help` no lugar de `--help` para ver as opções de cada uma. |

## Ambiente Python e testes

| Comando | O que faz |
|---|---|
| `python3 --version` | Mostra a versão do Python acessível pelo terminal. |
| `python3 -m venv .venv` | Cria o ambiente virtual local. Os exemplos chamam seu executável diretamente com `.venv/bin/python`. |
| `.venv/bin/python -m pip install -r requirements.txt` | Instala Paho MQTT e PySerial no ambiente virtual. |
| `.venv/bin/python -m pip install -r requirements-test.txt` | Instala as dependências da suíte de integração, incluindo as de `requirements.txt`. |
| `.venv/bin/python -m pip install -r requirements-vision.txt` | Instala Ultralytics e OpenCV, além das dependências básicas. |
| `./scripts/test.sh` | Roda a suíte padrão com `unittest`. Inclui testes do firmware nativo se houver compilador C++17. |
| `./scripts/test.sh -k Contract` | Roda os testes cujo nome contém `Contract`. O script repassa as opções ao `unittest`. |
| `ROVER_PYTHON=.venv/bin/python ./scripts/test.sh` | Roda os testes com o Python do ambiente virtual. `ROVER_PYTHON` funciona também em `simulate.sh` e `check-h264.sh`. |
| `ROVER_INTEGRATION=1 ROVER_PYTHON=.venv/bin/python ./scripts/test.sh` | Habilita os testes opcionais de MQTT TCP/WebSocket, serial por pseudo-terminal, painel HTTP e vídeo WHIP local. Disponibilize as dependências de teste e o MediaMTX 1.21.4 ou compatível. |
| `node --check rover/ui/app.js` | Verifica a sintaxe do JavaScript do painel. |
| `python3 -m compileall -q rover tests` | Compila os módulos em bytecode para detectar erros de sintaxe. `-q` reduz a saída. |

Para habilitar o teste com o modelo e as imagens da disciplina, instale as dependências de visão e use os caminhos dos seus arquivos. A barra invertida continua o mesmo comando na linha seguinte.

```bash
ROVER_MODEL="/caminho/para/modelo.pt" \
ROVER_DATASET="/caminho/para/dataset.zip" \
ROVER_PYTHON=.venv/bin/python ./scripts/test.sh
```

## Broker MQTT local e monitor

Instale o Mosquitto e as dependências básicas do Python. Para ensaiar um broker real com o rover virtual, use a sequência abaixo em terminais separados. Os prefixos `env -u MQTT_PASSWORD` e `MQTT_HOST=...` fazem cada processo desta sequência usar o broker anônimo local, mesmo quando o terminal tiver o `.env` da arena carregado.

| Ordem | Comando | O que faz |
|---|---|---|
| 1 | `./scripts/broker.sh` | Inicia o Mosquitto com `config/mosquitto.local.conf`, em `127.0.0.1:1883`. Opções extras são repassadas ao Mosquitto, como `-v` para logs detalhados. |
| 2 | `env -u MQTT_PASSWORD MQTT_HOST=127.0.0.1 MQTT_PORT=1883 MQTT_TRANSPORT=tcp .venv/bin/python -m rover agent --mode SIMULATION` | Inicia o agente virtual como processo separado. O perfil padrão é `config/simulation.json`. Use `--config ARQUIVO.json` para escolher outro. |
| 3 | `env -u MQTT_PASSWORD MQTT_HOST=127.0.0.1 MQTT_PORT=1883 MQTT_TRANSPORT=tcp .venv/bin/python -m rover station --local-broker` | Abre a estação com acesso anônimo permitido para o broker local. |
| 4 | `env -u MQTT_PASSWORD MQTT_HOST=127.0.0.1 MQTT_PORT=1883 MQTT_TRANSPORT=tcp .venv/bin/python -m rover sim-arena --seconds 180` | Publica uma rodada simulada em `arena/state` e encerra. Só aceita broker em loopback. A duração padrão é 180 s, com faixa de 10 a 3.600 s. |

O agente separado rearma com `kill -USR1 PID_DO_AGENTE`, como descrito na seção de sinais. O botão **Rearmar simulação** está disponível na simulação integrada.

| Comando | O que faz |
|---|---|
| `.venv/bin/python -m rover agent --mode SIMULATION` | Inicia o agente virtual com as variáveis carregadas no terminal. No broker oficial, use somente na janela de teste autorizada e com uma única instância de `rover03`. |
| `.venv/bin/python -m rover mqtt-monitor` | Acompanha a telemetria e os comandos da equipe no broker configurado. Exige `MQTT_HOST` e `MQTT_PASSWORD`. Mostra tópico, QoS, retenção e conteúdo recebidos. Use Ctrl+C para sair. |
| `mosquitto_sub -h 127.0.0.1 -p 1883 -v -t 'rover/rover03/#' -t 'arena/state'` | Alternativa para acompanhar telemetria, comandos e estado da arena no broker local anônimo. `-v` inclui o tópico na saída. |

## Rede da arena e diagnóstico

Na primeira configuração, `test -e .env || install -m 600 .env.example .env` cria o arquivo privado com permissão de leitura e escrita para o dono caso ele ainda não exista. Preencha-o localmente. Para carregar o arquivo em cada terminal que vai falar com o servidor oficial, execute:

```bash
set -a
. ./.env
set +a
```

`set -a` habilita a exportação automática das variáveis. `. ./.env` carrega o arquivo no shell atual, assim como `source .env` no zsh. `set +a` desliga a exportação automática para as próximas atribuições. `MQTT_TRANSPORT` aceita `tcp` (padrão, porta 1883) ou `websockets` (porta 9001). `MQTT_PORT` substitui a porta padrão. Para WHIP, configure `WHIP_HOST`, `WHIP_AUTH` (`basic` ou `bearer`) e `WHIP_PASSWORD`.

| Comando | O que faz |
|---|---|
| `ipconfig getifaddr en0` | Mostra o IPv4 da interface `en0` no macOS. |
| `route -n get "$MQTT_HOST"` | Mostra a rota e a interface escolhidas pelo Mac para alcançar o broker. |
| `nc -vz -G 3 "$MQTT_HOST" "${MQTT_PORT:-1883}"` | Testa a abertura da porta MQTT por TCP no macOS, com limite de 3 s. Use 9001 no lugar de 1883 se o transporte for WebSocket e a porta estiver sem configuração explícita. |
| `nc -vz -G 3 "$MQTT_HOST" 8080` | Testa a porta web do servidor da arena, quando hospedada no mesmo host do broker. |
| `nc -vz -G 3 "$WHIP_HOST" 8889` | Testa a porta HTTP padrão do serviço WHIP. A publicação de vídeo é confirmada no painel. |
| `curl -fsS --max-time 4 -o /dev/null -w 'Câmera da arena: HTTP %{http_code}\n' "http://$MQTT_HOST:8080/arena.html"` | Consulta a página da arena e imprime o código HTTP. Troque a URL se a câmera usar outro servidor. |
| `curl -sS --max-time 5 -D - -o /dev/null "http://$MQTT_HOST:8080/arena.html"` | Mostra os cabeçalhos da página. Consulte `X-Frame-Options` e `Content-Security-Policy` se a página abrir em nova aba mas falhar no quadro da estação. |
| `curl -fsS --max-time 3 http://127.0.0.1:8080/api/status \| .venv/bin/python -m json.tool` | Consulta o estado da estação e formata o JSON. `connected: true` indica MQTT conectado e `status: "online"` indica presença do rover. Ajuste 8080 se usar outra porta local. |
| `open http://127.0.0.1:8080` | Abre a estação no navegador padrão do macOS. |
| `open "http://$MQTT_HOST:8080/arena.html"` | Abre a página da arena diretamente no navegador do Mac. |
| `open "http://$MQTT_HOST:8080/arena.html?path=rover/rover03"` | Abre a visualização do vídeo do rover no painel oficial. |
| `open "http://$WHIP_HOST:8889/arena/"` | Abre o player direto da arena no MediaMTX, quando esse caminho estiver habilitado. |

## Estação e vídeo

O arquivo padrão da estação é `config/gs.json`. Com `--config config/gs.local.json` é possível selecionar uma cópia local com a URL da arena e os ajustes de vídeo da equipe. Se a cópia ainda não existir, crie-a com `test -e config/gs.local.json || cp config/gs.json config/gs.local.json`. Em `arena_kind`, use `frame` para uma página incorporável ou `image` para uma imagem. Em `video.expected_pi_ip`, informe o IP do Pi para restringir a origem UDP.

| Comando | O que faz |
|---|---|
| `.venv/bin/python -m rover station` | Abre o painel de controle e telemetria usando o broker configurado. A porta HTTP vem de `http_port` no JSON (8080 no exemplo). |
| `.venv/bin/python -m rover station --video --config config/gs.local.json --port 8080` | Habilita MQTT, recepção de vídeo e a possibilidade de retransmitir por WHIP pelo painel. `--port` substitui a porta HTTP do JSON. |
| `.venv/bin/python -m rover station --video-only --config config/gs.local.json` | Abre a estação para testar as câmeras sem MQTT ou retransmissão WHIP. `--video-only` e `--video` são opções mutuamente exclusivas. |
| `export MEDIAMTX_BIN="$PWD/.build/mediamtx/mediamtx"` | Seleciona o executável local do MediaMTX se ele existir nesse caminho. Use `FFMPEG_BIN` da mesma forma para apontar para o FFmpeg. Os programas também podem ser descobertos pelo `PATH`. |
| `.venv/bin/python -m rover video-send --source test` | Envia um padrão de vídeo sintético para a estação local. Útil para testar o pipeline. |
| `.venv/bin/python -m rover video-send --source mac-camera --camera-index 0` | Usa uma câmera do Mac via AVFoundation. O macOS pode solicitar permissão. Troque o índice se houver mais de uma câmera. |
| `.venv/bin/python -m rover video-send --source agent --host IP_DA_ESTACAO --fps 24 --kbps 1200` | No Pi, lê o vídeo anotado do agente físico em `127.0.0.1:8081/camera.mjpg` e envia para o IP da estação. Substitua `IP_DA_ESTACAO` pelo endereço real. |
| `.venv/bin/python -m rover video-send --source rpicam --host IP_DA_ESTACAO` | Usa `rpicam-vid` no Raspberry Pi. Valida uma amostra H.264 antes de transmitir. Requer a câmera disponível para esse processo. |
| `./scripts/check-h264.sh amostra.h264 24` | Analisa um arquivo H.264 bruto com o FFmpeg. O segundo argumento é o FPS esperado. Verifica 640×480 Baseline, ausência de B-frames, uma fatia por quadro, GOP de 1 s, SPS/PPS e limite de 1.500 kbps. |

### YOLO na ground station

O `yolo_gs.py` lê o RTSP local, detecta os artefatos e publica `detection`, uma vez por artefato. Ele usa o ambiente `.venv-vision` (Python 3.11). O mapeamento das classes fica em `config/yolo_classes.json` (definitivo: 25 classes publicam; `dado_*` é rocha e nunca publica). Detalhes e testes: [docs/YOLO_GS.md](docs/YOLO_GS.md). Melhorias do reconhecimento, modelos alternativos e métricas: [docs/YOLO_MELHORIAS.md](docs/YOLO_MELHORIAS.md).

| Comando | O que faz |
|---|---|
| `env -u MQTT_PASSWORD MQTT_HOST=127.0.0.1 MQTT_PORT=18883 .venv-vision/bin/python yolo_gs.py` | Modo teste na bancada. Lê o vídeo e o broker do Pi e **nunca publica**. As caixas aparecem em `http://127.0.0.1:8095/`. |
| `set -a; . ./.env; set +a; .venv-vision/bin/python yolo_gs.py --modo oficial` | Modo da prova. Publica uma `rover/rover03/detection` por artefato. |
| `.venv-vision/bin/python tools/validar_yolo.py .build/dataset-v1-corrigido test` | Valida o pipeline de inferência nas imagens de teste. |
| `... yolo_gs.py --modelo models/rover03_yolo11s_ft_lab.pt` | Usa o modelo ajustado (rótulos corrigidos + quadros reais das peças brancas) (o original continua em `models/rover03_yolo11s_best.pt`, padrão). |
| `.venv-vision/bin/python tools/capturar_lab.py anel_branco --segundos 20` | Grava quadros rotulados da câmera do robô (uma peça por vez; `vazio` para a cena sem peça). |
| `.venv-vision/bin/python tools/avaliar_variantes.py --so-lab` | Mede o modelo nas capturas reais (detecção, forma, cor, troca de argolas). |

`video-send` usa por padrão `--source test --host 127.0.0.1 --port 5000 --fps 24 --kbps 1200`. O destino de `--host` deve ser um IP e `--port` deve coincidir com `video.udp_port` da estação. O fluxo é H.264 via UDP/MPEG-TS. O FPS aceito vai de 1 a 30 e a taxa solicitada, de 100 a 1.500 kbps. O codificador por software limita o alvo a 1.350 kbps para reservar margem. Se o vídeo local estiver visível e houver autorização para transmitir, use **Ativar WHIP**, confira **WebRTC conectado** e verifique o painel oficial.

## Raspberry Pi, ESP32 e calibração

> Referência: esta seção descreve o agente `rover/agent.py` e o firmware `firmware/esp32`, **não usados no rover03**.

O modo físico exige os perfis locais `config/hardware.local.json` e `firmware/esp32/hardware.local.h` preenchidos, com o mesmo identificador de perfil serial. Siga a [integração de hardware](docs/legado/HARDWARE_PENDENTE.md) e o [procedimento de bancada](docs/legado/CONTROLE_SEGURANCA.md).

| Comando | O que faz |
|---|---|
| `.venv/bin/python -m pip install platformio` | Instala o PlatformIO para compilar e gravar o firmware. |
| `.venv/bin/pio run -e compile-reference` | Compila o firmware para o ambiente de referência `esp32dev`. Serve para verificar a compilação. |
| `PLATFORMIO_CORE_DIR="$PWD/.build/pio-core" .venv/bin/pio run -e compile-reference` | Faz a mesma compilação com cache e pacotes do PlatformIO no diretório local indicado. |
| `.venv/bin/pio device list` | Lista as portas seriais detectadas, úteis para identificar a placa USB. |
| `.venv/bin/pio run -e AMBIENTE_DA_PLACA -t upload --upload-port PORTA_DA_PLACA` | Compila e grava no ESP32. Substitua os dois nomes pelo ambiente configurado para a placa real e sua porta serial. |
| `.venv/bin/python -m rover agent --mode HARDWARE --config config/hardware.local.json` | Inicia o agente físico no Pi com MQTT, serial e visão. Se omitir `--config`, o caminho padrão para `HARDWARE` já é esse. |

Para gerenciar o agente separado pelo terminal no macOS ou Linux, use o PID do Python que roda o agente. Se o comando do agente for iniciado com `&` no fim, capture o PID no mesmo terminal na linha seguinte com `ROVER_AGENT_PID=$!`. Use `"$ROVER_AGENT_PID"` no lugar de `PID_DO_AGENTE` nos exemplos.

| Comando | O que faz |
|---|---|
| `kill -USR1 PID_DO_AGENTE` | Solicita rearme. No modo físico, verifique o robô, a conexão e a liberação do intertravamento antes de usar. Quando aceito, o rover fica em MANUAL e parado até receber comandos novos. |
| `kill -USR2 PID_DO_AGENTE` | Envia a confirmação local de coleta quando o agente aguarda captura, ou de descarga manual quando o preset `RELEASE` tiver terminado. No rover real, use após verificar fisicamente a operação. |
| `kill -TERM PID_DO_AGENTE` | Solicita encerramento gracioso do agente. Em um ensaio de operação, acione primeiro a parada pelo painel. |

### Ferramentas de calibração

| Comando | O que faz |
|---|---|
| `.venv/bin/python -m rover.calibration analyze medicao.local.csv` | Analisa velocidade, direção, contagens do encoder e possível desvio de alinhamento. Lê `channel,pwm,seconds,ticks,travel_m` e, opcionalmente, `left_m,right_m`. Usa a geometria de `config/hardware.local.json` ou do arquivo escolhido por `--config ARQUIVO.json`. |
| `.venv/bin/python -m rover.calibration pid degrau.local.csv --target-seconds 0.5` | Estima ganhos iniciais de PI a partir de `time_s,pwm,speed_mps`. Requer ao menos oito amostras em ordem crescente e PWM constante após um degrau a partir do repouso. `--target-seconds` ajusta a resposta desejada. A saída JSON traz os ganhos para avaliação. |
| `.venv/bin/python -m rover.calibration pulse --channel 0 --duty 0.10 --seconds 0.15 --confirm rodas-suspensas` | Aplica um pulso em um canal real e imprime a diferença de ticks medida. Pare o agente e prepare a bancada com as rodas suspensas. O duty é assinado e limitado a ±0,15, e a duração aceita é de 0,05 a 0,25 s. `--config ARQUIVO.json` substitui o perfil físico padrão. |

## Controles do painel

| Controle | O que faz |
|---|---|
| **↑ / ↓ / ← / →** no teclado ou painel | Avança, recua ou gira em MANUAL. Segure para manter o comando e solte para enviar velocidade zero. As setas ← e → estão invertidas em relação ao contrato: veja a compensação temporária abaixo. |
| **Gamepad** | Controla a direção e a velocidade enquanto o botão de habilitação configurado está pressionado. |
| **Manual / Autônomo** | Solicita o modo. Confira a confirmação no painel. A autonomia pode exigir uma rodada válida em andamento para `rover03`. |
| **Parada de emergência / Esc** | Envia a parada e desarma o rover. |
| **Rearmar simulação** | Solicita rearme na simulação integrada. |
| **Confirmar coleta / Posição segura** | Na simulação integrada, confirma a etapa aguardada ou pede a posição segura do mecanismo quando disponível. |
| **Mover junta** | No painel **Mecanismo de coleta**, envia a junta escolhida e o ângulo em graus por `cmd/arm_joint`: **Rotação da pá inferior** (Q1, GPIO 18) usa `pa` e **Rotação da pá superior** (Q2, GPIO 19) usa `elevacao`. O painel não oferece `avanco`, mantido no contrato só por compatibilidade. |
| **Inicial / Preparar / Coletar / Transportar / Descarregar** | Envia, respectivamente, os presets `HOME`, `READY`, `COLLECT`, `TRANSPORT` e `RELEASE`. |
| **Ativar WHIP / Parar WHIP** | Inicia ou encerra a retransmissão do POV para o destino WHIP da equipe. |
| **Recarregar câmera / Abrir em nova aba** | Tenta carregar de novo a câmera da arena ou abre sua URL diretamente no navegador. |

### Compensação temporária: giro invertido do rover03

No rover03, os lados físicos dos motores estão trocados em relação ao firmware V3 instalado no ESP32. O robô anda para frente corretamente, mas gira ao contrário do `angular` recebido. A correção definitiva é o firmware `Firmware_V3_Rover03/03_v3_correcao_lados`. Ela ainda depende dos testes físicos e de autorização para gravar.

Até lá, o painel compensa a inversão só na teleoperação manual:

| Controle | Envia em `cmd/vel` | Resultado no rover03 |
|---|---|---|
| Botão **←** e tecla **←** | `angular` **negativo** | Gira para a esquerda |
| Botão **→** e tecla **→** | `angular` **positivo** | Gira para a direita |

- Os botões foram invertidos em `rover/ui/index.html`, com `data-drive` trocado. As setas do teclado foram ajustadas em `rover/ui/app.js`, no mapa `keyboardDirections`, para enviar exatamente os mesmos comandos dos botões.
- O gamepad, o firmware, o agente do Pi e a convenção do contrato não mudaram (`angular` positivo continua sendo "girar à esquerda").
- **O modo autônomo não é compensado.** O agente manda `w` direto ao ESP32, então os giros autônomos continuam invertidos até a correção do firmware.
- **Ao gravar o firmware corrigido, desfaça os dois ajustes juntos.** Volte o `data-drive` dos botões ← e → para `ArrowLeft` e `ArrowRight` e remova o `keyboardDirections`. Se só um deles for desfeito, o painel volta a ficar incoerente e o giro manual inverte outra vez.

## Comandos MQTT

Os tópicos abaixo usam o prefixo `rover/rover03/cmd/`. A ground station envia os comandos com retenção desabilitada e acrescenta `ts` em milissegundos Unix. O painel é o caminho habitual para enviá-los. Consulte os exemplos de payload e as janelas de validade na [interface MQTT](docs/legado/MQTT.md).

| Sufixo | Campos além de `ts` | QoS | Ação |
|---|---|---|---|
| `vel` | `linear`, `angular`, ambos de −1 a +1 | 0 | Controla a tração em MANUAL. Positivo avança ou gira à esquerda. O painel repete a 10 Hz durante o comando e manda zero ao soltar. |
| `stop` | — | 1 | Zera a atuação e desarma. |
| `mode` | `mode` igual a `MANUAL` ou `AUTONOMO` | 1 | Solicita o modo. O agente confirma em `rover/rover03/mode`. |
| `arm` | `joints` com três ângulos na ordem `pa`, `avanco`, `elevacao`. `preset` pode acompanhar o vetor. | 0, ou 1 com `preset` | Solicita a posição das três juntas. |
| `gripper` | `action` igual a `open` ou `close` | 1 | Seleciona `RELEASE` ou `COLLECT`, respectivamente. |
| `arm_joint` | `joint` igual a `pa`, `avanco` ou `elevacao` e `angle` em graus | 1 | Move uma junta, respeitando os limites do perfil. |
| `arm_preset` | `preset` igual a `HOME`, `READY`, `COLLECT`, `TRANSPORT` ou `RELEASE` | 1 | Aciona uma posição predefinida do mecanismo. |

## Comandos seriais Pi–ESP32

> Referência: protocolo do firmware `firmware/esp32`, **não usado no rover03**. O protocolo real (JSON por linha) está em [docs/07-firmware-esp32.md](docs/07-firmware-esp32.md).

São mensagens do agente para a placa. A serial exige enquadramento, CRC e sessão conforme o [protocolo Pi–ESP32](docs/legado/SERIAL.md).

| Operação | O que faz |
|---|---|
| `GET_STATUS` | Consulta perfil, prontidão, estado armado e desafio de rearme. |
| `GET_TELEMETRY` | Lê tensão, carga, corrente, distância, captura, estado armado e ticks de encoder. |
| `ARM` | Abre uma sessão de atuação com o desafio vigente e as verificações do intertravamento. |
| `HEARTBEAT` | Renova o prazo da sessão sem prolongar o acionamento dos motores. |
| `SET_VELOCITY` | Envia velocidade linear e angular normalizadas ao controle do firmware. |
| `SET_MOTOR_SPEED` | Envia duty cycles normalizados por canal com duração opcional de 1 a 180 ms. |
| `SET_SERVO_ANGLE` | Define o ângulo físico de um servo de canal 0 a 2. |
| `SET_COLLECTOR_POSITION` | Define os três ângulos físicos do coletor, em ordem de canal. |
| `STOP` / `EMERGENCY_STOP` | Zeram PWM, desabilitam a atuação e encerram a sessão. |
